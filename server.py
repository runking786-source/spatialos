"""Single-job panorama worker. Photos arrive only through scoped signed URLs."""
from __future__ import annotations
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 64 * 1024
MAX_FRAME = 10 * 1024 * 1024
MAX_INPUT = 200 * 1024 * 1024
MAX_OUTPUT = 40 * 1024 * 1024
UUID = re.compile(r"^[a-f0-9]{8}-[a-f0-9]{4}-[1-5][a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$", re.I)
OBJECT = re.compile(r"^[a-zA-Z0-9/_-]+\.jpg$")

class Rejected(ValueError):
    pass


def origin(value: str) -> str:
    p = urllib.parse.urlsplit(value)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or p.path not in ('', '/') or p.query or p.fragment:
        raise Rejected('A plain HTTPS origin is required')
    host = '['+p.hostname+']' if ':' in p.hostname else p.hostname
    return f'https://{host}' + (f':{p.port}' if p.port not in (None,443) else '')


def signature(secret: str, timestamp: str, body: bytes) -> str:
    return hmac.new(secret.encode(), timestamp.encode() + b'.' + body, hashlib.sha256).hexdigest()


def authenticated(secret: str, timestamp: str, supplied: str, body: bytes, now: float | None = None) -> bool:
    try:
        age = abs((time.time() if now is None else now) - int(timestamp))
    except (ValueError, TypeError):
        return False
    return age <= 300 and len(supplied) == 64 and hmac.compare_digest(signature(secret, timestamp, body), supplied)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Service:
    def __init__(self, secret: str, storage_origin: str, callback_origin: str):
        if len(secret) < 32:
            raise Rejected('WORKER_SHARED_SECRET must contain at least 32 characters')
        self.secret = secret
        self.storage_origin = origin(storage_origin)
        self.callback_origin = origin(callback_origin)
        self.opener = urllib.request.build_opener(NoRedirect())
        self.lock = threading.Lock()
        self.active: tuple[str, str] | None = None
        self.completed: dict[tuple[str, str], float] = {}

    def storage_url(self, value: str, upload: bool = False) -> str:
        if not isinstance(value, str) or len(value) > 8192:
            raise Rejected('Invalid signed URL')
        p = urllib.parse.urlsplit(value)
        if origin(f'{p.scheme}://{p.netloc}') != self.storage_origin or p.fragment:
            raise Rejected('Untrusted storage host')
        prefix = '/storage/v1/object/' + ('upload/sign/' if upload else 'sign/') + 'spatial-private/'
        if not p.path.startswith(prefix):
            raise Rejected('Untrusted storage path')
        relative = p.path[len(prefix):]
        if not OBJECT.fullmatch(relative) or any(part in ('', '.', '..') for part in relative.split('/')):
            raise Rejected('Invalid object key')
        query = urllib.parse.parse_qs(p.query, strict_parsing=True)
        if not query.get('token') or set(query) != {'token'} or len(query['token']) != 1:
            raise Rejected('A single signed token is required')
        return value

    def validate(self, value: object) -> dict:
        if not isinstance(value, dict) or set(value) != {'id', 'lease', 'frames', 'uploadUrl'}:
            raise Rejected('Invalid job fields')
        if not all(isinstance(value[k], str) and UUID.fullmatch(value[k]) for k in ('id', 'lease')):
            raise Rejected('Invalid job identity')
        frames = value['frames']
        if not isinstance(frames, list) or not 2 <= len(frames) <= 40 or len(set(frames)) != len(frames):
            raise Rejected('Use 2–40 unique frames')
        for url in frames:
            self.storage_url(url)
        self.storage_url(value['uploadUrl'], upload=True)
        return value

    def download(self, url: str, target: Path) -> int:
        self.storage_url(url)
        request = urllib.request.Request(url, headers={'Accept': 'image/jpeg'})
        total = 0
        with self.opener.open(request, timeout=30) as response, target.open('xb') as output:
            if response.status != 200:
                raise Rejected('Photo download failed')
            while chunk := response.read(64 * 1024):
                total += len(chunk)
                if total > MAX_FRAME:
                    raise Rejected('Frame exceeds limit')
                output.write(chunk)
        with target.open('rb') as photo:
            magic = photo.read(3)
        if total < 4 or magic != b'\xff\xd8\xff':
            raise Rejected('Normalized JPEG input required')
        return total

    def notify(self, job: dict, state: str, **extra) -> bool:
        body = json.dumps({'id': job['id'], 'lease': job['lease'], 'state': state, **extra}, separators=(',', ':')).encode()
        stamp = str(int(time.time()))
        request = urllib.request.Request(self.callback_origin + '/api/internal/worker', data=body, method='POST', headers={
            'Content-Type': 'application/json', 'X-Spatial-Timestamp': stamp,
            'X-Spatial-Signature': signature(self.secret, stamp, body),
        })
        try:
            with self.opener.open(request, timeout=10) as response:
                return response.status == 200
        except (OSError, urllib.error.HTTPError):
            return False

    def upload(self, url: str, output: Path) -> None:
        self.storage_url(url, upload=True)
        if not 4 <= output.stat().st_size <= MAX_OUTPUT:
            raise Rejected('Reconstruction output exceeds limit')
        # Bounded output (40 MiB); no redirect or arbitrary upload destination.
        request = urllib.request.Request(url, data=output.read_bytes(), method='PUT', headers={'Content-Type': 'image/octet-stream'})
        with self.opener.open(request, timeout=60) as response:
            if response.status not in (200, 201):
                raise Rejected('Panorama upload failed')

    def submit(self, job: dict) -> tuple[int, str]:
        key = (job['id'], job['lease'])
        with self.lock:
            self.completed = {k: t for k, t in self.completed.items() if time.monotonic() - t < 3600}
            if key == self.active or key in self.completed:
                return 202, 'already-accepted'
            if self.active is not None:
                return 429, 'busy'
            self.active = key
        threading.Thread(target=self.run, args=(job,), daemon=True).start()
        return 202, 'accepted'

    def run(self, job: dict) -> None:
        folder = Path(tempfile.mkdtemp(prefix='spatial-job-'))
        stop = threading.Event()
        lost = threading.Event()
        process: subprocess.Popen | None = None
        def pulse():
            while not stop.wait(15):
                if not self.notify(job, 'heartbeat'):
                    lost.set()
                    if process is not None:
                        process.kill()
                    return
        pulse_thread = threading.Thread(target=pulse, daemon=True)
        try:
            if not self.notify(job, 'heartbeat'):
                raise Rejected('Lease unavailable')
            pulse_thread.start()
            total = 0
            for index, url in enumerate(job['frames']):
                if lost.is_set():
                    raise Rejected('Lease unavailable')
                total += self.download(url, folder / f'frame-{index}.jpg')
                if total > MAX_INPUT:
                    raise Rejected('Capture exceeds limit')
            if lost.is_set():
                raise Rejected('Lease unavailable')
            output = folder / 'panorama.jpg'
            model = folder / 'room.ply'
            process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('stitch.py')), str(folder), str(output), str(model)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, 'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2'})
            if lost.is_set():
                process.kill()
            try:
                process.wait(timeout=180)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise Rejected('Processing timed out')
            if process.returncode != 0 or lost.is_set():
                raise Rejected('Capture could not be aligned')
            model_bytes = model.stat().st_size if model.exists() else 0
            if model_bytes:
                # Preserve the reserved JPEG key: embed bounded PLY data in APP15
                # segments that standard JPEG decoders safely ignore.
                image = output.read_bytes()
                payload = model.read_bytes()
                chunks = [payload[i:i+60000] for i in range(0, len(payload), 60000)]
                embedded = bytearray(image[:2])
                for index, chunk in enumerate(chunks):
                    block = b'SPATIALOS3D' + index.to_bytes(4, 'big') + len(chunks).to_bytes(4, 'big') + chunk
                    embedded += b'\xff\xef' + (len(block)+2).to_bytes(2, 'big') + block
                embedded += image[2:]
                output.write_bytes(embedded)
            self.upload(job['uploadUrl'], output)
            if not lost.is_set():
                # Callback is idempotent: retry a lost response with the same lease.
                for attempt in range(3):
                    if self.notify(job, 'done', bytes=output.stat().st_size, projection='cylindrical', modelBytes=model_bytes):
                        break
                    if attempt < 2:
                        time.sleep(2 ** attempt)
        except Exception:
            if not lost.is_set():
                self.notify(job, 'failed', error='Processing failed. Retake sharp photos with 40–60% overlap, then retry.')
        finally:
            stop.set()
            if pulse_thread.is_alive():
                pulse_thread.join(timeout=11)
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            shutil.rmtree(folder, ignore_errors=True)
            with self.lock:
                self.completed[(job['id'], job['lease'])] = time.monotonic()
                self.active = None


def handler_for(service: Service):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'SpatialWorker'
        def log_message(self, *args):
            pass  # Signed media URLs and headers must never enter access logs.
        def reply(self, code: int, state: str):
            data = json.dumps({'status': state}).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(data)
            self.close_connection = True
        def do_GET(self):
            self.reply(200 if self.path == '/health' else 404, 'live' if self.path == '/health' else 'not-found')
        def do_POST(self):
            self.connection.settimeout(15)
            if self.path != '/jobs':
                return self.reply(404, 'not-found')
            length = self.headers.get('Content-Length', '')
            if not length.isdecimal() or not 0 < int(length) <= MAX_BODY or self.headers.get('Transfer-Encoding'):
                return self.reply(413, 'invalid-length')
            try:
                body = self.rfile.read(int(length))
                if len(body) != int(length):
                    return self.reply(400, 'incomplete-body')
                if not authenticated(service.secret, self.headers.get('X-Spatial-Timestamp', ''), self.headers.get('X-Spatial-Signature', ''), body):
                    return self.reply(401, 'unauthorized')
                job = service.validate(json.loads(body))
            except (ValueError, TypeError, OSError):
                return self.reply(400, 'invalid-job')
            code, state = service.submit(job)
            self.reply(code, state)
    return Handler


class BoundedServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(*args, **kwargs)
    def process_request(self, request, address):
        request.settimeout(15)
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise
    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def main():
    service = Service(os.environ.get('WORKER_SHARED_SECRET', ''), os.environ.get('SUPABASE_ORIGIN', ''), os.environ.get('APP_ORIGIN', ''))
    server = BoundedServer(('0.0.0.0', int(os.environ.get('PORT', '7860'))), handler_for(service))
    server.daemon_threads = True
    server.serve_forever()

if __name__ == '__main__':
    main()

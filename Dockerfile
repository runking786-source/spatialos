FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 PORT=7860
RUN useradd -m -u 1000 worker
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=worker:worker server.py stitch.py ./
USER worker
EXPOSE 7860
CMD ["python", "server.py"]

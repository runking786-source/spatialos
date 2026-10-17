// Restore this release's source snapshot before building. Full editable source is also provided separately.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const archive=new URL('./web-source.tar.gz',import.meta.url);
const expected="cbda0466bfc7090379d3bb0103c79c071726920053031f5a5f6967d1d8a32a7f";
if(createHash('sha256').update(readFileSync(archive)).digest('hex')!==expected)throw new Error('Source snapshot checksum mismatch');
execFileSync('tar',['-xzf',archive.pathname,'-C',new URL('.',import.meta.url).pathname],{stdio:'inherit'});

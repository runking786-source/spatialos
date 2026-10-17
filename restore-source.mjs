// Restore this release's source snapshot before building. Full editable source is also provided separately.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const archive=new URL('./web-source.tar.gz',import.meta.url);
const expected="9d26978efa43398d93722df3c59e2f1e5d72020b4f13b8a55cdec13b3092ba10";
if(createHash('sha256').update(readFileSync(archive)).digest('hex')!==expected)throw new Error('Source snapshot checksum mismatch');
execFileSync('tar',['-xzf',archive.pathname,'-C',new URL('.',import.meta.url).pathname],{stdio:'inherit'});

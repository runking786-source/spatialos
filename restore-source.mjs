// Restore this release's source snapshot before building. Full editable source is also provided separately.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const archive=new URL('./web-source.tar.gz',import.meta.url);
const expected="07d3c6a0796781273dc0325df6d74d26e52fb29583b01003ccf4d44f4ef2ed8c";
if(createHash('sha256').update(readFileSync(archive)).digest('hex')!==expected)throw new Error('Source snapshot checksum mismatch');
execFileSync('tar',['-xzf',archive.pathname,'-C',new URL('.',import.meta.url).pathname],{stdio:'inherit'});

// Restore this release's source snapshot before building. Full editable source is also provided separately.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const archive=new URL('./web-source.tar.gz',import.meta.url);
const expected="61cbce972339cabacc6bdcc0dff6ed35fa3970da50657105360a99eed0857b13";
if(createHash('sha256').update(readFileSync(archive)).digest('hex')!==expected)throw new Error('Source snapshot checksum mismatch');
execFileSync('tar',['-xzf',archive.pathname,'-C',new URL('.',import.meta.url).pathname],{stdio:'inherit'});

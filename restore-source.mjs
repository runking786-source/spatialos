// Restore this release's source snapshot before building. Full editable source is also provided separately.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const archive=new URL('./web-source.tar.gz',import.meta.url);
const expected="1f2b50eaaa43519be470e47b39744a2c26eaab44d72bd0900fc73820b374fbe2";
if(createHash('sha256').update(readFileSync(archive)).digest('hex')!==expected)throw new Error('Source snapshot checksum mismatch');
execFileSync('tar',['-xzf',archive.pathname,'-C',new URL('.',import.meta.url).pathname],{stdio:'inherit'});

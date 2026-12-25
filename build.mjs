import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
const sha = b=>crypto.createHash('sha256').update(b).digest('hex');
const payload = fs.readFileSync('release.b64','utf8').replace(/\s/g,'');
if(sha(payload)!=='47a1b727d09c08af737613122d7feab21a81d729a5ef7da3c20b1c16374ae6b8') throw Error('Release payload hash mismatch');
const release = JSON.parse(zlib.inflateSync(Buffer.from(payload,'base64')));
if(release.version!=='V40'||Object.keys(release.files).length!==27) throw Error('Unexpected release');
const allowed = /^(?:404\.html|index\.html|Osebni_Kuhar_Landing_V22\.html|Osebni_Kuhar_V1029_Brezplacna\.html|_headers|_redirects|robots\.txt|favicon\.svg|assets\/[a-zA-Z0-9-]+\.webp)$/;
const output = [];
for(const [name,entry] of Object.entries(release.files)){
 if(!allowed.test(name))throw Error('Unexpected file '+name);
 let result;
 if(entry.base){
  if(!allowed.test(entry.base)) throw Error('Unexpected base '+entry.base);
  const base=fs.readFileSync(path.join('base',entry.base));
  result=entry.ops?Buffer.concat(entry.ops.map(op=>Array.isArray(op)?base.subarray(op[0],op[1]):Buffer.from(op,'base64'))):base;
 }else result=Buffer.from(entry.data,'base64');
 if(sha(result)!==entry.hash)throw Error('File hash mismatch: '+name);
 output.push([name,result]);
}
fs.rmSync('dist',{recursive:true,force:true});
for(const [name,result] of output){const out=path.join('dist',name);fs.mkdirSync(path.dirname(out),{recursive:true});fs.writeFileSync(out,result);}
console.log('V40: verified '+output.length+' files; static free beta only');

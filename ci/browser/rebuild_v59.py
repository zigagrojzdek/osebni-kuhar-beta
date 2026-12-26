"""Rebuild exact V59 test candidates outside public dist; verify every byte."""
import base64,hashlib,json,pathlib,sys,zlib
from rebuild import rebuild
HERE=pathlib.Path(__file__).resolve().parent
P='63a1ab72f34f2b35f5d6095bdd89223f46f6196ea2967e86662a763a8b5b9f09'
F='8ce672fddc65f9601bfb21b59ec361f34fb5a74e55f61a53f4085ce7e9764d86'
def sha(b):return hashlib.sha256(b).hexdigest()
def patch(base,name,digest):
 p=json.loads(zlib.decompress(base64.b64decode((HERE/name).read_bytes())))
 if sha(base)!=p['base_sha256'] or p['sha256']!=digest:raise ValueError('Invalid base or expected digest')
 out=b''.join(base[x[0]:x[1]] if isinstance(x,list) else base64.b64decode(x) for x in p['ops'])
 if sha(out)!=digest:raise ValueError('Rebuilt digest mismatch')
 return out
if __name__=='__main__':
 out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
 (out/'index.html').write_bytes(patch(rebuild((HERE/'premium-base.html').read_bytes(),(HERE/'premium-delta.b64').read_bytes()),'v59-premium.b64',P))
 (out/'Osebni_Kuhar_V1029_Brezplacna.html').write_bytes(patch(pathlib.Path('dist/Osebni_Kuhar_V1029_Brezplacna.html').read_bytes(),'v59-free.b64',F))
 print('PASS exact V59 test candidates; no publishing',flush=True)

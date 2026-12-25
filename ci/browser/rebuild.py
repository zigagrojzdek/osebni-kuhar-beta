"""Rebuild the exact tested Premium HTML outside the public dist directory."""
import base64, hashlib, json, pathlib, sys, zlib
HERE=pathlib.Path(__file__).resolve().parent
EXPECTED='53fb197d0409b28159a912b915143bf339c763c0f23ae201f370f1834a1d9e3b'
def sha(b):return hashlib.sha256(b).hexdigest()
def rebuild(base, delta):
    p=json.loads(zlib.decompress(base64.b64decode(delta)))
    if sha(base)!=p['base_sha256'] or p['sha256']!=EXPECTED:raise ValueError('Base or expected digest mismatch')
    result=b''.join(base[x[0]:x[1]] if isinstance(x,list) else base64.b64decode(x) for x in p['ops'])
    if sha(result)!=EXPECTED:raise ValueError('Premium HTML digest mismatch')
    return result
if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('usage: rebuild.py BASE OUTPUT')
    out=pathlib.Path(sys.argv[2]);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(rebuild(pathlib.Path(sys.argv[1]).read_bytes(),(HERE/'premium-delta.b64').read_bytes()))
    print('PASS exact Premium HTML reconstructed; not published')

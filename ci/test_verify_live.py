import pathlib, unittest
from verify_live import verify, policy_for
D=pathlib.Path(__file__).resolve().parents[1]/'dist'
class Test(unittest.TestCase):
    def fake(self, fault=None):
        def fetch(path):
            final=path
            if path in ('/','/index.html','/Osebni_Kuhar_Landing_V22.html','/Osebni_Kuhar_Landing_V22'):
                final='/';f=D/'index.html'
            elif path=='/Osebni_Kuhar_V1029_Brezplacna': f=D/'Osebni_Kuhar_V1029_Brezplacna.html'
            elif path.startswith('/assets/') or path in ('/robots.txt','/favicon.svg'):f=D/path[1:]
            else:return (200 if fault=='open' and path=='/premium' else 404),{},b'',path
            body=f.read_bytes();h={}
            if f.suffix=='.html':h={'x-frame-options':'DENY','x-content-type-options':'nosniff','referrer-policy':'no-referrer','content-security-policy':"frame-ancestors 'none', "+policy_for(body),'strict-transport-security':'max-age=31536000','x-robots-tag':'noindex','permissions-policy':'camera=(), microphone=(), geolocation=()'}
            if fault=='hsts':h.pop('strict-transport-security',None)
            if fault=='csp':h['content-security-policy']="frame-ancestors 'none'"
            if fault=='stale':body+=b'wrong'
            if fault=='redirect' and path=='/index.html':final=path
            return 200,h,body,final
        return fetch
    def test_pass(self):verify(D,self.fake())
    def test_faults(self):
        for fault in ('hsts','csp','stale','redirect','open'):
            with self.subTest(fault=fault),self.assertRaises(ValueError):verify(D,self.fake(fault))
if __name__=='__main__':unittest.main()

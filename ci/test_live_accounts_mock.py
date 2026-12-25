import unittest, urllib.parse
from test_live_accounts import run
class Fake:
    def __init__(self): self.rows={}
    def call(self,method,path,token=None,body=None,representation=False):
        query=urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
        uid=query.get('user_id',['eq.'+token])[0][3:]
        if method=='POST':
            uid=body['user_id']
            if uid!=token: return 403,{}
            if uid in self.rows: return 409,{}
            self.rows[uid]=dict(body); return 201,[dict(body)]
        if uid!=token: return 200,[]
        row=self.rows.get(uid)
        if not row: return 200,[]
        if 'revision' in query and int(query['revision'][0][3:])!=row['revision']: return 200,[]
        if 'state->>v38_test' in query and query['state->>v38_test'][0][3:]!=row['state'].get('v38_test'): return 200,[]
        if method=='GET': return 200,[row.copy()]
        if method=='PATCH': row.update(body); return 200,[row.copy()]
        if method=='DELETE': return 200,[self.rows.pop(uid)]
        raise AssertionError(method)
class Checks(unittest.TestCase):
    def test_success_and_cleanup(self):
        f=Fake(); run(f,('a','a'),('b','b'),('a','a')); self.assertEqual(f.rows,{})
    def test_refuse_existing(self):
        f=Fake(); f.rows['a']={'user_id':'a','revision':7,'state':{'existing':True}}
        with self.assertRaisesRegex(RuntimeError,'start empty'): run(f,('a','a'),('b','b'),('a','a'))
        self.assertEqual(f.rows['a']['state'],{'existing':True})
    def test_detect_unsafe_cross_account(self):
        class Unsafe(Fake):
            def call(self,method,path,token=None,body=None,representation=False):
                if method=='GET' and token=='b' and 'user_id=eq.a' in path: return 200,[self.rows['a']]
                return super().call(method,path,token,body,representation)
        f=Unsafe()
        with self.assertRaisesRegex(RuntimeError,'cannot read A'): run(f,('a','a'),('b','b'),('a','a'))
        self.assertEqual(f.rows,{})
    def test_cleanup_after_lost_response(self):
        class LostResponse(Fake):
            def call(self,method,path,token=None,body=None,representation=False):
                result=super().call(method,path,token,body,representation)
                if method=='POST': raise OSError('synthetic lost response')
                return result
        f=LostResponse()
        with self.assertRaises(OSError): run(f,('a','a'),('b','b'),('a','a'))
        self.assertEqual(f.rows,{})
if __name__=='__main__': unittest.main()

import json,unittest
from verify_premium_api import anonymous,credentials,FREE_IDS
class Fake:
    def call(self,method,path,token=None,body=None):
        if path=='/auth/v1/settings':return 200,{}
        if path=='/auth/v1/user':return 401,{}
        if path.endswith('get_recipe_catalog'):return 200,[{'id':i} for i in range(47)]
        if path.endswith('get_recipe_details'):return 200,{'premium':False,'recipes':[{'id':i} for i in FREE_IDS]}
        if path.endswith('get_my_premium_status'):return 200,False
        return 403,{}
class Tests(unittest.TestCase):
    def test_anonymous(self): anonymous(Fake())
    def test_detect_exposure(self):
        class Unsafe(Fake):
            def call(self,method,path,token=None,body=None):
                if path.endswith('get_recipe_details'):return 200,{'premium':False,'recipes':[{'id':i} for i in FREE_IDS|{2}]}
                return super().call(method,path,token,body)
        with self.assertRaisesRegex(RuntimeError,'five free'): anonymous(Unsafe())
    def test_credentials(self):
        a={'email':'test-a@example.invalid','password':'SyntheticTest123!'};b={'email':'test-b@example.invalid','password':'SyntheticTest456!'}
        self.assertEqual(len(credentials(json.dumps({'dedicated_empty_accounts':True,'a':a,'b':b}))),2)
        for bad in ({'a':a,'b':b},{'dedicated_empty_accounts':True,'a':a,'b':a}):
            with self.assertRaises(RuntimeError): credentials(json.dumps(bad))
if __name__=='__main__':unittest.main()

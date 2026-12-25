#!/usr/bin/env python3
"""Read-only anonymous production checks; opt-in Auth/REST on two dedicated empty accounts.
Never print credentials, tokens, identities, or response bodies. No admin credentials.
"""
import argparse, base64, hashlib, json, os, sys, urllib.request
from test_live_accounts import Api, NoRedirect, require, run

ORIGIN='https://zojczxojdfdaedtuvang.supabase.co'
KEY='sb_publishable_9Hx3lCUuFu87vxRXlUS4lg_C9y02cPA'
CDN='https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/dist/umd/supabase.js'
SRI='FwcSWLQVADltHPNUvAcFYVAWQOxfo21+ooyn1d4/w2k41CctUzs4Fn9o3nO11RE7'
FREE_IDS={1,8,10,13,28}

def check_cdn():
    with urllib.request.build_opener(NoRedirect()).open(CDN,timeout=25) as r:
        body=r.read(500001)
    require(len(body)==223362 and base64.b64encode(hashlib.sha384(body).digest()).decode()==SRI,'live CDN exact pinned bytes and SRI')

def anonymous(api):
    code,d=api.call('GET','/auth/v1/settings')
    require(code==200 and isinstance(d,dict),'Auth settings endpoint reachable')
    code,d=api.call('GET','/auth/v1/user')
    require(code in (401,403),'Auth rejects missing user session')
    code,d=api.call('POST','/rest/v1/rpc/get_recipe_catalog',body={})
    require(code==200 and isinstance(d,list) and len(d)==47,'anonymous catalogue 47 summaries')
    code,d=api.call('POST','/rest/v1/rpc/get_recipe_details',body={})
    require(code==200 and isinstance(d,dict) and d.get('premium') is False and {r.get('id') for r in d.get('recipes',[])}==FREE_IDS,'anonymous receives only five free recipe details')
    code,d=api.call('POST','/rest/v1/rpc/get_my_premium_status',body={})
    require(code==200 and d is False,'anonymous premium status false')
    for table in ('profiles','ok_account_state','recipe_ingredients','payments'):
        code,d=api.call('GET','/rest/v1/'+table+'?select=*&limit=1')
        require(code in (401,403) or (code==200 and d==[]),'anonymous blocked from '+table)

def credentials(raw):
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get('dedicated_empty_accounts') is not True: raise RuntimeError('explicit dedicated empty accounts declaration required')
    out=[]
    for key in ('a','b'):
        obj=d.get(key,{})
        email=obj.get('email',''); password=obj.get('password','')
        if not isinstance(email,str) or '@' not in email: raise RuntimeError(f'Test account {key.upper()}: email missing or invalid')
        if not isinstance(password,str) or not password: raise RuntimeError(f'Test account {key.upper()}: password missing or invalid type')
        # Existing dedicated beta accounts may have legacy short passwords. This is not a registration policy.
        if len(password)<12 and email.casefold()!=f'ok-beta-{key}@example.com': raise RuntimeError(f'Test account {key.upper()}: short password permitted only for the designated legacy test identity')
        out.append((email,password))
    if out[0][0].casefold()==out[1][0].casefold(): raise RuntimeError('two distinct test accounts required')
    return out

def signed_in(api,raw):
    a,b=credentials(raw); sessions=[]
    try:
        for account in (a,b,a):
            uid,token=api.login(*account);sessions.append((uid,token))
            code,d=api.call('GET','/auth/v1/user',token)
            require(code==200 and isinstance(d,dict) and d.get('id')==uid,'real Auth login and user endpoint')
        require(sessions[0][1]!=sessions[2][1],'independent sessions for A')
        for _,token in sessions[:2]:
            code,d=api.call('POST','/rest/v1/rpc/get_recipe_details',token,{})
            require(code==200 and isinstance(d,dict) and isinstance(d.get('premium'),bool),'authenticated recipe endpoint')
            ids={r.get('id') for r in d.get('recipes',[])}
            require((len(ids)==47 if d['premium'] else ids==FREE_IDS),'entitlement matches returned recipe details')
        run(api,*sessions)
    finally:
        logout_ok=True
        for _,token in sessions:
            try:
                code,_=api.call('POST','/auth/v1/logout?scope=local',token)
                if code not in (200,204): logout_ok=False
            except Exception: logout_ok=False
        require(logout_ok,'all test sessions logged out')

def main():
    p=argparse.ArgumentParser();p.add_argument('--accounts',action='store_true'); a=p.parse_args()
    api=Api(ORIGIN,KEY)
    if a.accounts:
        raw=os.environ.get('OK_TEST_ACCOUNTS','')
        if not raw: print('SKIP authenticated test: dedicated account secret not configured'); return
        signed_in(api,raw)
    else:
        check_cdn(); anonymous(api)
    print('PASS requested premium API checks')
if __name__=='__main__':
    try: main()
    except RuntimeError as e: print('FAIL: '+str(e),file=sys.stderr);sys.exit(1)
    except Exception as e: print('FAIL: '+type(e).__name__,file=sys.stderr);sys.exit(1)

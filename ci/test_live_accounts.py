#!/usr/bin/env python3
"""Opt-in test for TWO dedicated, confirmed, empty beta accounts. Never run on real customers.
No credentials are saved. The script cleans up only its own marked test state.
Tests actual Auth and REST/RLS; not browser, email delivery or device sync.
"""
import argparse, getpass, json, os, sys, urllib.request, urllib.error, urllib.parse, uuid

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Api:
    def __init__(self,url,key): self.url=url.rstrip('/'); self.key=key
    def call(self,method,path,token=None,body=None,representation=False):
        h={'apikey':self.key,'Content-Type':'application/json'}
        if token: h['Authorization']='Bearer '+token
        if representation: h['Prefer']='return=representation'
        req=urllib.request.Request(self.url+path,data=None if body is None else json.dumps(body).encode(),headers=h,method=method)
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r: status,raw=r.status,r.read()
        except urllib.error.HTTPError as e: status,raw=e.code,e.read()
        try: data=json.loads(raw) if raw else None
        except ValueError: data=None
        return status,data
    def login(self,email,password):
        status,d=self.call('POST','/auth/v1/token?grant_type=password',body={'email':email,'password':password})
        if status!=200 or not isinstance(d,dict) or not d.get('access_token'): raise RuntimeError(f'Auth login failed (HTTP {status})')
        return d['user']['id'],d['access_token']

def require(ok,label):
    if not ok: raise RuntimeError(label)
    print('PASS:',label,flush=True)

def run(api, a, b, a2):
    ai,at=a; bi,bt=b; a2i,a2t=a2
    require(ai!=bi and ai==a2i,'distinct A/B and second login A')
    base='/rest/v1/ok_account_state'; marker=str(uuid.uuid4()); created=[]
    def path(uid,revision=None): return base+'?user_id=eq.'+urllib.parse.quote(uid)+(f'&revision=eq.{revision}' if revision is not None else '')
    def read(uid,t):
        code,d=api.call('GET',path(uid),t)
        if code!=200 or not isinstance(d,list): raise RuntimeError(f'GET state failed HTTP {code}')
        return d
    def insert(uid,t):
        # Track before the request: the server may commit even if the response is lost.
        created.append((uid,t))
        code,d=api.call('POST',base,t,{'user_id':uid,'state':{'v38_test':marker},'revision':0},True)
        require(code in (200,201) and isinstance(d,list) and len(d)==1,'own insert')
    def update(uid,t,rev,body): return api.call('PATCH',path(uid,rev),t,body,True)
    # Never overwrite nonempty state, even in a dedicated account.
    require(not read(ai,at) and not read(bi,bt),'both test accounts start empty')
    try:
        insert(ai,at)
        require(read(ai,a2t)[0]['state'].get('v38_test')==marker,'second A session reads own state')
        require(not read(ai,bt),'B cannot read A')
        code,d=update(ai,bt,0,{'revision':77}); require(code in (401,403) or (code==200 and d==[]),'B cannot update A')
        code,d=api.call('DELETE',path(ai),bt,representation=True); require(code in (401,403) or (code==200 and d==[]),'B cannot delete A')
        code,d=update(ai,a2t,0,{'revision':1,'state':{'v38_test':marker,'device':2}}); require(code==200 and isinstance(d,list) and len(d)==1,'second A session updates revision')
        code,d=update(ai,at,0,{'revision':1,'state':{'v38_test':marker,'device':1}}); require(code==200 and d==[],'stale A update rejected')
        require(read(ai,at)[0]['revision']==1,'A sees latest revision')
        insert(bi,bt)
        require(not read(bi,at),'A cannot read B')
    finally:
        cleanup_ok=True
        for uid,t in created:
            try:
                rows=read(uid,t)
                if not rows: continue
                if rows[0]['state'].get('v38_test')!=marker:
                    cleanup_ok=False; continue
                # match both revision and marker, never delete data replaced meanwhile
                p=path(uid,rows[0]['revision'])+'&state->>v38_test=eq.'+marker
                code,d=api.call('DELETE',p,t,representation=True)
                if code!=200 or not isinstance(d,list) or len(d)!=1 or read(uid,t): cleanup_ok=False
            except Exception: cleanup_ok=False
        require(cleanup_ok,'cleanup of marked test rows')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--url',required=True); p.add_argument('--dedicated-empty-test-accounts',action='store_true'); a=p.parse_args()
    u=urllib.parse.urlsplit(a.url)
    if not a.dedicated_empty_test_accounts or u.scheme!='https' or not u.hostname or not u.hostname.endswith('.supabase.co') or u.path not in ('','/') or u.query or u.fragment or u.username: p.error('requires HTTPS Supabase project URL and explicit dedicated test account flag')
    key=os.environ.get('OK_TEST_PUBLISHABLE_KEY') or getpass.getpass('Supabase publishable key: ')
    if not key.startswith('sb_publishable_'): p.error('publishable key required; never use secret/service-role key')
    api=Api(a.url,key)
    email_a=input('Dedicated test A email: '); pass_a=getpass.getpass('A password: ')
    email_b=input('Dedicated test B email: '); pass_b=getpass.getpass('B password: ')
    sessions=[]
    try:
        for email,pw in ((email_a,pass_a),(email_b,pass_b),(email_a,pass_a)): sessions.append(api.login(email,pw))
        run(api,*sessions)
    finally:
        for _,token in sessions:
            try: api.call('POST','/auth/v1/logout?scope=local',token)
            except Exception: pass
    return 0
if __name__=='__main__':
    try: sys.exit(main())
    except (RuntimeError, urllib.error.URLError, KeyError, IndexError, ValueError) as e:
        print('FAIL: '+(str(e) if isinstance(e,RuntimeError) else type(e).__name__),file=sys.stderr); sys.exit(1)

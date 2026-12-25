#!/usr/bin/env python3
"""Read-only smoke verification for the exact release, without login or credentials."""
import argparse, hashlib, html, pathlib, re, time, urllib.error, urllib.parse, urllib.request

DEFAULT_ORIGIN = 'https://snowy-salad-bc3f.zigagrojzdek.workers.dev'

def sha(data): return hashlib.sha256(data).hexdigest()

def check(ok, msg):
    if not ok: raise ValueError(msg)

def policy_for(body):
    for tag in re.findall(r'<meta\b[^>]*>',body.decode('utf-8'),re.I):
        if re.search(r'http-equiv\s*=\s*["\']Content-Security-Policy["\']',tag,re.I):
            m=re.search(r'\bcontent\s*=\s*"([^"]+)"',tag,re.I)
            if m: return html.unescape(m.group(1)).strip().rstrip(';')+"; frame-ancestors 'none'"
    raise ValueError('Missing meta CSP')

def verify(dist, fetch):
    dist=pathlib.Path(dist)
    pages={'/':'index.html','/Osebni_Kuhar_V1029_Brezplacna':'Osebni_Kuhar_V1029_Brezplacna.html'}
    for path,name in pages.items():
        status,headers,body,final=fetch(path)
        check(status==200 and sha(body)==sha((dist/name).read_bytes()),'Wrong release content '+path)
        check(final==path,'Unexpected final URL '+path+': '+final)
        for h,v in {'x-frame-options':'deny','x-content-type-options':'nosniff','referrer-policy':'no-referrer'}.items():
            check(headers.get(h,'').lower()==v,'Missing/wrong '+h+' '+path)
        csp=headers.get('content-security-policy','')
        check(policy_for(body) in [x.strip() for x in csp.split(',')],'Full CSP mismatch '+path)
        check('max-age=31536000' in headers.get('strict-transport-security','').lower(),'HSTS missing '+path)
        check('noindex' in headers.get('x-robots-tag','').lower(),'Noindex missing '+path)
        check(all(x in headers.get('permissions-policy','').replace(' ','') for x in ('camera=()','microphone=()','geolocation=()')),'Permissions policy missing '+path)
    for name in ('/Osebni_Kuhar_Landing_V22.html','/Osebni_Kuhar_Landing_V22','/index.html'):
        status,headers,body,final=fetch(name)
        check(status==200 and final=='/' and sha(body)==sha((dist/'index.html').read_bytes()),'Legacy redirect failed '+name)
    for f in sorted(dist.rglob('*')):
        if f.is_file() and (f.parent.name=='assets' or f.name in ('robots.txt','favicon.svg')):
            name='/'+f.relative_to(dist).as_posix();status,_,body,_=fetch(name)
            check(status==200 and sha(body)==sha(f.read_bytes()),'Asset mismatch '+name)
    for name in ('/premium','/Osebni_Kuhar_V1029_Premium.html','/PREBERI.md','/_headers','/_redirects','/release.b64','/build.mjs','/base/Osebni_Kuhar_V1029_Brezplacna.html','/.git/config','/not-a-page-ok-beta-ci'):
        status,_,_,_=fetch(name);check(status==404,'Private/missing route not 404 '+name)
    print('PASS exact landing and free app, security headers, redirects, assets, closed routes',flush=True)

def fetcher(origin):
    base=urllib.parse.urlsplit(origin)
    check(base.scheme=='https' and base.netloc and not base.username and base.path in ('','/') and not base.query and not base.fragment,'HTTPS origin required')
    class SameOrigin(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            nxt=urllib.parse.urlsplit(newurl)
            check((nxt.scheme,nxt.netloc)==(base.scheme,base.netloc),'Cross-origin redirect')
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(SameOrigin())
    def fetch(path):
        req=urllib.request.Request(origin.rstrip('/')+path,headers={'Cache-Control':'no-cache','User-Agent':'OsebniKuhar-release-check/1.0'})
        try: response=opener.open(req,timeout=15)
        except urllib.error.HTTPError as e: response=e
        with response as r:
            return r.status,{k.lower():', '.join(r.headers.get_all(k)) for k in r.headers.keys()},r.read(),urllib.parse.urlsplit(r.geturl()).path
    return fetch

def main():
    p=argparse.ArgumentParser();p.add_argument('--origin',default=DEFAULT_ORIGIN);p.add_argument('--dist',default='dist');p.add_argument('--attempts',type=int,default=1);p.add_argument('--delay',type=int,default=15);a=p.parse_args()
    for attempt in range(1,a.attempts+1):
        try: verify(a.dist,fetcher(a.origin));return
        except (ValueError,OSError) as exc:
            print(f'Attempt {attempt}/{a.attempts}: {exc}',flush=True)
            if attempt==a.attempts: raise SystemExit(1)
            time.sleep(a.delay)
if __name__=='__main__':main()

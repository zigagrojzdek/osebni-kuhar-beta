"""Actual browser against the shipped app and production Supabase, two dedicated accounts.
Served on loopback only; no logs/screenshots/traces containing credentials or test data.
"""
import os, sys, json, pathlib, threading, functools, http.server, time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from verify_premium_api import ORIGIN,KEY,credentials
from test_live_accounts import Api,require
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass

def audit(pg,label):
    p=os.environ.get('OK_AXE_JS')
    if not p or not pathlib.Path(p).is_file():
        print('AXE SKIP '+label+': package unavailable',flush=True);return
    try:
        pg.evaluate(pathlib.Path(p).read_text())
        data=pg.evaluate("async()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});return {violations:r.violations.map(v=>({id:v.id,impact:v.impact,count:v.nodes.length})),incomplete:r.incomplete.length}}")
        print('AXE '+label+' '+json.dumps(data,sort_keys=True),flush=True)
    except Exception as e:print('AXE ERROR '+label+' '+type(e).__name__,flush=True)

def main():
    site=pathlib.Path(sys.argv[1]).resolve();raw=os.environ.get('OK_TEST_ACCOUNTS','')
    if not raw: raise RuntimeError('Dedicated account secret missing')
    a,b=credentials(raw)
    require(a[0].lower()=='ok-beta-a@example.com' and b[0].lower()=='ok-beta-b@example.com','only designated test accounts')
    api=Api(ORIGIN,KEY); sessions=[]; baseline=False; contexts=[]
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(site)))
    threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/index.html'
    def state(uid,t):
        c,d=api.call('GET','/rest/v1/ok_account_state?user_id=eq.'+uid,t)
        if c!=200 or not isinstance(d,list):raise RuntimeError('State read failed')
        return d
    try:
        for account in (a,b):sessions.append(api.login(*account))
        require(sessions[0][0]!=sessions[1][0] and all(not state(*s) for s in sessions),'test accounts distinct and empty');baseline=True
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ.get('OK_CHROMIUM') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
            try:
                def page(width=390):
                    ctx=browser.new_context(viewport={'width':width,'height':844},reduced_motion='reduce',accept_downloads=False);contexts.append(ctx)
                    ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith((url.rsplit('/',1)[0]+'/',ORIGIN+'/', 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/dist/umd/supabase.js')) else r.abort())
                    pg=ctx.new_page();pg.errors=[];pg.net=[]
                    pg.on('pageerror',lambda e:pg.errors.append('script error'))
                    def response(r):
                        if r.url.startswith(ORIGIN+'/auth/v1/token'):pg.net.append(('token',r.status))
                        elif r.url.startswith(ORIGIN+'/rest/v1/profiles'):pg.net.append(('profile',r.status))
                        elif r.url.startswith(ORIGIN+'/rest/v1/rpc/get_recipe_details'):pg.net.append(('catalog',r.status))
                        elif r.url.startswith(ORIGIN+'/rest/v1/ok_account_state'):pg.net.append(('state',r.status))
                    pg.on('response',response);pg.goto(url,wait_until='domcontentloaded',timeout=45000)
                    wait(pg,"typeof _sb!=='undefined' && !!_sb && typeof AUTH!=='undefined' && AUTH.status==='free'",30,'guest readiness');return pg
                def wait(pg,expr,seconds,label):
                    until=time.monotonic()+seconds
                    while time.monotonic()<until:
                        if pg.evaluate(expr):return
                        pg.wait_for_timeout(250)
                    raise RuntimeError(label+' timed out')
                def login(pg,account,sync):
                    pg.evaluate('openAuthModal()');pg.locator('#auth-email').fill(account[0]);pg.locator('#auth-password').fill(account[1]);pg.locator('#auth-submit-btn').click()
                    deadline=time.monotonic()+60;handled=[]
                    try:
                        while time.monotonic()<deadline:
                            if pg.evaluate('cloudReady&&!accountLoading'):break
                            if pg.locator('#pk895-confirm').is_visible():
                                label=pg.locator('#pk895-accept').inner_text()
                                if label not in handled:
                                    if label=='Prenesi':pg.locator('#pk895-cancel').click()
                                    elif label=='Sinhroniziraj':pg.locator('#pk895-accept' if sync else '#pk895-cancel').click()
                                    else:raise RuntimeError('Unexpected account dialog')
                                    handled.append(label)
                            elif pg.locator('#auth-msg.error').count() and pg.locator('#auth-msg.error').is_visible():raise RuntimeError('Browser login returned error message')
                            pg.wait_for_timeout(250)
                        require(pg.evaluate('!!AUTH.user&&cloudReady&&!accountLoading'),'browser account ready')
                        require(pg.evaluate('pk990Sync()')==sync,'browser explicit sync choice')
                    except Exception as e:
                        print('Browser login diagnostics:',json.dumps({'network':pg.net,'script_errors':len(pg.errors),'exception':type(e).__name__}),flush=True)
                        raise
                def settled(pg):
                    wait(pg,'cloudReady&&!cloudJob&&cloudDirty===cloudSaved',35,'cloud save')
                def logout(pg):
                    pg.evaluate('window.__testOut=signOut();void 0');wait(pg,'!AUTH.user&&!accountLoading',30,'browser logout')
                    require(pg.evaluate('!ok17Full()&&recipes.filter(recipeHasDetails).length===5'),'browser logout purges protected recipes')
                p=page();require(p.evaluate('!ok17Full()&&recipes.filter(recipeHasDetails).length===5&&!rc10PaymentReady()'),'guest recipe and payment gate')
                audit(p,'premium guest home');login(p,a,True);settled(p)
                require(p.evaluate('AUTH.status==="premium"&&ok17Full()&&recipes.filter(recipeHasDetails).length===47'),'real Premium entitlement loads all 47 recipe details')
                p.evaluate("v4ToggleFavorite(1)");settled(p);require(p.evaluate('v4Favorites.has(1)'),'first session saves favorite')
                # Build a real synthetic future day, not a simulated entitlement.
                p.evaluate('''()=>{Object.assign(tdeeState,calculateNutritionProfile({age:34,height:182,weight:88,gender:"m",activityFactor:1.375,goal:"loss"}));pk89PlanDate=v4Date();saveState();v5Home();const date=v4Date(v4Shift(new Date(),1));const rs=recipes.filter(r=>v52CanUse(r.id));const ms=rs.slice(0,3).map((r,i)=>pk85Meal({recipeId:r.id,scale:finePortionOptions(r)[0].scale,portions:i===1?2:1}));if(ms.some(m=>!m))throw Error('fixture');pk85StoreDay(date,ms);window.__testDay=date;}''');settled(p)
                require(p.evaluate('pk85Read()[__testDay]?.meals?.length===3'),'weekly plan written through application')
                p.evaluate("editorialGo('today')");require(p.locator('.ok58-ideas').is_visible(),'V58 personal selection visible with genuine Premium access');audit(p,'premium member home')
                p.locator('.ok58-ideas [data-mode=quick]').click();require(p.evaluate('ok58IdeaList("quick","all",v4Date(),[]).length>0'),'real Premium quick selection')
                p.evaluate("editorialGo('recipes')");p.locator('#recipes-grid [data-recipe-id="10"] button').first.click();p.locator('#modal [data-cooked="10"]').filter(visible=True).first.click();p.evaluate('closeModal()');settled(p)
                p.evaluate("editorialGo('progress')");require(p.locator('.ok59-panel').is_visible() and p.evaluate('ok59Week(v5Stats()).variety===1'),'V59 real Premium cooked challenge increments');audit(p,'premium progress')
                p.evaluate("editorialGo('today')");p.locator('.ok33-cta').click();require(p.locator('#view-9.active').count()==1,'weekly planner opens')
                q=page(320);login(q,a,True);settled(q)
                require(q.evaluate('ok17Full()&&v4Favorites.has(1)&&pk85Read()[v4Date(v4Shift(new Date(),1))]?.meals?.[1]?.portions===2'),'second browser restores week, portions and favorites')
                require(q.evaluate('(v4Cooking[v4Date()]||[]).includes(10)'),'second browser restores cooked record');q.evaluate('v4ToggleFavorite(8)');settled(q)
                p.evaluate('v4ToggleFavorite(10)');wait(p,"cloudError.startsWith('Druga naprava')",30,'conflict')
                p.evaluate('window.__testRetry=retryCloudSave();void 0');p.locator('#pk895-confirm').wait_for(state='visible');p.locator('#pk895-accept').click();wait(p,'cloudReady&&!accountLoading&&cloudError===""',35,'conflict reload');settled(p)
                require(p.evaluate('v4Favorites.has(8)&&!v4Favorites.has(10)'),'actual conflict dialog restores newer revision')
                r=page(390);login(r,b,False);settled(r)
                require(r.evaluate('AUTH.status==="free"&&!ok17Full()&&!v4Favorites.has(1)&&recipes.filter(recipeHasDetails).length===5'),'account B isolated and free-only')
                r.evaluate('v4ToggleFavorite(13)');settled(r)
                require(r.locator('.ok58-ideas').count()==0,'free account cannot see Premium selection');r.evaluate("editorialGo('progress')");require(r.locator('.ok59-panel').count()==0,'free account cannot see Premium challenges');audit(r,'signed-in free progress');require('ok_synced_extras_v1' not in state(*sessions[1])[0]['state'],'local-only choice does not send weekly extras')
                require('ok_synced_extras_v1' in state(*sessions[0])[0]['state'],'opt-in persists weekly extras')
                require(p.evaluate('document.documentElement.scrollWidth<=innerWidth') and q.evaluate('document.documentElement.scrollWidth<=innerWidth'),'320 and 390 browser layouts fit')
                for pg in (p,q,r):logout(pg);require(not pg.errors,'no uncaught browser JavaScript errors')
                # Separate free build: no real account or data, no protected routes.
                fctx=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce');contexts.append(fctx);fctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(url.rsplit('/',1)[0]+'/') else route.abort());fp=fctx.new_page();fp.goto(url.rsplit('/',1)[0]+'/Osebni_Kuhar_V1029_Brezplacna.html',wait_until='domcontentloaded');audit(fp,'standalone free home');fp.evaluate("editorialGo('recipes')");audit(fp,'standalone free recipes')
            finally:
                for ctx in contexts:
                    try:
                        for pg in ctx.pages:
                            try:pg.evaluate("async()=>{if(AUTH.user)await _sb.auth.signOut({scope:'local'})}")
                            except Exception:pass
                        ctx.close()
                    except Exception:pass
                browser.close()
    finally:
        ok=True
        for uid,t in sessions:
            try:
                if baseline:
                    rows=state(uid,t)
                    if rows:
                        # Only dedicated accounts verified empty at start; conditional delete avoids overwriting concurrent edits.
                        c,d=api.call('DELETE',f'/rest/v1/ok_account_state?user_id=eq.{uid}&revision=eq.{rows[0]["revision"]}',t,representation=True)
                        if c!=200 or len(d or [])!=1 or state(uid,t):ok=False
                c,_=api.call('POST','/auth/v1/logout?scope=local',t)
                if c not in (200,204):ok=False
            except Exception:ok=False
        server.shutdown();server.server_close();require(ok,'dedicated test state cleaned and API sessions logged out')
if __name__=='__main__':
    try:main();print('PASS isolated real Premium browser test')
    except RuntimeError as e:print('FAIL:',str(e));sys.exit(1)
    except Exception as e:print('FAIL:',type(e).__name__);sys.exit(1)

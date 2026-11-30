"""Worker-dependent clearance must not weaken the worker-free table transport."""
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from app.fetching.oneoff import BrowserSession
from app.fetching.protection import RouteBudget
from app.fetching.tables import collect_table
from app.fetching.identity import camoufox_context as native_identity_context
from tests.integration.test_browser_tables import table_html
from tests.unit.test_table_sources import SOURCE


@pytest.fixture
def worker_challenge(monkeypatch):
    from tests.unit.test_logic import settings

    monkeypatch.setattr('app.settings._settings', settings())
    hits=[]
    private_hits=[]
    class Private(BaseHTTPRequestHandler):
        def do_GET(self):
            private_hits.append(self.path);self.send_response(200);self.end_headers();self.wfile.write(b'private')
        def log_message(self,*args):pass
    private_server=ThreadingHTTPServer(('127.0.0.1',0),Private)
    private_thread=Thread(target=private_server.serve_forever,daemon=True);private_thread.start()
    options={'table_action':None,'clear':True,'worker_target':None,'overlay':False,'private_url':f'http://127.0.0.1:{private_server.server_port}/secret','private_hits':private_hits}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(('GET',self.path))
            mismatches=[name for name,value in options.get('required_headers',{}).items() if self.headers.get(name)!=value]
            if mismatches:
                options.setdefault('header_mismatches',[]).extend(mismatches)
                body=b'<title>Header mismatch</title>'
                self.send_response(403);self.send_header('Content-Length',str(len(body)))
                self.end_headers();self.wfile.write(body);return
            status=200
            if self.path=='/delayed-rows':
                import time
                time.sleep(.25)
                body=json.dumps({'model':'Loaded after GET'}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
                self.end_headers();self.wfile.write(body);return
            if self.path=='/clear':
                self.send_response(200)
                if options['clear']:self.send_header('Set-Cookie','fixture_clearance=proof; Path=/; HttpOnly; SameSite=Lax')
                body=json.dumps({'ready':options['clear']}).encode()
                self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
                self.end_headers();self.wfile.write(body);return
            if 'fixture_clearance=proof' not in self.headers.get('Cookie',''):
                status=403
                code="postMessage('ready')"
                if options['worker_target']:
                    code=f"fetch({json.dumps(options['worker_target'])}).catch(()=>null).then(()=>postMessage('ready'))"
                html='''<title>Just a moment...</title><div class="cf-browser-verification">Checking your browser</div>
                <script>const worker=new Worker(URL.createObjectURL(new Blob([__WORKER__],{type:'text/javascript'})));
                worker.onmessage=()=>{worker.terminate();fetch('/clear').then(r=>r.json()).then(v=>{if(v.ready)location.reload()})};</script>'''.replace('__WORKER__',json.dumps(code))
            else:
                html='<title>Product</title>'+table_html(pages=options.get('pages',8),identical=True,rows_per_page=15,action=options['table_action'])
                if options.get('wide_pager'):
                    html+='<style>#pager{position:fixed;right:20px;top:20px}</style>'
                if options['overlay']:
                    html+='''<div id="consent-overlay" style="position:fixed;inset:0;z-index:999999;background:white" onclick="window.overlayClicks=(window.overlayClicks||0)+1"><button>Accept all cookies</button><button>Reject optional cookies</button><button>Buy now</button></div>'''
            body=html.encode()
            self.send_response(status);self.send_header('Content-Type','text/html');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

        def do_POST(self):
            hits.append(('POST',self.path));self.send_response(200);self.end_headers()

        def log_message(self,*args):pass

    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    origin=f'http://127.0.0.1:{server.server_port}'
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()

    async def private(url):
        candidate=urlsplit(url);expected=urlsplit(origin)
        return (candidate.hostname,candidate.port)!=(expected.hostname,expected.port)

    async def no_geo(*args,**kwargs):return None
    async def context(browser,*args,**kwargs):return await browser.new_context(service_workers='block')
    for module in ('app.fetching.oneoff','app.fetching.chromium_destinations','app.fetching.chromium_resources','app.fetching.firefox_policy'):
        monkeypatch.setattr(module+'.url_is_private',private)
    monkeypatch.setattr('app.fetching.geo.exit_geo',no_geo)
    monkeypatch.setattr('app.fetching.identity.identity_for',no_geo)
    monkeypatch.setattr('app.fetching.identity.camoufox_context',context)
    try:yield origin,hits,options
    finally:
        server.shutdown();server.server_close();thread.join()
        private_server.shutdown();private_server.server_close();private_thread.join()


def session(*,table):
    return BrowserSession('camoufox',table_dedicated=table,timeout_s=20,
        budget=RouteBudget(counters={},click_allowed=False,clicks_limit=0,wait_seconds=5,solver_skip='not_requested'))


async def test_ordinary_worker_challenge_control(worker_challenge):
    origin,_,_=worker_challenge
    browser=session(table=False)
    try:
        await browser.start()
        status,html,_,_=await browser.get(origin+'/product')
        assert status==200 and 'Mock part' in html,(browser.traces,html,worker_challenge[1])
    finally:await browser.close()


async def test_worker_clearance_then_complete_readonly_table(worker_challenge):
    origin,hits,_=worker_challenge
    browser=session(table=True)
    try:
        await browser.start()
        status,html,final,step=await browser.get(origin+'/product')
        assert status==200 and 'Mock part' in html
        assert final==origin+'/product' and step=='wait'
        captured=await collect_table(browser.page,SOURCE)
        assert captured['complete'] is True
        assert captured['pages']==8
        assert captured['rows']==[['Mock A','2011-09','']]*120
        assert ('GET','/clear') in hits
        assert not browser.page.workers
    finally:await browser.close()


async def test_clearance_does_not_authorize_table_posts(worker_challenge):
    origin,hits,options=worker_challenge
    options['table_action']="fetch('/write',{method:'POST'}).catch(()=>null)"
    browser=session(table=True)
    try:
        await browser.start()
        status,html,_,_=await browser.get(origin+'/product')
        assert status==200 and 'Mock part' in html
        captured=await collect_table(browser.page,SOURCE|{'max_seconds':3})
        assert captured['complete'] is False
        assert captured['reason'] in ('unsupported_method','table_request_denied')
        assert not any(method=='POST' for method,_ in hits)
    finally:await browser.close()


async def test_bootstrap_worker_private_request_is_denied_before_contact(worker_challenge):
    from app.fetching.destinations import DestinationDenied
    origin,_,options=worker_challenge
    options['worker_target']=options['private_url']
    browser=session(table=True)
    try:
        await browser.start()
        with pytest.raises(DestinationDenied):
            await browser.get(origin+'/product')
        assert options['private_hits']==[]
        assert not any(c['name']=='fixture_clearance' for c in await browser.context.cookies())
    finally:await browser.close()


async def test_only_url_cookies_cross_after_auxiliary_browser_destruction(worker_challenge,monkeypatch):
    origin,_,_=worker_challenge
    original_start=BrowserSession.start
    auxiliaries=[]
    async def start(self):
        result=await original_start(self)
        if self.clearance_bootstrap:
            auxiliaries.append(self)
            await self.context.add_cookies([{'name':'aux_foreign','value':'fixture','domain':'foreign.example.test','path':'/'}])
        return result
    monkeypatch.setattr(BrowserSession,'start',start)
    browser=session(table=True)
    try:
        await browser.start()
        native_add=browser.context.add_cookies
        async def add(cookies):
            assert auxiliaries and all(not a._browser.is_connected() for a in auxiliaries)
            await native_add(cookies)
        browser.context.add_cookies=add
        status,html,_,_=await browser.get(origin+'/product')
        assert status==200 and 'Mock part' in html
        cookies=await browser.context.cookies()
        assert any(c['name']=='fixture_clearance' for c in cookies)
        assert not any(c['name']=='aux_foreign' for c in cookies)
    finally:await browser.close()


async def test_cancelled_bootstrap_closes_its_browser_without_cookie_handoff(worker_challenge,monkeypatch):
    origin,hits,options=worker_challenge;options['clear']=False
    original_start=BrowserSession.start;auxiliaries=[]
    async def start(self):
        result=await original_start(self)
        if self.clearance_bootstrap:auxiliaries.append(self)
        return result
    monkeypatch.setattr(BrowserSession,'start',start)
    browser=session(table=True)
    try:
        await browser.start()
        task=asyncio.create_task(browser.get(origin+'/product'))
        async with asyncio.timeout(15):
            while ('GET','/clear') not in hits:await asyncio.sleep(.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):await task
        assert auxiliaries and all(not a._browser.is_connected() for a in auxiliaries)
        assert not any(c['name']=='fixture_clearance' for c in await browser.context.cookies())
    finally:await browser.close()


@pytest.mark.parametrize('headers',[{}, {'User-Agent':'FixtureBrowser/1.0','X-Catalogue-Locale':'en-GB'}],ids=['default-headers','custom-headers'])
async def test_runtime_challenge_route_uses_the_same_worker_free_handoff(worker_challenge,headers):
    from app.fetching.document_policy import bind_document_policy
    from app.jobs.runner import JobRunner

    origin,_,options=worker_challenge
    options['required_headers']=headers
    browser=session(table=True)
    async def record(*args):pass
    runner=SimpleNamespace(browser='camoufox',config={'page_timeout_seconds':20,'max_duration_minutes':None,'headers':headers},
        route_budget=lambda:browser.budget,tiers=SimpleNamespace(can_escalate=lambda host:False),
        running_seconds=lambda:0,_request_tier=lambda ctx:None,_record_trace=record,add_error=lambda *args,**kw:None)
    try:
        await browser.start()
        await browser.page.set_extra_http_headers(headers)
        browser._native_document_policy=await bind_document_policy(browser.page,'camoufox',origin+'/product',destination_policy=lambda target:target.startswith(origin+'/'))
        response=await browser.page.goto(origin+'/product')
        assert response.status==403
        ctx=SimpleNamespace(page=browser.page,proxy_info=None,session=None,request=SimpleNamespace(user_data={}))
        assert await JobRunner._challenge_route(runner,ctx,'127.0.0.1',origin+'/product')=='wait'
        captured=await collect_table(browser.page,SOURCE)
        assert captured['complete'] is True and len(captured['rows'])==120
        assert options.get('header_mismatches',[])==[]
    finally:await browser.close()


async def test_auxiliary_load_preserves_the_parent_stopped_host_policy(worker_challenge,monkeypatch):
    from app.fetching.oneoff import HostStopped,host_label
    origin,_,_=worker_challenge
    stopped='https://www.example.test/previously-stopped'
    browser=session(table=True)
    browser.failures[host_label(stopped)]={'host':host_label(stopped),'url':stopped,'trace':{}}
    async def recover(page,url,*,destination_policy,**kwargs):
        # The external browser transport must consult this effective policy
        # before dispatching a redirect. Exercise the parent-owned predicate.
        from app.fetching.destinations import resolved
        await resolved(destination_policy(stopped))
        return 'wait'
    monkeypatch.setattr('app.fetching.table_clearance.recover_table_clearance',recover)
    try:
        await browser.start()
        with pytest.raises(HostStopped):await browser.get(origin+'/product',destination_policy=lambda target:True)
    finally:await browser.close()


async def test_blocked_pagination_does_not_activate_consent_overlay(worker_challenge):
    origin,_,options=worker_challenge;options['overlay']=True
    browser=session(table=True)
    try:
        await browser.start()
        status,_,_,_=await browser.get(origin+'/product')
        assert status==200
        captured=await collect_table(browser.page,SOURCE|{'max_seconds':2})
        assert not captured['complete'] and captured['pages']==1,captured
        assert captured['reason'] in ('time_limit','action_error')
        assert await browser.page.locator('.current').text_content()=='1'
        assert await browser.page.locator('#consent-overlay').is_visible()
        assert await browser.page.evaluate('window.overlayClicks||0')==0
    finally:await browser.close()


async def test_real_identity_preset_keeps_edge_pager_operational(worker_challenge,monkeypatch,caplog):
    from copy import deepcopy
    import logging
    from app.fetching.identity import new_camoufox_identity
    origin,_,options=worker_challenge;options.update(pages=2,wide_pager=True)
    ident=new_camoufox_identity('linux','158',None)
    ident.preset=deepcopy(ident.preset)
    ident.preset['screen'].update(width=1920,height=1080,availWidth=1920,availHeight=1080)
    async def fixed_identity(*args,**kwargs):return ident
    monkeypatch.setattr('app.fetching.identity.identity_for',fixed_identity)
    monkeypatch.setattr('app.fetching.identity.camoufox_context',native_identity_context)
    caplog.set_level(logging.INFO,logger='app.fetching.tables')
    browser=session(table=True)
    try:
        await browser.start()
        status,_,_,_=await browser.get(origin+'/product')
        assert status==200
        captured=await collect_table(browser.page,SOURCE|{'max_seconds':8},debug=True)
        assert captured['complete'] and captured['pages']==2,captured
        geometry=await browser.page.evaluate('({inner:[innerWidth,innerHeight],outer:[outerWidth,outerHeight],screen:[screen.width,screen.height]})')
        assert geometry['screen']==[1920,1080]
        traces=[json.loads(r.getMessage().split('table input diagnostics ',1)[1]) for r in caplog.records if r.getMessage().startswith('table input diagnostics ')]
        assert traces and any(e['type']=='click' and e['pager'] and e['trusted'] for t in traces for e in t['events']),traces
    finally:await browser.close()


@pytest.mark.parametrize('block_heavy',[True,False])
async def test_blocked_lazy_images_do_not_hold_real_table_data_pending(worker_challenge,block_heavy):
    origin,hits,options=worker_challenge;options['pages']=2
    options['table_action']="""
      document.querySelector('.current').textContent='2';next.disabled=true;
      window.lazyImages=Array.from({length:3},(_,n)=>{const img=new Image();img.src='/lazy-'+n+'.jpg';return img});
      fetch('/delayed-rows').then(r=>r.json()).then(data=>{
        body.innerHTML='<tr><td>'+data.model+'</td><td>2024</td><td></td></tr>';
      });
    """
    browser=session(table=True)
    browser.block_heavy_resources=block_heavy
    try:
        await browser.start()
        status,_,_,_=await browser.get(origin+'/product');assert status==200
        captured=await collect_table(browser.page,SOURCE|{'max_seconds':8})
        assert captured['complete'] and captured['pages']==2,captured
        assert captured['rows'][-1]==['Loaded after GET','2024','']
        assert ('GET','/delayed-rows') in hits
        assert any(path.startswith('/lazy-') for _,path in hits) is (not block_heavy)
    finally:await browser.close()

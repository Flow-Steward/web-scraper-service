"""Cookie bounds and native bootstrap authorization fail closed."""
import asyncio
from types import SimpleNamespace

import pytest

from app.fetching.firefox_policy import FirefoxPolicyBridge
from app.fetching.table_clearance import bounded_cookies
from tests.unit.test_firefox_policy_bridge import call


@pytest.mark.parametrize('cookies',[[{}]*129,[{'value':'x'*65536}]])
def test_clearance_cookie_limits(cookies):
    with pytest.raises(ValueError):bounded_cookies(cookies)


@pytest.mark.parametrize('ready',[False,True])
async def test_bootstrap_readiness_requires_native_privacy_guard(ready):
    bridge=await FirefoxPolicyBridge(bootstrap_private_guard=True).start()
    try:
        result=await call(bridge,'/ready',{'privateAccess':True,'bootstrapPrivateGuard':ready})
        assert result.json()['allow'] is ready
    finally:await bridge.close()


async def test_denied_unowned_bootstrap_resource_revokes_current_attempt(monkeypatch):
    async def private(url):return True
    monkeypatch.setattr('app.fetching.firefox_policy.url_is_private',private)
    bridge=await FirefoxPolicyBridge(bootstrap_private_guard=True).start()
    guard=SimpleNamespace(page=SimpleNamespace(context=object()),generation='current',active=True,errors=[])
    try:
        nonce,_=bridge.prepare(guard)
        assert (await call(bridge,'/enroll',{'nonce':nonce,'tabId':3,'storeId':'bootstrap'})).json()['allow']
        assert (await call(bridge,'/bound',{'tabId':3,'storeId':'bootstrap','generation':'current'})).json()['allow']
        assert not (await call(bridge,'/private-redirect',{'url':'http://127.0.0.1/private'})).json()['allow']
        assert len(guard.errors)==1
    finally:await bridge.close()


async def test_click_wait_cancellation_keeps_the_dispatched_click_charged(monkeypatch):
    from app.fetching.protection import RouteBudget,run_route
    dispatched=asyncio.Event()
    async def wait(*args,**kwargs):return False
    async def clicked(*args,**kwargs):
        dispatched.set();await asyncio.Event().wait()
    monkeypatch.setattr('app.fetching.protection.wait_for_pass',wait)
    monkeypatch.setattr('app.fetching.protection.click_checkbox_traced',clicked)
    budget=RouteBudget(counters={},click_allowed=True,clicks_limit=1)
    task=asyncio.create_task(run_route(object(),budget))
    await dispatched.wait();task.cancel()
    with pytest.raises(asyncio.CancelledError):await task
    assert budget.counters['clicks_used']==1
    assert not budget.click_usable()


@pytest.fixture
def recovery_transport(monkeypatch):
    from app.fetching import oneoff
    state={'aux_status':200,'final_status':200,'clean':True,'imported':False,'closed':False}
    class Context:
        async def cookies(self,urls):return []
        async def add_cookies(self,cookies):state['imported']=bool(cookies)
    class Aux:
        def __init__(self,*args,**kwargs):
            self.context=Context()
            async def cookies(urls):return [{'name':'proof','value':'fixture','domain':'example.test','path':'/'}]
            self.context.cookies=cookies
            self._browser=SimpleNamespace(is_connected=lambda:not state['closed'])
            self._browser._wss_firefox_policy_bridge=SimpleNamespace(bootstrap_is_clean=lambda:state['clean'])
            self._native_document_policy=SimpleNamespace(raise_if_denied=lambda:None)
        async def start(self):return self
        async def get(self,*args,**kwargs):return state['aux_status'],'<title>Product</title><h1>Ready</h1>','https://example.test/item',None
        async def close(self):state['closed']=True
    context=Context();context.browser=SimpleNamespace(_wss_table_worker_isolation=True)
    async def goto(*args,**kwargs):return SimpleNamespace(status=state['final_status'])
    native=SimpleNamespace(raise_if_denied=lambda:None,document_status=lambda status:status)
    page=SimpleNamespace(context=context,_wss_native_document_policy=native,goto=goto)
    async def settled(*args,**kwargs):return True
    async def detect(*args,**kwargs):return SimpleNamespace(kind='none')
    monkeypatch.setattr(oneoff,'BrowserSession',Aux)
    monkeypatch.setattr('app.fetching.challenge.settle',settled)
    monkeypatch.setattr('app.fetching.challenge.detect_page',detect)
    return page,state


@pytest.mark.parametrize('stage',['aux_status','final_status'])
async def test_proxy_auth_rejection_remains_resumable(recovery_transport,stage):
    from app.fetching.proxy_auth import ProxyAuthenticationRequired
    from app.fetching.table_clearance import recover_table_clearance
    page,state=recovery_transport;state[stage]=407
    with pytest.raises(ProxyAuthenticationRequired):
        await recover_table_clearance(page,'https://example.test/item',proxy='http://proxy.example.test:8000',variant=None,budget=object(),timeout_s=1)
    assert state['closed']


async def test_handoff_rejects_a_privacy_verdict_lost_during_teardown(recovery_transport):
    from app.fetching.table_clearance import recover_table_clearance
    page,state=recovery_transport;state['clean']=False
    with pytest.raises(RuntimeError):
        await recover_table_clearance(page,'https://example.test/item',proxy=None,variant=None,budget=object(),timeout_s=1)
    assert state['closed'] and not state['imported']


@pytest.mark.parametrize('cancel',[False,True])
async def test_native_privacy_verdict_survives_binding_revocation(monkeypatch,cancel):
    entered=asyncio.Event();release=asyncio.Event()
    async def private(url):
        entered.set();await release.wait();return True
    monkeypatch.setattr('app.fetching.firefox_policy.url_is_private',private)
    bridge=await FirefoxPolicyBridge(bootstrap_private_guard=True).start()
    task=asyncio.create_task(bridge._dispatch('/private-redirect',{'url':'http://127.0.0.1/private'}))
    try:
        await entered.wait();bridge.revoke_all()
        if cancel:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):await task
        else:
            release.set();assert not (await task)['allow']
        assert not bridge.bootstrap_is_clean()
    finally:
        task.cancel();await asyncio.gather(task,return_exceptions=True);await bridge.close()


async def test_transport_overload_revokes_bootstrap_handoff():
    import httpx
    bridge=await FirefoxPolicyBridge(bootstrap_private_guard=True).start()
    bridge.MAX_CONNECTIONS=1
    writer=None
    try:
        _,writer=await asyncio.open_connection('127.0.0.1',int(bridge.origin.rsplit(':',1)[1]))
        async with asyncio.timeout(1):
            while not bridge._tasks:await asyncio.sleep(0)
        with pytest.raises(httpx.HTTPError):
            await call(bridge,'/private-redirect',{'url':'https://example.test/resource'})
        assert not bridge.bootstrap_is_clean()
    finally:
        if writer is not None:writer.close();await writer.wait_closed()
        await bridge.close()


def test_destination_failure_message_has_safe_reason_without_secret_url():
    from app.setup_ops import _browser_failure_message
    from app.fetching.destinations import DestinationDenied
    exc=DestinationDenied('https://user:private-password@example.test/path?token=private-token','private_bootstrap_resource')
    message=_browser_failure_message(exc)
    assert 'private_bootstrap_resource' in message and 'https' in message
    assert 'private-password' not in message and 'private-token' not in message and 'example.test' not in message
    assert 'private-password' not in _browser_failure_message(DestinationDenied(exc.url,'private-password'))
    assert 'private-token' not in _browser_failure_message(RuntimeError('private-token'))
    widget=_browser_failure_message(DestinationDenied('https://connect.facebook.net/widget.js','private_resource_redirect'),'https://supplier.example/item')
    assert 'filtered_vendor=True' in widget and 'facebook' not in widget and 'supplier' not in widget

"""Cookie-only clearance handoff into the immutable worker-free table browser."""
from __future__ import annotations

import asyncio
import json


def needs_clearance_bootstrap(page):
    browser = getattr(getattr(page, 'context', None), 'browser', None)
    return getattr(browser, '_wss_table_worker_isolation', False) is True


def bounded_cookies(cookies):
    # Native cookies(URL) supplies URL-applicable cookies, never storage state,
    # scripts, worker registrations or third-party cookies. Keep values private.
    if len(cookies) > 128 or len(json.dumps(cookies).encode()) > 65536:
        raise ValueError('clearance cookie limit exceeded')
    return cookies


async def recover_table_clearance(page, url, *, proxy, variant, budget, timeout_s,
                                  destination_policy=None, block_heavy_resources=True,
                                  trace=None, after_wait=None, proxy_tier=None, headers=None):
    from app.fetching.challenge import detect_html, detect_page, settle
    from app.fetching.oneoff import BrowserSession
    from app.fetching.proxy_auth import ProxyAuthenticationRequired, is_proxy_auth_failure

    native = getattr(page, '_wss_native_document_policy', None)
    if native is None or budget is None or not needs_clearance_bootstrap(page):
        return None
    native.raise_if_denied()
    auxiliary = BrowserSession('camoufox', proxy=proxy, variant=variant, budget=budget,
        proxy_tier=proxy_tier, timeout_s=max(1, timeout_s), clearance_bootstrap=True,
        block_heavy_resources=block_heavy_resources)
    steps = trace if trace is not None else []
    closed = False
    try:
        async with asyncio.timeout(timeout_s):
            await auxiliary.start()
            if headers:
                await auxiliary.page.set_extra_http_headers(headers)
            await auxiliary.context.add_cookies(bounded_cookies(await page.context.cookies([url])))
            status, html, final, step = await auxiliary.get(url, destination_policy=destination_policy,
                after_challenge_wait=after_wait, challenge_steps=steps)
            if is_proxy_auth_failure(status=status, proxy_used=bool(proxy)):
                raise ProxyAuthenticationRequired()
            if status is None or not 200 <= status < 400 or detect_html(html, status).kind != 'none':
                return None
            # The native policy has already approved every redirect. Only cookies
            # applicable to the originally requested product cross the boundary.
            cookies = bounded_cookies(await auxiliary.context.cookies([url]))
            if not cookies:
                return None
            if auxiliary._native_document_policy is not None:
                auxiliary._native_document_policy.raise_if_denied()
            await auxiliary.close()
            if auxiliary._browser.is_connected():
                raise RuntimeError('clearance browser did not close')
            closed = True
            bridge = getattr(auxiliary._browser, '_wss_firefox_policy_bridge', None)
            if bridge is None or not bridge.bootstrap_is_clean():
                raise RuntimeError('clearance privacy verdict incomplete or denied')
            native.raise_if_denied()
            await page.context.add_cookies(cookies)
            response = await page.goto(url, wait_until='load', timeout=timeout_s * 1000)
            native.raise_if_denied()
            if not await settle(page, min(20, timeout_s)):
                return None
            native.raise_if_denied()
            status = native.document_status(response.status if response else None)
            if is_proxy_auth_failure(status=status, proxy_used=bool(proxy)):
                raise ProxyAuthenticationRequired()
            if status is None or not 200 <= status < 400 or (await detect_page(page, status)).kind != 'none':
                return None
            if not steps:
                steps.append({'step':'wait', 'outcome':'passed', 'seconds':0})
            return step or 'wait'
    except TimeoutError:
        native.raise_if_denied()
        return None
    finally:
        if not closed:
            await auxiliary.close()

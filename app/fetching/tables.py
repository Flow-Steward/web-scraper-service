"""Bounded opt-in acquisition of settled, in-page paginated tables.

Never replaces product HTML, calls a framework API, or fetches table data outside
its existing native browser session. The ordinary request guards remain chained.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import re

from app.extraction.tables import unavailable
from app.fetching.navigation import NavigationAction

# This code only reads the DOM. Limits apply before data crosses the browser IPC.
_SNAPSHOT = r"""s => {
    const visible = el => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden' && !el.closest('[hidden], [aria-hidden="true"]');
    const tables = document.querySelectorAll(s.selector);
    if (tables.length !== 1 || tables[0].tagName !== 'TABLE') return {error:'table_missing'};
    const table = tables[0];
    const loaders = s.loading_selector ? Array.from(document.querySelectorAll(s.loading_selector)) : [];
    if (loaders.some(visible) || table.getAttribute('aria-busy') === 'true') return {loading:true};
    const empties = s.empty_selector ? Array.from(table.querySelectorAll(s.empty_selector)).filter(visible) : [];
    const headerCells = s.header_selector ? Array.from(table.querySelectorAll(s.header_selector)) : [];
    if (headerCells.some(el => !['TD','TH'].includes(el.tagName) || Number(el.getAttribute('colspan') || '1') !== 1 || Number(el.getAttribute('rowspan') || '1') !== 1)) return {error:'unsupported_row'};
    const headers = headerCells.map(el => el.textContent);
    if (headers.length > 64) return {error:'column_limit'};
    const encode = value => new TextEncoder().encode(JSON.stringify(value)).length;
    let used = 80 + encode(headers) * 2 + headers.length * 9, rows = [], fragments = [], truncated = null;
    let width = s.expected_width || headers.length || null;
    if (headers.length && width !== headers.length) return {error:'column_mismatch'};
    const rowIds = s.row_identity ? empties.slice(0, 1).map(s.row_identity) : null;
    const allRows = table.querySelectorAll(s.row_selector);
    for (const row of allRows) {
        if (!visible(row) || empties.some(empty => empty === row || row.contains(empty))) continue;
        const cells = Array.from(row.querySelectorAll(s.cell_selector));
        if (row.tagName !== 'TR' || !cells.length || cells.length > 64 || cells.some(cell => !['TD','TH'].includes(cell.tagName) || cell.parentElement !== row || Number(cell.getAttribute('colspan') || '1') !== 1 || Number(cell.getAttribute('rowspan') || '1') !== 1)) return {error:'unsupported_row'};
        if (width === null) width = cells.length;
        if (cells.length !== width) return {error:'column_mismatch'};
        const values = cells.map(cell => cell.textContent);
        const fragment = '<tr>' + cells.map(cell => cell.outerHTML).join('') + '</tr>';
        const size = encode([values, fragment]);
        if (rows.length >= s.remaining_rows) {truncated='row_limit';break;}
        if (used + size > s.remaining_bytes) {truncated='byte_limit';break;}
        used += size; rows.push(values);fragments.push(fragment);
        if (rowIds) rowIds.push(s.row_identity(row));
    }
    if (used > s.remaining_bytes) return {error:'byte_limit'};
    let index = 1, next = null;
    if (s.next_selector) {
        const indices = document.querySelectorAll(s.current_page_selector);
        if (indices.length !== 1 || !/^\d+$/.test(indices[0].textContent.trim())) return {error:'page_sequence'};
        index = Number(indices[0].textContent.trim());
        const controls = document.querySelectorAll(s.next_selector);
        // A disappearing pager does not prove its terminal page was reached.
        if (controls.length !== 1) return {error:'pager_missing'};
        const el = controls[0];
        if ((el.textContent || '').length > 200 || (el.getAttribute('aria-label') || '').length > 200 || (el.getAttribute('href') || '').length > 2048) return {error:'unsafe_control'};
        const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true' || !!el.closest('.disabled, [disabled], [aria-disabled="true"]');
        next = {disabled, visible:visible(el), label:(el.getAttribute('aria-label') || el.textContent || '').trim(), href:el.getAttribute('href')};
    }
    return {index, headers, rows, fragments, next, used, truncated, width, row_ids:rowIds, empty:empties.length > 0, ready:rows.length > 0 || empties.length > 0 || !!truncated};
}"""

_ROW_IDENTITY = """() => {
    const ids = new WeakMap();
    let next = 0;
    return node => {
        if (!ids.has(node)) ids.set(node, ++next);
        return ids.get(node);
    };
}"""

_REVALIDATE = r"""(el, expected) => {
    const source=expected.source;
    return el.isConnected && location.href === expected.url && document.querySelectorAll(source.selector).length === 1 &&
        el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden' &&
        getComputedStyle(el).pointerEvents !== 'none' && !el.closest('[hidden]') &&
        document.querySelectorAll(source.next_selector).length === 1 && document.querySelector(source.next_selector) === el &&
        !el.disabled && el.getAttribute('aria-disabled') !== 'true' && !el.closest('.disabled,[disabled],[aria-disabled="true"]') &&
        !el.closest('form,[inert],[aria-hidden="true"]') && !el.form && !el.hasAttribute('download') &&
        (!el.getAttribute('target') || el.getAttribute('target') === '_self') &&
        (el.getAttribute('aria-label') || el.textContent || '').trim() === expected.label &&
        el.getAttribute('href') === expected.href &&
        document.querySelector(source.current_page_selector)?.textContent.trim() === String(expected.index);
}"""

_INPUT_PROBE = r"""el => {
    const events=[], types=['pointerdown','pointerup','click'];
    const rect=()=>{const r=el.getBoundingClientRect();return [r.x,r.y,r.width,r.height]};
    const before=rect();
    const handler=e=>{
        if(events.length<6) events.push({type:e.type,trusted:e.isTrusted===true,
            pager:e.target===el || !!(e.target && e.target.nodeType && el.contains(e.target)),
            x:e.clientX,y:e.clientY,button:e.button});
    };
    for(const type of types) window.addEventListener(type,handler,true);
    return {
        take:()=>({events,before,after:rect(),connected:el.isConnected,
            viewport:[innerWidth,innerHeight],client:[document.documentElement.clientWidth,document.documentElement.clientHeight],
            outer:[outerWidth,outerHeight],focused:document.activeElement===el}),
        close:()=>{for(const type of types) window.removeEventListener(type,handler,true)}
    };
}"""


async def _resolved(value):
    return await value if inspect.isawaitable(value) else value


async def collect_table(page, source: dict, *, before_action=None, cancelled=None, pace_action=None, on_progress=None, resource_policy=None, restart_document=None, debug=False) -> dict:
    """Collect raw ordered cells and HTML; incomplete captures remain evidence only."""
    result = unavailable()
    max_pages = min(64, max(1, int(source.get("max_pages", 32))))
    max_rows = min(10000, max(1, int(source.get("max_rows", 2000))))
    max_bytes = min(4 * 1024 * 1024, max(1, int(source.get("max_bytes", 1024 * 1024))))
    max_seconds = min(120.0, max(.01, float(source.get("max_seconds", 30))))
    fragments = []
    original_url = page.url
    lease = None
    expected_width = None
    pinned_table = None
    row_identity = None
    previous_rows = None
    deadline = asyncio.get_running_loop().time() + max_seconds
    stage = 'capture'
    waiting = 'start'

    def stop(reason, complete=False):
        result.update(complete=complete, reason=reason)
        from html import escape
        headers = ''.join('<th>' + escape(value) + '</th>' for value in result['headers'])
        html = '<table><thead><tr>' + headers + '</tr></thead><tbody>' + ''.join(fragments) + '</tbody></table>'
        fits = len(html.encode('utf-8')) <= max_bytes
        result['html'] = html if fits else ''
        if complete and not fits:
            result.update(complete=False, reason='byte_limit')
        return result

    async def is_cancelled():
        return bool(await _resolved(cancelled())) if cancelled else False

    def remaining():
        return max(.001, deadline - asyncio.get_running_loop().time())

    async def quiet():
        if lease is None:
            return False
        result = await lease.quiescent(remaining(), quiet_s=.1)
        lease.raise_if_denied()
        return result

    async def table_is_current():
        return pinned_table is not None and await pinned_table.evaluate(
            "(el, selector) => el.isConnected && document.querySelectorAll(selector).length === 1 && document.querySelector(selector) === el",
            source['selector'],
        )

    async def read_snapshot():
        return await page.evaluate(_SNAPSHOT, source | {
            'remaining_rows': max_rows - len(result['rows']),
            'remaining_bytes': max_bytes - result['bytes'],
            'expected_width': expected_width,
            'row_identity': row_identity,
        })

    async def settled(expected_index):
        nonlocal waiting
        prior = None
        stable_since = None
        loop = asyncio.get_running_loop()
        while True:
            lease.raise_if_denied()
            waiting = 'network_quiescence'
            if not await quiet():
                return {'error': 'time_limit'}
            if lease.load_failure:
                return {'error': lease.load_failure}
            if await is_cancelled():
                return {'error': 'cancelled'}
            if page.url != original_url:
                return {'error': 'document_changed'}
            if not await table_is_current():
                return {'error': 'table_changed'}
            snapshot = await read_snapshot()
            if snapshot.get('error'):
                return snapshot
            if not snapshot.get('loading') and snapshot.get('ready'):
                if snapshot['index'] != expected_index:
                    waiting = 'page_index'
                    # During a transition, the old page is allowed to remain
                    # visible until its loading indicator/page index changes.
                    if snapshot['index'] != expected_index - 1 or expected_index == 1:
                        return {'error': 'page_sequence'}
                elif (snapshot['row_ids'], snapshot['rows']) == previous_rows:
                    # Firefox can update the pager before its request reaches
                    # either network observer. Wait for fresh rows or a native
                    # failure within the existing deadline. A re-render can
                    # legitimately preserve every cell value.
                    waiting = 'new_rows'
                    prior, stable_since = None, None
                else:
                    waiting = 'dom_stability'
                    signature = json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
                    if signature == prior:
                        if stable_since is not None and loop.time() - stable_since >= .1:
                            # Native completion must still be quiet after the
                            # DOM stabilizes: an early page index/disabled Next
                            # does not prove its asynchronous rows have arrived.
                            if not await quiet():
                                return {'error': 'time_limit'}
                            if lease.load_failure:
                                return {'error': lease.load_failure}
                            verified = await read_snapshot()
                            lease.raise_if_denied()
                            if json.dumps(verified, ensure_ascii=False, sort_keys=True) == signature:
                                return snapshot
                            prior, stable_since = None, None
                    else:
                        prior, stable_since = signature, loop.time()
            else:
                waiting = 'loading' if snapshot.get('loading') else 'rows'
                prior, stable_since = None, None
            await asyncio.sleep(.05)

    try:
        async with asyncio.timeout(max_seconds):
            if await is_cancelled():
                return stop('cancelled')
            policy = getattr(page, '_wss_native_document_policy', None)
            if policy is None:
                return stop('unsupported_browser')
            policy.raise_if_denied()
            if source.get('current_page_selector') and restart_document is not None:
                initial_index = await page.evaluate(r"""selector => {
                    const indices = document.querySelectorAll(selector);
                    return indices.length === 1 && /^\d+$/.test(indices[0].textContent.trim()) ? Number(indices[0].textContent.trim()) : null;
                }""", source['current_page_selector'])
                if initial_index is not None and initial_index != 1:
                    action = NavigationAction('table_reset', 'Reload table start', original_url)
                    if before_action and not await _resolved(before_action(action)):
                        return stop('policy_denied')
                    if pace_action:
                        await _resolved(pace_action(action))
                    policy.raise_if_denied()  # Never clear a prior security denial by rebinding.
                    if await is_cancelled():
                        return stop('cancelled')
                    if not await _resolved(restart_document()) or page.url != original_url:
                        return stop('document_changed')
                    policy = getattr(page, '_wss_native_document_policy', None)
                    if policy is None:
                        return stop('unsupported_browser')
                    policy.raise_if_denied()
            lease = await policy.enable_table_readonly(resource_policy=resource_policy)
            if not await quiet():
                return stop('time_limit')
            pinned_table = await page.locator(source['selector']).element_handle(timeout=max_seconds * 1000)
            if source.get('next_selector') and getattr(lease.guard, 'bridge', None) is not None:
                row_identity = await page.evaluate_handle(_ROW_IDENTITY)
            index = 1
            while True:
                stage = 'settle_page'
                snapshot = await settled(index)
                if snapshot.get('error'):
                    return stop(snapshot['error'])
                if result['pages'] and snapshot['headers'] != result['headers']:
                    return stop('headers_changed')
                expected_width = snapshot.get('width') or expected_width
                result['headers'] = snapshot['headers']
                result['rows'].extend(snapshot['rows'])
                fragments.extend(snapshot['fragments'])
                result['bytes'] += snapshot['used']
                result['pages'] += 1
                if on_progress:
                    await _resolved(on_progress())
                if snapshot.get('truncated'):
                    return stop(snapshot['truncated'])
                control = snapshot.get('next')
                if control is None or control['disabled']:
                    return stop('finished', True)
                if result['pages'] >= max_pages:
                    return stop('page_limit')
                if len(result['rows']) >= max_rows:
                    return stop('row_limit')
                if not control['visible']:
                    return stop('pager_hidden')
                if not re.fullmatch(r'(?:next(?:\s+page)?|[»›→>])', control['label'], re.I):
                    return stop('unsafe_control')
                href = control['href']
                if href and not href.startswith('#'):
                    return stop('document_navigation')
                action = NavigationAction('table', control['label'], original_url)
                stage = 'pager_lookup'
                element = await page.locator(source['next_selector']).element_handle(timeout=3000)
                probe = None
                try:
                    stage = 'pager_policy'
                    if before_action and not await _resolved(before_action(action)):
                        return stop('policy_denied')
                    if await is_cancelled():
                        return stop('cancelled')
                    if pace_action:
                        stage = 'pager_pace'
                        await _resolved(pace_action(action))
                    lease.raise_if_denied()
                    if await is_cancelled():
                        return stop('cancelled')
                    if not await table_is_current():
                        return stop('table_changed')
                    expected = {'source': source, 'url': original_url, 'label': control['label'], 'href': href, 'index': index}
                    stage = 'pager_revalidate'
                    if element is None or not await element.evaluate(_REVALIDATE, expected):
                        return stop('stale_control')
                    if debug:
                        probe = await element.evaluate_handle(_INPUT_PROBE)
                    # Native input can outlast a fixed 3-second timeout (for
                    # example while a page handles pointer events). Keep trusted
                    # clicks, bounded by both the action cap and capture deadline.
                    stage = 'pager_click'
                    await element.click(timeout=min(10000, remaining() * 1000))
                finally:
                    if probe is not None:
                        try:
                            async with asyncio.timeout(1):
                                metrics = await probe.evaluate('p=>p.take()')
                                await probe.evaluate('p=>p.close()')
                                await probe.dispose()
                            logging.getLogger(__name__).info('table input diagnostics %s',json.dumps(metrics,separators=(',',':')))
                        except Exception as exc:
                            logging.getLogger(__name__).info('table input diagnostics unavailable error_type=%s',type(exc).__name__)
                    if element is not None:
                        await element.dispose()
                if row_identity is not None:
                    previous_rows = (snapshot['row_ids'], snapshot['rows'])
                index += 1
    except TimeoutError:
        return stop((lease.stop_reason if lease else None) or 'time_limit')
    except Exception as exc:
        # Emit only fixed diagnostic signals, never merchant markup, URLs,
        # script bodies, headers, credentials or arbitrary exception text.
        message = str(exc)[:8192].lower()
        signals = [name for name, pattern in (
            ('pointer_intercepted', 'intercepts pointer events'),
            ('outside_viewport', 'outside of the viewport'),
            ('not_visible', 'not visible'), ('not_stable', 'not stable'),
            ('api_signature', 'unexpected keyword'), ('js_reference', 'is not defined'),
            ('click_dispatched', 'performing click action'),
            ('navigation_wait', 'waiting for scheduled navigations'),
            ('element_ready', 'element is visible, enabled and stable'),
            ('scroll_done', 'done scrolling'),
        ) if pattern in message]
        logging.getLogger(__name__).warning('table acquisition failed stage=%s error_type=%s signals=%s',
                                           stage, type(exc).__name__, ','.join(signals) or 'none')
        reason = (lease.stop_reason if lease else None) or getattr(exc, 'reason', None) or 'action_error'
        return stop(reason)
    finally:
        if debug and lease is not None:
            try:
                async with asyncio.timeout(1):
                    state = await page.evaluate('''s=>{
                        const t=document.querySelector(s.selector), c=document.querySelector(s.current_page_selector);
                        const visible=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden' && !e.closest('[hidden],[aria-hidden="true"]');
                        const n=c?Number(c.textContent.trim()):null;
                        return {index:Number.isSafeInteger(n)?n:null,rows:t?t.querySelectorAll(s.row_selector).length:null,
                            loaders:s.loading_selector?[...document.querySelectorAll(s.loading_selector)].filter(visible).length:0};
                    }''',source)
                from hashlib import sha256
                from urllib.parse import urlsplit
                pending=getattr(lease.guard,'_table_pending',None)
                state.update(waiting=waiting,pending_count=len(pending) if isinstance(pending,dict) else None)
                if isinstance(pending,dict):
                    state['pending']=[{'digest':sha256(u.encode()).hexdigest()[:12],
                        'same_site':urlsplit(u).netloc==urlsplit(original_url).netloc,
                        'kind':next((suffix for suffix in ('.png','.jpg','.webp','.woff2','.woff','.js','.css','.json','.php') if urlsplit(u).path.endswith(suffix)),'other')}
                        for u in list(pending.values())[:8]]
                logging.getLogger(__name__).info('table state diagnostics %s',json.dumps(state,separators=(',',':')))
            except Exception as exc:
                logging.getLogger(__name__).info('table state diagnostics unavailable error_type=%s',type(exc).__name__)
        for handle in (row_identity, pinned_table):
            if handle is not None:
                try:
                    await handle.dispose()
                except Exception:
                    pass
        # The lease deliberately remains armed. Its native policy destroys the
        # old document and drains/cancels requests before releasing enforcement.

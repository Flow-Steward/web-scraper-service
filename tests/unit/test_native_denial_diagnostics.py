"""Native denials remain fail-closed while exposing only finite diagnostic labels."""

import pytest

from app.fetching.destinations import DestinationDenied
from app.fetching.firefox_policy import FirefoxPolicyBridge
from app.setup_ops import _browser_failure_message
from tests.unit.test_firefox_policy_bridge import bound_guard, call


@pytest.mark.parametrize('url,invalid,result,cause,scheme', [
    ('wss://secret-user:secret-password@resource.example/socket?token=secret-token', False, False, 'unsupported_scheme', 'wss'),
    ('ws://resource.example/socket?token=secret-token', False, False, 'unsupported_scheme', 'ws'),
    ('https://resource.example/private?token=secret-token', False, True, 'private_address', 'https'),
    ('https://resource.example/redirect?token=secret-token', True, False, 'malformed_redirect', 'https'),
    ('http://[invalid', False, False, 'malformed_url', 'other'),
    ('https://resource.example/fail', False, OSError('secret-error'), 'validation_error', 'https'),
    ('https://resource.example/timeout', False, TimeoutError('secret-error'), 'validation_timeout', 'https'),
])
async def test_native_privacy_denial_retains_safe_cause(monkeypatch, url, invalid, result, cause, scheme):
    async def private(_url):
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr('app.fetching.firefox_policy.url_is_private', private)
    bridge = await FirefoxPolicyBridge(bootstrap_private_guard=True).start()
    try:
        async def allowed(*args):
            return True
        guard, bound = await bound_guard(bridge, allowed)
        identity = {key: bound[key] for key in ('tabId', 'storeId', 'generation')}
        verdict = await call(bridge, '/private-redirect', identity | {'url': url, 'invalid': invalid})
        assert verdict.json()['allow'] is False
        assert not bridge.bootstrap_is_clean()
        assert len(guard.errors) == 1
        error = guard.errors[0]
        assert error.reason == 'private_resource_redirect'
        assert error.resource_diagnostics == {
            'cause': cause, 'mode': 'bootstrap', 'bound': True, 'economy': False,
        }
        message = _browser_failure_message(error)
        assert f'scheme={scheme}' in message
        assert f'cause={cause}' in message and 'mode=bootstrap' in message
        assert 'bound=True' in message and 'economy=False' in message
        assert all(secret not in message for secret in ('secret-', 'resource.example', '/private', '?token='))
    finally:
        await bridge.close()


def test_untrusted_denial_diagnostics_cannot_leak_or_crash_warning():
    error = DestinationDenied('https://resource.example/?token=secret-token', 'private_resource_redirect')
    error.resource_diagnostics = {
        'cause': 'secret-cause', 'mode': ['secret-mode'], 'bound': 'secret-bound',
        'economy': {'secret-economy': True}, 'url': 'secret-url',
    }
    message = _browser_failure_message(error)
    assert 'secret-' not in message and 'resource.example' not in message
    assert 'cause=' not in message and 'mode=' not in message and 'bound=' not in message


@pytest.mark.parametrize('scheme', ['ws', 'wss'])
def test_socket_vendor_classification_is_unknown_not_false(scheme):
    error = DestinationDenied(f'{scheme}://embed.tawk.to/socket?token=secret-token', 'private_resource_redirect')
    message = _browser_failure_message(error, 'https://catalogue.example/product')
    assert 'filtered_vendor=unknown' in message
    assert 'embed.tawk.to' not in message and 'secret-token' not in message

"""The active operator setting also governs already persisted run settings."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import apply_rules, merge_layers, respects_robots
from app.jobs.runner import JobRunner
from app.settings import load_settings


@pytest.fixture(params=[(None, True), ("0", False), ("1", True)], ids=["unset", "deny", "allow"])
def robots_policy(monkeypatch, request):
    override, permitted = request.param
    monkeypatch.setenv("WSS_API_TOKEN", "fixture-only-bearer")
    if override is None:
        monkeypatch.delenv("WSS_ALLOW_ROBOTS_OVERRIDE", raising=False)
    else:
        monkeypatch.setenv("WSS_ALLOW_ROBOTS_OVERRIDE", override)
    return load_settings(), permitted


async def test_persisted_request_still_needs_operator_permission(robots_policy):
    settings, permitted = robots_policy
    assert settings.robots_override_allowed is permitted
    assert respects_robots({}, settings)
    assert respects_robots({"respect_robots": True}, settings)
    robot = SimpleNamespace(is_allowed=lambda _url: False)
    runner = SimpleNamespace(config={"respect_robots": False}, settings=settings, _robots_for=AsyncMock(return_value=robot))
    assert await JobRunner.robots_allowed(runner, "https://example.test/blocked") is permitted
    assert runner._robots_for.await_count == (0 if permitted else 1)


@pytest.mark.parametrize("source", [None, "run_inputs", "site_settings", "profile_defaults"])
async def test_validate_respects_explicit_opt_in_and_operator_policy(monkeypatch, robots_policy, source):
    settings, permitted = robots_policy
    layers = {
        "run_inputs": {"site_url": "https://example.test/", "browser": "auto"},
        "site_settings": {},
        "profile_defaults": {},
    }
    if source is not None:
        layers[source]["respect_robots"] = False
    monkeypatch.setattr("app.core.config.url_is_private", AsyncMock(return_value=False))
    config, sources = merge_layers(**layers)
    fixed, errors, warnings = await apply_rules(config, {}, settings, {}, sources)
    assert errors == []
    assert fixed["respect_robots"] is (source is None or not permitted)
    denied = source is not None and not permitted
    assert [warning["code"] for warning in warnings] == (["robots_override_not_allowed"] if denied else [])
    assert sources["respect_robots"] == ("service_limit" if denied else source or "default")

"""The active operator setting also governs already persisted run settings."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import respects_robots
from app.jobs.runner import JobRunner
from app.settings import load_settings


@pytest.mark.parametrize("override, permitted", [(None, False), ("0", False), ("1", True)])
async def test_persisted_request_still_needs_operator_permission(monkeypatch, override, permitted):
    monkeypatch.setenv("WSS_API_TOKEN", "fixture-only-bearer")
    if override is None:
        monkeypatch.delenv("WSS_ALLOW_ROBOTS_OVERRIDE", raising=False)
    else:
        monkeypatch.setenv("WSS_ALLOW_ROBOTS_OVERRIDE", override)
    settings = load_settings()
    assert settings.robots_override_allowed is permitted
    assert respects_robots({}, settings)
    assert respects_robots({"respect_robots": True}, settings)
    robot = SimpleNamespace(is_allowed=lambda _url: False)
    runner = SimpleNamespace(config={"respect_robots": False}, settings=settings, _robots_for=AsyncMock(return_value=robot))
    assert await JobRunner.robots_allowed(runner, "https://example.test/blocked") is permitted
    assert runner._robots_for.await_count == (0 if permitted else 1)

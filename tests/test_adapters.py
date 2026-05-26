"""Tests for adapter config rendering."""
from __future__ import annotations

import pytest

from mimoswarm.adapters.config import SUPPORTED, render_adapter


@pytest.mark.parametrize("target", sorted(SUPPORTED))
def test_each_adapter_renders_base_url(target: str) -> None:
    out = render_adapter(target, api_key_var="$MIMO_API_KEY")
    assert "platform.xiaomimimo.com/v1" in out
    assert "$MIMO_API_KEY" in out


def test_unknown_adapter_returns_help() -> None:
    out = render_adapter("notatool")
    assert "Unknown target" in out
    for t in SUPPORTED:
        assert t in out

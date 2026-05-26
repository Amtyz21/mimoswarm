"""Tests for the JSON-extraction helper inside agents.base."""
from __future__ import annotations

from mimoswarm.agents.base import _extract_json


def test_extract_strips_fenced_block() -> None:
    raw = "```json\n{\"a\": 1, \"b\": [2, 3]}\n```"
    assert _extract_json(raw) == "{\"a\": 1, \"b\": [2, 3]}"


def test_extract_handles_no_fence() -> None:
    raw = "{\"hello\": \"world\"}"
    assert _extract_json(raw) == "{\"hello\": \"world\"}"


def test_extract_picks_first_balanced_object() -> None:
    raw = "Some prose. {\"a\": {\"b\": 1}} trailing junk {\"x\": 2}"
    assert _extract_json(raw) == "{\"a\": {\"b\": 1}}"


def test_extract_handles_multiline_fence() -> None:
    raw = "```json\n{\n  \"k\": 1\n}\n```\n"
    assert _extract_json(raw).replace(" ", "").replace("\n", "") == "{\"k\":1}"

"""Tests for ledger token accounting."""
from __future__ import annotations

from pathlib import Path

from mimoswarm.ledger import TokenLedger
from mimoswarm.schemas import TokenLedgerEntry


def _entry(agent: str, tokens: int, reasoning: int = 0, ms: int = 100) -> TokenLedgerEntry:
    return TokenLedgerEntry(
        agent=agent,
        subtask_id="t1",
        model="mimo-v2.5-thinking",
        prompt_tokens=tokens // 2,
        completion_tokens=tokens // 2,
        reasoning_tokens=reasoning,
        total_tokens=tokens,
        elapsed_ms=ms,
    )


def test_ledger_aggregates_per_agent() -> None:
    led = TokenLedger()
    led.record(_entry("planner", 1000, reasoning=400, ms=2000))
    led.record(_entry("worker_a", 500, reasoning=100, ms=900))
    led.record(_entry("worker_a", 750, reasoning=200, ms=800))
    led.record(_entry("critic", 250, ms=300))

    assert led.total_tokens == 2500
    assert led.total_reasoning_tokens == 700
    assert led.total_elapsed_ms == 4000
    assert led.by_agent() == {"planner": 1000, "worker_a": 1250, "critic": 250}


def test_ledger_persists_jsonl(tmp_path: Path) -> None:
    p = tmp_path / "ledger.jsonl"
    led = TokenLedger(persist_path=p)
    led.record(_entry("planner", 100))
    led.record(_entry("planner", 200))
    lines = p.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert "planner" in lines[0]


def test_ledger_summary_shape() -> None:
    led = TokenLedger()
    led.record(_entry("planner", 500))
    s = led.summary()
    assert s["total_calls"] == 1
    assert s["total_tokens"] == 500
    assert "generated_at" in s

"""Token accounting ledger — central source of truth for cost reporting."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from .schemas import TokenLedgerEntry


class TokenLedger:
    """In-memory token ledger that flushes to JSONL for post-run analysis."""

    def __init__(self, persist_path: Path | None = None) -> None:
        self.entries: list[TokenLedgerEntry] = []
        self.persist_path = persist_path
        if persist_path:
            persist_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, entry: TokenLedgerEntry) -> None:
        self.entries.append(entry)
        if self.persist_path:
            with self.persist_path.open("a", encoding="utf-8") as f:
                f.write(entry.model_dump_json() + "\n")

    @property
    def total_tokens(self) -> int:
        return sum(e.total_tokens for e in self.entries)

    @property
    def total_reasoning_tokens(self) -> int:
        return sum(e.reasoning_tokens for e in self.entries)

    @property
    def total_elapsed_ms(self) -> int:
        return sum(e.elapsed_ms for e in self.entries)

    def by_agent(self) -> dict[str, int]:
        """Aggregate total_tokens per agent."""
        out: dict[str, int] = {}
        for e in self.entries:
            out[e.agent] = out.get(e.agent, 0) + e.total_tokens
        return out

    def summary(self) -> dict[str, object]:
        return {
            "total_calls": len(self.entries),
            "total_tokens": self.total_tokens,
            "total_reasoning_tokens": self.total_reasoning_tokens,
            "total_elapsed_ms": self.total_elapsed_ms,
            "by_agent": self.by_agent(),
            "generated_at": datetime.now(UTC).isoformat(),
        }

    def write_summary_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.summary(), indent=2), encoding="utf-8")

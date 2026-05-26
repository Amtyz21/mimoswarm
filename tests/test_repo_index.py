"""Tests for repo indexing utilities."""
from __future__ import annotations

from pathlib import Path

from mimoswarm.memory.repo_index import build_repo_summary, gather_code_context


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_summary_lists_languages_and_layout(tmp_path: Path) -> None:
    _write(tmp_path / "src" / "a.py", "def hello(): pass\n")
    _write(tmp_path / "src" / "b.py", "x = 1\n")
    _write(tmp_path / "frontend" / "app.ts", "export const x = 1;\n")
    _write(tmp_path / "node_modules" / "ignored.js", "noop")
    _write(tmp_path / ".venv" / "ignored.py", "noop")

    s = build_repo_summary(tmp_path, max_files=10)
    assert "Total source files: 3" in s
    assert ".py: 2" in s
    assert ".ts: 1" in s
    # Ignored dirs absent
    assert "ignored.js" not in s
    assert "node_modules" not in s


def test_gather_code_context_truncates_large_files(tmp_path: Path) -> None:
    big = "x" * (40 * 1024)  # 40 KB single file
    _write(tmp_path / "big.py", big)
    ctx = gather_code_context(tmp_path, max_files=5, total_budget=80_000)
    assert "(truncated)" in ctx
    assert "big.py" in ctx


def test_gather_respects_total_budget(tmp_path: Path) -> None:
    for i in range(20):
        _write(tmp_path / f"f{i}.py", "y" * 8000)
    ctx = gather_code_context(tmp_path, max_files=20, total_budget=20_000)
    assert "context budget" in ctx
    assert len(ctx) < 25_000

"""Repository indexing — produces a compact summary and bounded code context for the planner."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

CODE_EXTS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt",
    ".rb", ".php", ".cs", ".cpp", ".cc", ".c", ".h", ".hpp", ".swift",
    ".scala", ".m", ".mm", ".vue", ".svelte", ".astro", ".sql",
}

IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", "target", ".idea", ".vscode", ".next", ".nuxt",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "coverage", "htmlcov",
    "site-packages",
}

MAX_FILE_BYTES = 32_768  # cap per file in code context


def _iter_code_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in IGNORED_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in CODE_EXTS:
            out.append(p)
    out.sort()
    return out


def build_repo_summary(root: Path, max_files: int = 50) -> str:
    """Build a planner-friendly textual summary: language mix, top-level layout, file count."""
    files = _iter_code_files(root)
    if not files:
        return f"Repository at {root} contains no recognised source files."

    by_ext = Counter(p.suffix.lower() for p in files)
    total = len(files)
    top_dirs = Counter(p.relative_to(root).parts[0] for p in files if p.is_relative_to(root))

    layout_lines = [f"  {d}/  ({n} files)" for d, n in top_dirs.most_common(8)]
    ext_lines = [f"  {ext}: {n}" for ext, n in by_ext.most_common(8)]

    sample_files = "\n".join(f"  - {p.relative_to(root)}" for p in files[:max_files])

    return (
        f"Repository: {root.resolve()}\n"
        f"Total source files: {total}\n\n"
        f"Top-level directories:\n" + "\n".join(layout_lines) + "\n\n"
        "Language mix:\n" + "\n".join(ext_lines) + "\n\n"
        f"Sample files (truncated to {max_files}):\n" + sample_files
    )


def gather_code_context(root: Path, max_files: int = 50, total_budget: int = 80_000) -> str:
    """Concatenate up to ``max_files`` source files into a single string, capped at total_budget chars."""
    files = _iter_code_files(root)[:max_files]
    chunks: list[str] = []
    used = 0
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if len(text) > MAX_FILE_BYTES:
            text = text[:MAX_FILE_BYTES] + "\n# ...(truncated)...\n"
        block = f"\n# === {p.relative_to(root)} ===\n{text}\n"
        if used + len(block) > total_budget:
            chunks.append(f"\n# ...(reached context budget {total_budget} chars; "
                          f"{len(files) - len(chunks)} files skipped)...\n")
            break
        chunks.append(block)
        used += len(block)
    return "".join(chunks)

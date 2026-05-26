"""Base agent — every specialist inherits this. Handles MiMo calls + ledger writes."""
from __future__ import annotations

import json
import time
from typing import Any

from pydantic import BaseModel, ValidationError

from ..client import MiMoClient
from ..ledger import TokenLedger
from ..schemas import TokenLedgerEntry


class BaseAgent:
    """Common behaviour: prompt MiMo, parse JSON-shaped output, log token usage."""

    name: str = "base"
    system_prompt: str = "You are a helpful AI agent."
    default_reasoning_effort: str = "medium"
    default_model: str | None = None

    def __init__(self, client: MiMoClient, ledger: TokenLedger) -> None:
        self.client = client
        self.ledger = ledger

    async def _call(
        self,
        user_prompt: str,
        subtask_id: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 4096,
        reasoning_effort: str | None = None,
        extra_system: str | None = None,
    ) -> str:
        """Single MiMo call. Records ledger entry. Returns raw content."""
        sys_prompt = self.system_prompt
        if extra_system:
            sys_prompt = sys_prompt + "\n\n" + extra_system
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ]
        t0 = time.monotonic()
        resp = await self.client.chat(
            messages=messages,
            model=self.default_model,
            temperature=temperature,
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort or self.default_reasoning_effort,
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        self.ledger.record(
            TokenLedgerEntry(
                agent=self.name,
                subtask_id=subtask_id,
                model=resp.model,
                prompt_tokens=resp.usage.prompt_tokens,
                completion_tokens=resp.usage.completion_tokens,
                reasoning_tokens=resp.usage.reasoning_tokens,
                total_tokens=resp.usage.total_tokens,
                elapsed_ms=elapsed_ms,
            )
        )
        return resp.content

    async def call_structured(
        self,
        user_prompt: str,
        schema: type[BaseModel],
        subtask_id: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
        reasoning_effort: str | None = None,
    ) -> BaseModel:
        """Call MiMo, expect JSON, validate against pydantic schema. One retry on parse failure."""
        schema_hint = json.dumps(schema.model_json_schema(), indent=2)
        extra = (
            "Respond with a single JSON object. "
            "It MUST validate against this JSON Schema:\n"
            f"```json\n{schema_hint}\n```\n"
            "Wrap the JSON in a ```json``` fenced block. No prose outside the block."
        )
        last_err: Exception | None = None
        for attempt in range(2):
            raw = await self._call(
                user_prompt=user_prompt,
                subtask_id=subtask_id,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort=reasoning_effort,
                extra_system=extra,
            )
            try:
                return schema.model_validate_json(_extract_json(raw))
            except (ValidationError, ValueError) as e:
                last_err = e
                if attempt == 0:
                    user_prompt = (
                        user_prompt
                        + "\n\nYour previous reply failed schema validation:\n"
                        + str(e)[:600]
                        + "\nReturn ONLY the JSON inside a ```json``` block."
                    )
                    continue
        raise RuntimeError(f"Agent {self.name} returned invalid JSON: {last_err}")


def _extract_json(text: str) -> str:
    """Extract a JSON object from a text response. Tolerant of fenced code blocks."""
    # Strip ```json ... ``` wrappers
    s = text.strip()
    if s.startswith("```"):
        # remove first fence line
        lines = s.split("\n")
        # drop opening fence
        if lines[0].startswith("```"):
            lines = lines[1:]
        # drop closing fence
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    # If multiple objects, take the first balanced one
    depth = 0
    start: int | None = None
    for i, ch in enumerate(s):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start is not None:
                return s[start : i + 1]
    return s


def _ensure_dict(obj: Any) -> dict[str, Any]:
    if isinstance(obj, dict):
        return obj
    raise TypeError(f"Expected dict, got {type(obj).__name__}")

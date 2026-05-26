"""MiMo API client — async, retry-aware, token-accounted.

The Xiaomi MiMo Open Platform exposes an OpenAI-compatible chat completions
endpoint. This client wraps it with:

- Async HTTP via httpx
- Automatic retries with exponential backoff on 429/5xx (tenacity)
- Per-call token accounting persisted into the orchestrator ledger
- Streaming support for long-chain reasoning traces
- Pluggable model selection (mimo-v2.5-thinking, mimo-v2.5-fast, mimo-v2.5-multimodal)

The endpoint base URL defaults to ``https://platform.xiaomimimo.com/v1`` but can
be overridden via the ``MIMO_API_BASE`` environment variable to support local
proxies, gateways, or staging deployments.
"""
from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

DEFAULT_BASE = "https://platform.xiaomimimo.com/v1"
DEFAULT_MODEL = "mimo-v2.5-thinking"


@dataclass
class TokenUsage:
    """Token accounting for a single MiMo call."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    reasoning_tokens: int = 0  # MiMo-specific: long-chain reasoning trace tokens

    def __add__(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            reasoning_tokens=self.reasoning_tokens + other.reasoning_tokens,
        )


@dataclass
class MiMoResponse:
    """A single completion response from MiMo."""

    content: str
    reasoning: str | None
    model: str
    usage: TokenUsage
    finish_reason: str
    raw: dict[str, Any] = field(default_factory=dict)


class MiMoClient:
    """Async client for the Xiaomi MiMo Open Platform chat-completions API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        default_model: str = DEFAULT_MODEL,
        timeout: float = 120.0,
        max_retries: int = 4,
    ) -> None:
        self.api_key = api_key or os.environ.get("MIMO_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "MIMO_API_KEY is not configured. Set the environment variable or pass api_key="
            )
        self.base_url = (base_url or os.environ.get("MIMO_API_BASE") or DEFAULT_BASE).rstrip("/")
        self.default_model = default_model
        self.timeout = timeout
        self.max_retries = max_retries
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> MiMoClient:
        self._client = httpx.AsyncClient(timeout=self.timeout)
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "MiMoSwarm/0.1 (+https://github.com/Amtyz21/mimoswarm)",
        }

    async def chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 4096,
        reasoning_effort: str = "medium",  # MiMo-specific: low / medium / high
    ) -> MiMoResponse:
        """Single non-streaming chat completion."""
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "reasoning_effort": reasoning_effort,
        }

        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=30),
            retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.TransportError)),
            reraise=True,
        ):
            with attempt:
                resp = await self.client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
                if resp.status_code in (429, 500, 502, 503, 504):
                    resp.raise_for_status()
                resp.raise_for_status()
                data = resp.json()
                return self._parse(data)
        raise RuntimeError("Retry loop exited without returning")

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float = 0.4,
        max_tokens: int = 4096,
        reasoning_effort: str = "medium",
    ) -> AsyncIterator[str]:
        """Stream a chat completion as text deltas (for live reasoning trace UI)."""
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "reasoning_effort": reasoning_effort,
            "stream": True,
        }
        async with self.client.stream(
            "POST",
            f"{self.base_url}/chat/completions",
            headers=self._headers(),
            json=payload,
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                payload_str = line.removeprefix("data: ").strip()
                if payload_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload_str)
                except json.JSONDecodeError:
                    continue
                delta = chunk.get("choices", [{}])[0].get("delta", {}).get("content")
                if delta:
                    yield delta

    @staticmethod
    def _parse(data: dict[str, Any]) -> MiMoResponse:
        choice = data["choices"][0]
        msg = choice["message"]
        usage = data.get("usage", {})
        return MiMoResponse(
            content=msg.get("content", ""),
            reasoning=msg.get("reasoning_content"),
            model=data.get("model", DEFAULT_MODEL),
            usage=TokenUsage(
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                reasoning_tokens=usage.get("reasoning_tokens", 0),
            ),
            finish_reason=choice.get("finish_reason", "stop"),
            raw=data,
        )


async def _selftest() -> None:
    """Quick smoke test if MIMO_API_KEY is set."""
    if not os.environ.get("MIMO_API_KEY"):
        print("MIMO_API_KEY not set; skipping live test.")
        return
    async with MiMoClient() as c:
        r = await c.chat(
            messages=[{"role": "user", "content": "Reply with just the word OK."}],
            max_tokens=8,
        )
        print(f"model={r.model} content={r.content!r} tokens={r.usage}")


if __name__ == "__main__":
    asyncio.run(_selftest())

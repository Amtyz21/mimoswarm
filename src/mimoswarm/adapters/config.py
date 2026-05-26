"""Render ready-to-paste config snippets for popular AI dev tools.

The MiMo Open Platform exposes an OpenAI-compatible chat-completions endpoint, which means
any tool that accepts a custom OpenAI base URL + API key can route to MiMo. This module
emits the canonical config shape for each supported tool.
"""
from __future__ import annotations

from textwrap import dedent

SUPPORTED = {"claude-code", "cursor", "hermes", "codex", "opencode"}


def render_adapter(target: str, api_key_var: str = "$MIMO_API_KEY") -> str:
    target = target.lower().strip()
    if target not in SUPPORTED:
        return (
            f"# Unknown target '{target}'. Supported: {', '.join(sorted(SUPPORTED))}\n"
        )

    if target == "claude-code":
        return dedent(f"""
            # ~/.config/claude-code/config.toml
            [model]
            provider = "openai"
            base_url = "https://platform.xiaomimimo.com/v1"
            api_key  = "{api_key_var}"
            name     = "mimo-v2.5-thinking"
            reasoning_effort = "high"
        """).strip() + "\n"

    if target == "cursor":
        return dedent(f"""
            # Cursor → Settings → Models → Add custom OpenAI-compatible model
            Base URL : https://platform.xiaomimimo.com/v1
            API Key  : {api_key_var}
            Model ID : mimo-v2.5-thinking

            # In .cursor/rules/mimo.md add a routing hint:
            ---
            description: route refactoring + reasoning tasks to MiMo
            globs: ["**/*.py", "**/*.ts", "**/*.tsx"]
            alwaysApply: false
            ---

            For long-chain refactoring tasks, prefer the `mimo-v2.5-thinking` model
            via the MiMoSwarm orchestrator: `mimoswarm run --goal "..." --repo .`
        """).strip() + "\n"

    if target == "hermes":
        return dedent(f"""
            # ~/.hermes/config.yaml
            custom_providers:
              - name: mimo
                base_url: https://platform.xiaomimimo.com/v1
                api_key: {api_key_var}
                api_mode: chat_completions
                models:
                  - id: mimo-v2.5-thinking
                  - id: mimo-v2.5-fast

            # ~/.hermes/auth.json should mirror the api_key above.
            # Then: hermes config set inference.active_model mimo:mimo-v2.5-thinking
        """).strip() + "\n"

    if target == "codex":
        return dedent(f"""
            # ~/.config/codex/config.toml
            [provider]
            name      = "mimo"
            base_url  = "https://platform.xiaomimimo.com/v1"
            api_key   = "{api_key_var}"
            type      = "openai"

            [model]
            name = "mimo-v2.5-thinking"
            reasoning_effort = "high"
        """).strip() + "\n"

    if target == "opencode":
        return dedent(f"""
            # ~/.config/opencode/config.json
            {{
              "providers": [
                {{
                  "name": "mimo",
                  "type": "openai-compatible",
                  "base_url": "https://platform.xiaomimimo.com/v1",
                  "api_key": "{api_key_var}",
                  "default_model": "mimo-v2.5-thinking"
                }}
              ]
            }}
        """).strip() + "\n"

    return ""  # unreachable

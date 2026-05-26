# MiMoSwarm

> **基于小米 MiMo V2.5 的多智能体代码重构编排器** —— 长链推理 Planner + 并行专业 Worker + Critic 验证回路。

[![CI](https://github.com/Amtyz21/mimoswarm/actions/workflows/ci.yml/badge.svg)](https://github.com/Amtyz21/mimoswarm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Powered by MiMo](https://img.shields.io/badge/powered%20by-Xiaomi%20MiMo%20V2.5-ff6b35.svg)](https://platform.xiaomimimo.com)

MiMoSwarm 把一个重构目标拆解到一组专业 agent 的小集群中：让单个长链推理的 Planner 保持
精简，由 SecurityAuditor / PerfOptimizer / RefactorImplementer / TestGenerator 在并行通道
内同时攻击长尾问题。Critic agent 给每个 Worker 输出打分（0-10）并要求修订，避免 Token
被低质量回答消耗。

本项目旨在用 **小米 MiMo 开放平台 (Xiaomi MiMo Open Platform)** 演示一个可生产环境部署
的多智能体编排范式：

- 🧠 **集中长链推理**：只有 Planner 用 `reasoning_effort=high`，节约整体 Token。
- ⚡ **并行 Worker**：四类专业 agent 用 `asyncio.Semaphore` 并发执行。
- 🛡 **Critic 验证回路**：模糊或证据不足的发现会被驳回并重写。
- 📊 **逐次 Token 账本**：每次 MiMo 调用以 JSONL 格式持久化，含推理 Token 拆分。
- 🔌 **开箱即用适配器配置**：一行命令把 MiMo 接入 Claude Code / Cursor / Hermes Agent /
  Codex / OpenCode。

---

## 适配 MiMo 开放平台

```bash
# 取得 API Key — https://platform.xiaomimimo.com
export MIMO_API_KEY="sk-..."

# 安装
pip install -e ".[dev]"

# 用 MiMoSwarm 跑一次重构会话
mimoswarm run \
  --goal "审计编排器是否存在竞态，并补齐重试覆盖率" \
  --repo . \
  --max-workers 4
```

每次运行都会生成一个完整的可审计目录：

```
runs/<run_id>/
├── plan.json              # Planner 输出（subtask DAG）
├── ledger.jsonl           # 每次 MiMo 调用的 Token 计费记录
├── ledger_summary.json    # 按 agent 聚合的合计
└── report.json            # 最终 RunReport（状态 / 发现 / Critic 评分）
```

> 完整英文文档与架构图见 [README.md](README.md)。

---

## 适配器一键生成

```bash
mimoswarm adapter-config claude-code   # ~/.config/claude-code/config.toml
mimoswarm adapter-config cursor        # Cursor 设置 + .cursor/rules/mimo.md
mimoswarm adapter-config hermes        # ~/.hermes/config.yaml custom_providers
mimoswarm adapter-config codex         # ~/.config/codex/config.toml
mimoswarm adapter-config opencode      # ~/.config/opencode/config.json
```

所有适配器统一使用 OpenAI 兼容协议端点：`https://platform.xiaomimimo.com/v1`。

---

## License

[MIT](LICENSE) © 2026 Amtyz21

# DESIGN — 系统架构与技术方案

> 状态：骨架（M0-7 由 Dev 补全；接口一律以锁定版本源码为准，禁止凭印象写）

## 1. 总体分层

```
τ²-bench Orchestrator（任务调度 + User Simulator + 官方 Evaluator）
        │  统一 Agent 接口
        ├── agents/baseline   → τ²-bench 原生 LLMAgent
        ├── agents/enhanced   → 原生 Agent + 算法增强（B）
        └── agents/dsh        → DSH Runtime 适配层（C/D）
                    │
                    ├── MCP Client ── Retail MCP Server ── Retail Tools / DB
                    ├── Context / Skills / Policy Guard
                    └── Trace 事件
```

## 2. 模块边界（待 M0 确认）

| 模块 | 职责 | 不负责 |
|---|---|---|
| Orchestrator | 用户交互、任务级调度、结束判定 | 不做客服轮次内的推理 |
| Agent Adapter | 把 Orchestrator 的轮次请求转成对应 Runtime 调用 | 不重复执行业务工具 |
| Retail MCP Server | 暴露零售业务工具，绑定当前任务的唯一 DB 状态 | 不做权限与政策判定 |
| Verifier | 结果/过程/质量三层独立评估 | 不改官方 Reward |

## 3. 关键约束

- 每个评测任务独立 Session 与业务数据库状态，禁止跨任务读写。
- 工具调用必须只执行一次：Orchestrator 与 DSH 不得重复执行同一业务工具。
- 过程轨迹必须完整记录（工具名、参数、回执、耗时），不能只留最终回复。

## 4. 待 M0 填充

- τ²-bench 版本与 CLI 真实参数
- 自定义 Agent 注册机制（`src/tau2/agent`）的确切接口
- DSH Python SDK 的会话/工具/hook 接口
- Trace schema 字段表

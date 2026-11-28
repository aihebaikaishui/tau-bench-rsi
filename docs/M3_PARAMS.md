# M3-0b 参数表与 frozen 字段清单

- 版本：v1.0（2026-11-28，PM 按 charter §3.1/§4.0 落盘；Dev/M3-1 实现若与表冲突，先改表再改代码）
- 状态：ACTIVE；来源 `docs/M3_CHARTER.md`（APPROVED）、B4 frozen、`docs/DESIGN.md` §9.1、PC-025
- 用途：G1 出报表、G3 签署、C0/C1 run 的 frozen 字段清单与写操作记录来源的唯一口径

## 1. 模型与推理参数（以 B4 frozen 为准，两 Runtime 逐项相同）

| 参数 | 上游/τ² 默认 | 本实验取值 | 备注 |
|---|---|---|---|
| 网关 | — | `http://127.0.0.1:8787`（us-west-2） | 付费 run 前先 401/200 探测 |
| agent model | — | `openai/global.moonshotai.kimi-k3` | B4 frozen 同 |
| agent reasoning effort | — | `none` | |
| agent max_tokens | — | `4096` | |
| user model | — | `anthropic/zai.glm-5` | |
| user max_tokens | — | `1024` | |
| judge model | — | `anthropic/zai.glm-5` | |
| judge max_tokens / effort | — | `1024` / `low` | 运行时覆盖（ADR-0008），patch 只留档 |
| pricing | — | `configs/pricing.yaml` 快照（版本 + sha 入 frozen） | K3 input $3/M、cache_read $0.30/M、output $15/M |

## 2. 评测与执行控制变量

| 参数 | 上游默认 | 本实验取值 |
|---|---|---|
| benchmark / task 集 | — | retail_50；Test50 与 B4 同集（task sha 入 frozen）；开发只用 Dev30+Reg16 |
| num_trials | 1 | `3`（C 组）；等价/parity/九维为 `1` |
| seed | — | `20261124` |
| max_steps | — | `200` |
| max_errors | 10 | **10（显式入 argv）** |
| workers | 1 | `--workers 0` |
| reward 口径 | — | 官方 reward + `nl_assertions`；Test 不做九维 |
| B4 参考 | — | 复用 `m2-4-b4`（Test）与 `m2-5-b4-rollout`（Dev trial0），不重跑；C 用相同 (task,trial) |
| judge 重试 | — | 同 B4 判据：重试率 **>5% 触发 `RETRY_RATE_EXCEEDED.txt` 并报 Chief**（B4 口径：1/16=6.25% 曾触发，Reviewer 复审后保留、不重跑；重试=非法 JSON 格式重试，只取最终成功调用，不换结论）；C 组照此执行，不另设阈值 |
| addendum 语义 | — | 与 M2 修复后一致（append-only 持久化、不回读，`47cbfcf`/`b444dc7`） |

## 3. C0 / C1 frozen 字段（除上表外，额外必记）

| 字段 | C0（M3-3 用） | C1（M3-5 正式 C 组用） |
|---|---|---|
| runtime | `dsh` | `dsh` |
| DSH 版本 + commit | 记 | 记 |
| MCP server | 版本 + config sha | 版本 + config sha |
| group | `C0` | `C1`（或正式组名） |
| enabled_modules / module_options / groups_sha256 | = B4 七模块、值同 B4 frozen | 同左，但实现为中性 core |
| 适配层 | τ² 侧模块最小适配（sha 记录） | 中性 core 版本 + 两侧适配 sha（`retail_lab.agents.core` + dsh adapter + tau2 adapter） |
| 核心边界 | — | `rg "from tau2\|import tau2" src/retail_lab/agents/core` = 0（验收证据） |
| 5 条等价任务 | trial0 的 task_id 列表 + 选择规则（§4.1）入 frozen，开跑前写死 | 复用同一 5 条做 parity |

## 4. 写操作记录来源（DB 三级判定的数据依据）

1. **一级（主）**：DSH trace 中写类工具调用（`*_refund`/`*_exchange` 等写类白名单，白名单随 frozen 记录）的**成功落库次数**。
2. **二级（交叉校验）**：τ² 侧 DB diff（终态 vs frozen 初始）。
3. **判定**：一级与二级不一致 → 视为判定失败，**停机并记录**，不静默；三级判定（全同通过 / 采样差异继续 / 停）按 charter §4.2。

## 5. 硬门与预算锚点（引用，不重复定义）

- M3-3 出数后：**实测 $/cell ≤$0.16 且 cache_read ≥60%** 才放行 C 组；不达标停并重报（charter §6 G2）。
- 预算：前置 $3 / C 组 $27 / 九维 $2 / 储备 $3，总 $35，分项不挪用（PC-025）。

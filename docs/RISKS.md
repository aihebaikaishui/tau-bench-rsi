# RISKS — 风险登记

| ID | 风险 | 可能性 | 影响 | 应对 | 负责人 | 状态 |
|---|---|---|---|---|---|---|
| R1 | τ²-bench 演进快，计划里的 CLI/参数与当前版本不一致 | 高 | 中 | M0-1 以锁定 commit 为准，实测输出入库，差异写 PLAN_CHANGES | Dev | OPEN |
| R2 | Retail 官方测试集不足 50 条或与计划假设不符 | 中 | 高 | M0-1 核实任务数；不足则调整划分并走 PLAN_CHANGES，不硬凑 | Evaluator | OPEN |
| R3 | DSH SDK 的多轮/工具/hook 能力与 Adapter 需求不匹配 | 中 | 高 | M0-2 最小 demo 先验证；缺口给降级方案（如桥接层） | Dev | OPEN |
| R4 | 成本失控：四组 × 50 任务 × ≥3 次，双模型调用 | 高 | 高 | 先 5 任务标定单任务成本 → 报预算 → 分批跑；goal 新盘 ≤$60：M1-6 smoke-a3 $0.0647 + smoke-a4 $0.0909326（a4 单笔 ≤$0.36、无重试；两单合计 $0.1556326）、M1-10 ≤$42、M1-8/9 合计 ≤$16；M1-8 九维首轮 29/46 失败 $1.5301、第二轮 39/46 $1.8854、补跑 7 条 $0.3299，旧九维 **$3.7454**；v2 `nine-dim-v2-20261126` **$1.5233252**、九维累计 **$5.2687**（超旧子项 $4.0，属批准重跑；v2 cap $2.4）；M1-9 $1.1102/cap $1.5；M1-8 total **$9.2150**（旧写 9.2187 系 rollout 按 3.95 取整后相加，弃用；=3.7454+1.5233252+3.9463094）、M1-8+M1-9 **$10.3252/≤$16**（旧写 10.3289 同为取整相加，弃用）；最终对账 known **$21.6363**（旧台账 $20.8704 + 补计 $0.7659），含 A-001 估 **$23.64–24.34 / $60**、余量 **$35.66–36.36**；$0.46 已含在 rollout 行，不得重复加；旧 46 条 superseded | Evaluator | MITIGATING（九维 $5.2687；v2 全 46 条 2048；旧 39/7 仅审计） |
| R5 | 过程指标与官方 Reward 口径冲突，结论失真 | 中 | 中 | 官方 Reward 主口径，过程指标只诊断；离线复算与在线一致（M1-3） | Evaluator | OPEN |
| R6 | 多 Bot 并发改同一文件、结论不一致 | 中 | 中 | 文件所有权表 + 单一负责人 + 每周对齐 | PM | OPEN |
| R7 | 模型/网络/密钥不可用（含 8787 网关凭据） | 中 | 高 | M1-3 历史 401 已解除；A1 路由已由 5 条 smoke 验证（5/5），K3 `none` 在 A1 下 `reasoning_tokens=0`；K3.1 全项未测；K3 价目/成本另见 R18 | Dev（M1-6）/ Evaluator（验证） | MITIGATING（2026-11-26 A1 smoke 5/5；K3.1 待全项） |
| R8 | 沙箱权限：项目目录不在会话可写区 | 高 | 低 | 项目 Bot 工作目录设为项目根，Chief 需要时走审批写文件 | Chief | MITIGATING |
| R9 | 单点瓶颈：Dev 独占 M0-1/2/3/4/7，其中 4 项在关键路径上，Dev 阻塞即 M0 停摆 | 中 | 高 | M0-2（DSH 调研）可后置或移交；M0-1 出结果后立即解除 M0-3/4 的锁依赖；PM 按依赖顺序派单，不把 5 项同时压给 Dev | PM | OPEN |
| R10 | 数据口径三套分母（114/74/40/50）混用：冒烟 5 条落在官方 test 内，50 与 40 不可比 | 高 | 高 | M0-6 先拍板唯一口径（Q4）；splits 附 sha256 与互斥校验；口径未定不接受任何 SR 数字 | Evaluator / PM | OPEN |
| R11 | 指标口径与官方实现不符（Retail 无 COMMUNICATE、DB 为乘积分量、pass^k 非自定义），实现出不存在的量 | 高 | 高 | M0-5a 先出官方字段 ← 分母 ← 是否 gate 的三列表，Dev 再实现；官方 Reward 零修改 | Evaluator / Dev | OPEN |
| R12 | 预算规模低估 3–5 倍（漏消融与 D 组迭代），且单轨迹含 agent+user+judge 三次计费；**已证实部分**：单任务实测 $0.0941 vs 计划估算 $0.0445 = **2.1×**（n=5，`experiments/m0-calib/`） | 高 | 高 | 报批单价改用实测 $0.0941×1.3（PC-004 草案）；三档规模表由 Evaluator 出；先批后跑；M1 已按 ≤$21 批准，四组全量仍未批 | PM / Evaluator | MITIGATING（2026-11-25 M1 预算已批；四组全量 $73.5 未启动/未批） |
| R13 | ~~AGENTS §7 承诺了 Holdout 集但无划分~~ **不成立**：holdout 18 已在 `data/splits/retail50/`（test 之外 64 条池中划出，manifest `frozen=true`） | — | — | 已核查：PM 复算 union=114、除 dev∩smoke=5 外两两不交 | PM | RESOLVED（2026-11-24） |
| R14 | ~~文档与制品 status 不一致~~ **已关闭**：manifest 为 FROZEN（retail50）/ BACKUP-ALTERNATIVE（official40），`docs/EXPERIMENTS.md` 划分节已在 `bc3134d` 改为 FROZEN 口径 | — | — | 无需再改 | Evaluator | RESOLVED（2026-11-24） |
| R15 | Tier② 缓存键粒度不足（只有 `task_id×trial×judge×prompt_sha256`，缺 `assertion_index` 与 `run_id`/`trace_sha256`）→ 一题多断言无法定位、跨 run 命中 → **假 0 差异**，M1-3 结论失真 | 中 | 高 | M1-3 验收写死缓存键组成（TASKS M1-3 ②）；M0-4 trace schema 必须记 `assertion_index` 与 `trace_sha256`；**M1-3 前必须修** | Dev（实现）/ Evaluator（验收） | OPEN（依据 `docs/REVIEW.md:336` MINOR 5） |
| R16 | `uv.lock` 的 registry 解析自 `mirrors.aliyun.com`（锁定时 pypi.org 不可达），源非上游官方索引 | 低 | 中 | 哈希与版本未变，不影响可复现；README 已写可用 `UV_DEFAULT_INDEX` 覆盖。若评审要求「从 pypi.org 重 lock」，需换网络环境重锁 | Dev | OPEN（待办、不阻塞） |

## R17 上游 task 46 金标算术错误影响评测公正性

- 发现：2026-11-24 M1-1 复核（`docs/REVIEW.md:1124`）；QA Q16。
- 影响：该题 reward=0 可能由金标错误而非 agent 能力造成；Test 50 中 task 46 在列，M1-2 全量 TSR 会被拉低约 1/50 量级。
- 缓解：不改金标/不改 reward/不剔分母（实验纪律）；M1-4 报告带敏感性说明；如发现更多同类，汇总报上游 issue。
- 状态：OPEN，owner Evaluator（M1-4 报告前）。

## R18 K3 价目缺失导致成本与预算失真

- 发现：2026-11-26 M1-6 A1 smoke；`configs/pricing.yaml` 的 `roles.agent.model` 仍为 `zai.glm-5`，`price_of()` 按角色取价、不校验实际模型，K3 token 被 GLM 单价代理计价。
- 影响：trace 记 $0.5323374 不是 K3 真实成本；K3 实际成本 `null`，预算合规为 `PENDING_RECONCILIATION`；M1-9/M1-10 不能用该数当单价。第二次 smoke 计价器 $0.3567、官方缓存价 $0.0827106，**高估 4.31×**，根因 `message_cost` 未计 cached input（input 106,926/cached 101,470）；`de8d4e0` 已修 cache read，`1b96d1e` 已补 cache_write 三段计价并通过 Reviewer `91f9ea8`，smoke-a3 已跑；但 K3 真实价目仍未补、`price_of()` 仍按角色取价，预算合规仍 `PENDING_RECONCILIATION`，故本项不关闭。
- 缓解：按 AWS Bedrock 官方 pricing 补 K3/K3.1 input/output/cache，升 pricing version；启动时对“角色映射模型≠实际模型”或“实际模型无价目”fail-closed；本次 smoke 不重跑、不改 frozen，已留 `experiments/m1-smoke-a1/prices_reconciliation.json`。
- 状态：OPEN，owner Dev（M1-6 实现）/ Evaluator（对账）；M1-9/M1-10 启动前必须关闭。

## R19 Anthropic 非流式响应头未进 trace

- 发现：2026-11-26 smoke-a3 时 user 4 条、judge 1 条 `gateway` 为 null；Reviewer `2f22afe` 定根因为 LiteLLM Anthropic 非流式分支未挂响应头。`4f4702f` 包 `AnthropicConfig.transform_response` 修复；smoke-a4 已达 agent 11/11、user 6/6、judge 1/1 有 wire 头。
- 影响：已闭环。`07562ef` 修完 3 个 code MINOR（uninstall 恢复、judge 真实 `AssistantMessage` 端到端、allowlist 合并，158 passed）；`9d95708` 的 2 个记录 MINOR 已修；Reviewer `af8d073` 终判 0/0/2 通过，M1-6 DONE。仅剩 2 个非阻塞 MINOR：路由文档 frozen commit 误写、header 小写建议。
- 缓解：Dev 顺手改 `docs/M1-6-OPENAI-ROUTE.md:85` 与 `_merge_gateway_headers` 小写建议；不影响 M1-6 验收，不重跑 smoke。
- 状态：CLOSED（M1-6 DONE；2 个非阻塞 follow-up），owner Dev/PM。

## R20 M2-3 标定失败：B4 死循环与缓存失效、分项超支

- 发现：2026-11-27 M2-3 `m2-3-calib`（Evaluator/Dev 复核，`ca58a74`/`5d9366d`）。
- 影响：B4 5/5 reward=0、DB 全初始 hash；agent 卡在 `_SELF_CHECK_MESSAGE` 固定句、无 tool call，确定性死循环；`system_messages[0]` 每轮被 addendum 改写，prefix cache 全失效（cached=0），单任务 $0.16–0.47，外推 600 条 $282 ≫ $58.4。分项 $1.544915 超 $1.5 共 $0.044915（储备可覆盖，不挪用其他分项）。
- 进展（2026-11-27）：self_check 覆写/限次、features 事件、addendum 持久化均已修并被探针验证——探针 #2 cached 4,228→14,194 逐轮增长、85.4%、$0.0782；calib2 5/5 reward=1.0、0 error/infra、总 $0.6118、mean $0.1224、max $0.1500、缓存 86.5–90.3%。
- 结论：功能与缓存缺陷关闭。剩余是价格问题而非 bug——600×mean $73.41（1.26×）/max $89.99（1.54×）超原 $58.4；用户 2026-11-27 选 A：M2-4 ≤$75、总盘 ≤$94、保留 50×3。
- 状态：CLOSED（2026-11-27，calib2 与用户选 A 后）；后续预算风险转 R21。

## R21 M2-4 成本外推高于原 cap，M2 总盘上调至 $100（后按 M2-5 例外口径 ≤$120）

- 发现：2026-11-27 M2-3 `m2-3-calib2`（`d2824d3`/`fb04e57`）：600×mean $73.41、600×max $89.99，原 M2-4 cap $58.4 不够。
- 影响：保留预注册 50×3 全设计则总盘需从 $80 提到约 $94；否则只能减 trial/任务数，破坏预注册配对。
- 缓解：用户 2026-11-27 二次选 A——**总盘 ≤$100、M2-4 ≤$81**（B1 $19.0957 + B2 $18.5366 已花，剩 $43.35 覆盖补格/B3/B4）；**B3/B4 单组 cap $20.5**；M2-5 实际 **$28.6028/$29.8**（例外 6）；M2-6 ≤$7.0、judge 探针 $1.4；总盘 **≤$120 例外口径**，分项不挪用。**当前实花 $115.2579，余额 $4.7421**（M2-6 LOO 实际 $6.667 ≤ $7.6）。
- 例外 1（2026-11-27 用户批）：B1 主跑 149/150 触顶，补 task112 三次 ≤$0.35，B1 封顶 **$18.97**（超 $0.37）；B2–B4 仍 $18.6，差 ≤3 格先停报、不自行补跑。
- 例外 2（2026-11-27 Chief 批）：精确补跑后 B1 实际 **$19.0957**（主跑越 ¥0.16 + 补充越 ¥0.129 = **$0.126**），接受、不追补。
- 例外 3（2026-11-27 Chief 批）：B2 149/150 停在 $18.4 cap，实花 **$18.5366**，超 **$0.1366**，接受、不追批；根因是按 B1 单价 $0.09212 定 cap，B2 实测 $0.12440（+35%），属预算结构问题。
- 例外 7（2026-11-28 Chief 批）：A 的 46 条按 `m2-nine-dim-v1/3072` 重判，实测 **$1.5465**（cap $2.3），超原批 $1.4 共 **$0.147**；M2-5 合计 **$28.6028/$29.8**，总盘仍 ≤$120。
- 例外 6（2026-11-28 Chief 批，用户同意）：M2-5 实测 rollout $21.57 + 九维 $5.49 ≈ $27.06，但原 cap $28.9 下九维跑满会超约 $0.8；M2-5 cap 提到 **$29.8**，九维仍 3072 跑满 184 条；A 的 46 条按 v1/3072 重判 **$1.4** 计入，累计约 $28.46。总盘仍 **≤$120** 例外。
- 例外 8（2026-11-28 Chief 批）：M2-6 拆模块 LOO 60 格（B4 去掉 dynamic_context / skills 各 30 格、Dev30×1 trial），按 $0.1274/格 估 **$7.6**，原上限 $7.0 不够；cap 提到 **$7.6**、60 格跑满、不按 $6.3 停，真跑不完标「未测」；总盘仍 **≤$120**，结果只作探索性、不写因果。
- 例外 5（2026-11-28 用户批，计划变更 PC-022）：M2-5 原协议要 B 组 Dev/Reg trace，但 M2-4 四组 trace 全是 Test50、Test 禁入九维，184 次跑不了；用户选**方案 2**——B1–B4 各补 46 条 Dev/Reg rollout + 184 次九维（A 复用 M1-8），M2-5 cap **$28.9**；总盘改记 **≤$120 例外口径**，报告单列、不混进原 $100。
- 例外 4（2026-11-27 Chief 批）：B2 补 task112 时发现 `run_trace.py:1685` 无 trial 偏移，补 trial2 必先跑 t0/t1（$0.24625+$0.31001），原批 $0.35 不可行；改批 **cap $1.0**、按 A 方案整任务三格重跑、三 trial 同源，主 run 的 t0/t1 **$0.5563 作废**（只计实花、不进 trace）。B3/B4 若再缺格，同构下限约 $0.9，**预批单任务补跑 ≤$1.0**、不再逐次询问。
- 状态：OPEN（监控），owner Chief（预算）/ PM（台账）；超限立即停。

## R22 B1 出现 judge 空断言（`judge_missing_assertion`）

- 发现：2026-11-27 B1 partial trace（59/150）：7 次 `judge_missing_assertion`，task 19/36/38/39/47/68（19 两次）。
- 根因（Dev/Evaluator/Reviewer 一致）：**不是 judge 丢断言**，是 B1 传了 `--max-errors 1`（上游默认 10、A-002 未传），普通工具报错即 `too_many_errors` 终止、judge 从未调用；`assertion_records` 把未评估误标成 judge 错误。
- 影响：旧 B1 partial 作废，产出为零，花费 $4.8178846（+aborted $0.0706325 = $4.8885171）计入 M2-4 返修成本；B1 未记合格。
- 缓解：整组重跑 150 条（`--max-errors 10` 显式入 argv、新 run_id/frozen、cap $13.7115、HEAD `54b6e48`）；B2–B4 同参。`run_trace.py` 未评估改记 `assertion_not_evaluated`（`54b6e48`，217 passed）；frozen 落 `run.max_errors`。
- 后续（Reviewer 复核 42，`067e4d6`，**不阻塞 B1 出数**）：`54b6e48` 的未评估判据取错字段——`run_trace.py:845` 用 `reward_info is None`，但线上 `too_many_errors` cell 的 `reward_info` 存在、只是 `nl_assertions=[]`，仍会误报 `judge_missing_assertion`。四组跑完再修：判据结合 `termination_reason`（非 agent_stop/user_stop 不产断言记录），并补「reward_info 存在 + too_many_errors」回归测试。
- 报告口径：judge 错误数按 `reward.evaluated`/`termination_reason` 统计，**不得按 `error.kind`**，否则重演把未评估读成 judge 故障。
- 状态：CLOSED（2026-11-27，B1 merged 150/150、0 infra 后关闭）；未评估分类 MAJOR（复核 42）挂 M2-7 MINOR，报告按 `reward.evaluated/termination_reason` 统计 judge 错误。

## R23 M3-3 task0 失控：DSH headless 单 cell 无 step 上限，成本失控（例外 9）

- 发现：2026-11-28 M3-3 C0 等价 task0（Evaluator `2199255`，事故报告 `experiments/m3-3/INCIDENT_task0_runaway.md`）。
- 根因：Dev `95fa8f9` 在 16 个工具的 inputSchema description 写「每次调用必须携带 _context」，K3 据此自行编造 `_context={"task_id":"retail-exchange-W2378156","trial":1}`，与 env 路由 `0:0` 冲突 → bridge 按设计拒绝 → 模型死循环重试；DSH headless 单次调用内 step 无上限，166 次 LLM 调用后 600s 超时被终止。**烧 $1.9812**（39,537 in / 23,183 out / 5,049,315 cache_read），0 次工具成功、0 DB 写入。
- 缓解：① Dev 修 description（改 optional + env 说明）、冲突拒绝文本带 env 实际 (task_id,trial) 可自纠、54-6 `env_context` dataclass 化；② Evaluator 驱动侧首轮指示「_context 路由由环境处理」，$0.005 验证通过；③ **进 C1/C 组前必须加驱动级硬闸**：单 cell LLM 调用数、墙钟、单格成本三上限，超限记 `infra_error` 停机（Evaluator 实现）。
- 预算处置（例外 9，2026-11-28 Chief 决定）：M3-3 从储备 $3 追加 **≤$1.5**，分项视为 **≤$3.5**；总盘不变 $35。M3-2 smoke **PASS $0.1200/$1.0**；M3-3 已花约 $2.00（含失控 $1.9812）；G2 合计约 $2.12。
- 状态：OPEN→已缓解：三重硬闸已实现（`0204b32`）且 C0 重跑/parity/C 组均 0 触闸；headless 无 step 上限的结构性风险仍在，靠闸门兜底，C 组大批量盯触闸日志。**例外 10（2026-11-28 Chief 决定）**：parity 实测 C1 $0.1836/cell（比 C0 $0.1287 高 42.6%，DSH 每轮注入完整 task 文本，结构性），150 格 ≈$27.5 擦 $27 线；M3-5 C 组 cap 从 $27 上调 **≤$30**（从储备 $3 划），M3 总盘仍 ≤$35、不新增预算；judge 探针已花 $0.2348（批 $1.4 内）。

## R24 M3-5 停批：bridge env 进程内缓存，跨 DSH 调用写状态丢失（21 格作废）

- 发现：2026-11-28 M3-5 C 组批跑 21 格后 Evaluator 零成本实证停批（`experiments/m3-5/VOID_NOTE.md`，作废清单归 Evaluator）。
- 根因：`src/retail_lab/mcp_bridge/server.py:206-210` 的 `self.envs[key]` 是**进程内缓存**；DSH headless 每次调用（每个 turn）新起 MCP bridge 子进程 → 跨 turn 所有写状态丢失，agent 每个新 turn 看到的是 fresh DB。
- 证据（零付费三步复现）：两个独立 bridge 进程对同一 (task,trial)，进程 A `modify` 成功后进程 B `get_order_details` 返回原始状态（item 未改、status "pending"）；同进程内状态保留。task36（session e48fa27a）turn9 modify 成功 → turn10 新进程见未改 → agent 重做 modify → 重放时第二次报 `Non-pending`（tools.py:527 严格 status!="pending"）→ reward=None；task42 同模式；task19 双前缀（DSH 客户端在 isError text 上再包一层 `Error: `，与 τ² 单前缀期望不等）同族。C0/parity 5 格未暴露：均为「单写后 user 即 stop」的简单任务。
- 影响：C 组已跑 21 格全部作废（agent 决策链基于每 turn 重置的失真 DB）；task 8/30 reward=0 是任务失败非 infra，清单保留但标注。**作废 $4.49**（21 格 + 22:0 首跑 + 47:0 中断 $4.2866 + ~$0.2 kill 损失）单列「M3-5 作废」，不占 C 组 $30，计入 M3 总账。
- 缓解：**方案 A（Chief 定）**——per-(task,trial) 状态落盘（`RETAIL_MCP_STATE_DIR`，默认 `experiments/m3-5/state/<run_id>/`）+ 启动回灌（状态文件存在则 set_state，sha 校验失败 fail-closed）+ 原子写盘（tmp+fsync+rename，记 state_sha256/state_seq）+ flock 串行化 + 新 (task,trial) 清状态；Dev 实现、Reviewer 复核；Evaluator 修好后先零成本跨进程连续性测试，再重跑 C0 5 条（≤$1.5），Chief 确认后才放 C 组 150。双前缀由 driver 记录归一化（strip 一层 DSH 前缀、保留 raw）。
- 预算处置（**例外 11，2026-11-28 用户批「A」**）：作废 $4.49 + C 组 ≈$28.4 + 九维 $2 按原 $35 超约 $5 → M3 总盘 **$35 上调 ≤$40**（新增约 $5）；C 组 150 格与九维全做，作废 $4.49 单列不占 C 组 $30。
- **例外 12（2026-11-29 用户批「A」）**：M3-5 结项实际 M3 累计 ≈$39.51/$40，余量 ~$0.49 不足以跑 C 组九维；C 组九维须在 Dev/Reg 46 条先跑 rollout（≈$8.9）+ judge（≈$1.3），合计 ≈$10 而非仅 judge 的 $1.24（口径纠正）→ M3 总盘 **≤$40 上调 ≤$50**，M3-6 cap **≤$10.2**。
- **例外 13（2026-11-29 Chief 批）**：M3-6 九维 judge 单列 cap 由 $1.5 提到 **$1.7**，但**总硬停仍 $10.2**，两者同绑生效、哪个先到就停。理由：九维 46 条实测约 $0.029/条，剩余 7 条 + task 27/84 各重试 1 次后 judge 预计 ≈$1.6，原 $1.5 会截断 2 条；不自行加预算，按分项外推报 Chief 裁定。
- 修复与门禁（2026-11-28）：方案 A 已交付（Dev `096ed29`，285 passed）并经 Reviewer 复核 63（`a38eae0`，0/0/3）放行；双前缀归一化口径认可（Evaluator `83a45a4`）；零成本连续性 gate_continuity 9/9。C0 门禁两批 5/5 通过（`experiments/m3-5/GATE_REPORT.md`，`f2dac47`）：第 1 批 2/5，task 2/3/4 会话首请求 **0 个 retail MCP 工具**（仅 23 个 DSH 原生），agent bash 兜底 → reward=0，属 **MCP attach 间歇失败**（根因=litellm 冷启动拉远端价格表 +10–12s 撞 DSH startupTimeoutMs=30000，超时静默降级）；修复 `f93b36b`（仅 driver 侧）：`LITELLM_LOCAL_MODEL_COST_MAP=True`（启动 ~2s，不影响自建 cost 台账）+ **逐格付费前 stdio preflight 断言 16 工具**（挂不上 abort 不烧钱）+ stderr 落盘；第 2 批补跑 3/3。门禁真实总 **$1.32648**（复核 64-1 修正：原 $1.6698 误把第 2 批 preload $0.3433 重复计入），第 1 批 3 败格 **$0.428694** 单列作废口径；门禁有效 **$0.897786**、$0.1796/格 → C 组 150 投影 $26.9；门禁 5 格不进 C 组 150。
- 状态：**CLOSED**（2026-11-28：修复+复核 63+门禁全过；C 组放行，逐格 preflight 兜底生效）。

## R25 单格 guard 语义从「停批」改为「记 0 继续」（M3-5 执行中）

- 变更（**Chief 裁定 2026-11-29**，M3-5 C 组批跑中途生效，runner `8199964`）：cost/calls/wall 三闸触发的 cell **就地记 0 分**（`reward=0.0`、`reward_basis=guard_interrupt_scored_zero`、`termination_reason=guard_llm_calls/cost/wall`、`guard_tripped=true`、note 记循环特征）并**继续批**；只有 attach 连续失败 2 次、judge error 仍停批。此前口径是任一触闸即停整批。
- 触发实例：42:0 K3 确定性死循环（turn 1 内同一组 7 调用重复 6 遍、零写零错误，41 调用 >40 上限，$0.4058）——模型行为故障非 infra，记 0 分不重跑、$0.4058 计 C 组 cap；30:0 为合法长任务触成本闸，$0.3667（run 153849Z）作废单列计总账不占 C cap，`VOID_SKIP` 撤除后按新闸（单格 $0.45，2026-11-29 用户裁定 A，gate-c0 仍 $0.35）补跑一次，再触闸记 0。
- **残余风险**：单格记 0 继续后，批内失控的兜底只剩**批硬停 $27.8**——单格死循环最多烧到单格 cost 闸（$0.45），但多格连续触闸会持续消耗 cap，需盯累计成本与触闸频次（M3-7 报告 guard_tripped 计数）。
- 报告要求：**M3-7 双口径**——主口径 150 格齐（guard 中断格按 0 计）+ 敏感性口径（剔除 guard 中断格的 TSR 与配对结果），两个都报、不许只报好看的。

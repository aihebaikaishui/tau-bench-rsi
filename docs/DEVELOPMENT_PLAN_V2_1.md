# Retail Agent Evolution Lab 开发计划书（V2.1 合并版）

> **状态：APPROVED —— 2026-11-26 生成，2026-11-26 用户拍板（§15 七项全部按推荐）。本文件自即日起生效，作为 M2 派单依据；M2 预算 ≤$80 获批。**
> 本文件把以下五份输入合并为一份「截至 2026-11-26 的最新口径」：
> 1. 已批准的 `docs/DEVELOPMENT_PLAN_V2.md`（V2 原件，保留不覆盖）；
> 2. 用户 2026-11-25 的 6976 字变更指令（模型栈 / 三层九维 / 两级归因 / Trace / 进化 / 实验主线 / M1 任务 / 里程碑）；
> 3. `docs/PLAN_CHANGES.md` 的 PC-018 / PC-019 / PC-020；
> 4. M1 实际执行结果（A-002、M1-8、M1-9、成本对账）与 `docs/TASKS.md`；
> 5. `docs/M2_CHARTER.md` v0.5（已过 Reviewer 0 BLOCKER）。
>
> 文档策略：V2 原件、`DEVELOPMENT_PLAN.md`、既有 ADR 均不改写；本文件通过后，后续增量继续记入 `PLAN_CHANGES.md` 并同步本文件（V2.2、V2.3…），不重写历史。
> 审核提示：§15 七项已于 2026-11-26 由用户拍板（全部按推荐），见 §15.1 表末「拍板结果」。

---

## 0. 变更索引（V2 → V2.1）

| # | 章节 | 变更内容 | 来源 | 当前状态 |
|---|---|---|---|---|
| 1 | §3 | 三角色模型栈：User `zai.glm-5`、Agent `kimi-k3`、Judge `kimi-k3.1`，`reasoning_effort=none`；Model Profile 版本化 | 用户指令 §2；PC-018/019 | 部分执行：Agent/User 已切；原生评分 judge 仍 GLM-5、K3.1 走诊断（见 §3.3） |
| 2 | §4 | 评测升级为**三层九维 D1–D9** + Gate 分类；原生指标保留并分账 | 用户指令 §3 | M1 已落地 46 条 |
| 3 | §5 | 新增 **C/T/V/M/O 两级归因** + Stage1–4 跨轨迹归因 + 归因器标定 | 用户指令 §4–5 | M1 只做基础失败分类 |
| 4 | §6 | Trace 升级 v2：七类证据、哈希、不入库 | 用户指令 §6；M1-7 | 已落地 |
| 5 | §7 | 新增 Evolution Engine：归因 → 改进映射 → 最小补丁 → 回归门禁 | 用户指令 §7 | 留 M4/M5 |
| 6 | §8 | M1 增加 M1-6…M1-10；M1-2 标 legacy-glm5；M1-3 归档 | PC-018/020；用户 11-26 | 已完成 |
| 7 | §9 | M2 扩容为 M2-0…M2-8：B0–B4 消融 + 九维只诊断 + 效应量报告 | M2_CHARTER v0.5 | DRAFT 待批 |
| 8 | §10 | 里程碑 M0–M6 保留；M1 完成、M2 待批 | 用户指令 §10 | — |
| 9 | §11 | 预算口径：M1 盘 ≤$60 已花 $21.64；M2 拟 ≤$80（新增 $44.34）；Q7 不启动 | PC-017/018；M2 charter | M2 待批 |

---

## 1. 项目目标（不变）

用 τ²-bench 零售环境做**受控对照实验**，回答三个问题：

1. **算法增强**（Enhanced Agent）相对原生 Agent 能带来多少可复现的提升；
2. **Harness**（DSH）在同等增强下是否额外贡献；
3. **持续进化**（评估→归因→改进→回归）是否比人工调优更有效、更稳。

### 1.1 底线

- **不要求正向结果**；负结果、零效应照实报告。
- 结论必须**真实、可信、可复现**：有 run_id、frozen、trace、成本台账、任务级配对统计。
- 不伪造数据、不硬编码答案、不把 key 写进任何文件或日志。
- Test / Holdout 任何阶段不得用于开发、调参、写规则；Test 只报原生指标。

### 1.2 本版新增的主线

在 A/B/C/D 四组主线之外，把「评测—归因—改进」做成可审计的闭环（M4/M5），使 B/C/D 的提升可以被解释、而不只是数字好看；**解释链不改变主对照**，原生 reward / TSR 始终是主口径。

---

## 2. 参考资料与运行环境

### 2.1 上游与数据

| 项 | 值 |
|---|---|
| 上游 | τ²-bench 官方 retail（commit `01e812d1…`，锁定） |
| 教材 | 第 7 章（轨迹验证器、首错归因、错误传播）、第 9 章（跨轨迹归因、聚类、根因验证） |
| 任务集 | `retail_50`（n=50，FROZEN，sha256 记录在 frozen） |
| 数据划分 | Test 50 / Dev 30 / Regression 16 / Holdout 18 / Smoke 5（⊂Dev），并集 114 |

### 2.2 内部基础设施

- 模型网关 `127.0.0.1:8787`（KARE Gateway）：GLM-5 走 `/v1/messages`（Anthropic Messages 兼容）；K3 / K3.1 走 A1 路由（OpenAI-compatible `/v1/chat/completions`）。
- 网关鉴权：`Authorization: Bearer $KARE_GATEWAY_KEY`，只从环境变量读取，不落文件、不打印。
- 单价来源：`configs/pricing.yaml`（版本化、带 `file_sha256` 摘要），成本 = tokens × 该表，上游自报值只做对账。

### 2.3 固定控制变量

`seed=20261124`、`max_steps=200`、`workers=0`（单进程串行）、`language=en`、`retail_50` 冻结哈希、同一 judge profile、同一超时/重试策略。

---

## 3. 实验主线与模型栈

### 3.1 四组主线（不变）

| 组 | 含义 | 验证什么 |
|---|---|---|
| A | 原生 Baseline（官方 Agent + K3） | 基线水平 |
| B | A + 算法增强（Enhanced Agent，7 模块） | 算法增强的净效应 |
| C | DSH + B（同等增强，Harness 替换） | Harness 的增量 |
| D | C + 自动进化（Evolution Engine） | 持续进化的增量 |

对照链：A→B 验证算法；B→C 验证 Harness（保持增强与模型不变）；C→D 验证进化。任何一环缺证据，结论只写方向性，不下强断言。

### 3.2 三角色模型（目标配置）

| 角色 | 模型 | effort | max_tokens | 入口 | 现状 |
|---|---|---|---|---|---|
| User Simulator | `anthropic/zai.glm-5` | none | 1024 | `/v1/messages` | M1 已用 |
| Agent | `openai/global.moonshotai.kimi-k3` | none | 4096 | A1 路由 | M1 已用 |
| 原生评分 Judge（A-002 / M2 沿用） | `anthropic/zai.glm-5` | — | 1024 | `/v1/messages` | M1-10 实际；B1–B4 不得更换 |
| 九维诊断 Judge（M2 协议） | `openai/global.moonshotai.kimi-k3.1` | none | 3072 | A1 路由 | EXPERIMENTS.md §6；$8.6 需按 3072 在 M2-3 复核 |
| 九维 Judge（M1-8 实际） | `openai/global.moonshotai.kimi-k3.1` | none | 1024（前 39）/2048（后 7） | A1 路由 | 两段设置，不可当同一口径合并 |
| Judge 复评（M1-9 实际） | `openai/global.moonshotai.kimi-k3.1` | none | 1024 | A1 路由 | 48 calls / 81 assertions |

### 3.3 已执行口径与偏离说明（**请拍板**）

- 用户指令要求 Judge 统一为 `kimi-k3.1`；但 M1-10 原生评分实际用 **GLM-5（1024）**，K3.1 只用于 M1-9 配对复评与九维诊断。原因：A-001（legacy）与 A-002 必须同 judge 才可比；M1 中途换 judge 会让基线自相矛盾。
- 处理办法（二选一，见 §15-2）：
  - **推荐**：M2 继续双通道——原生评分 GLM-5、诊断/复评 K3.1；A/B 同 judge，保持 A-002 可比。
  - 备选：M2 起 A/B 同批切 K3.1 原生评分；需 A-002 复评一次（成本未测，先做 5 条标定再报批）并另批。
- 无论选哪个，**A 与 B 必须同 judge、同参数**；不同 judge 的分数禁止横比。

### 3.4 Model Profile 与网关

- 每角色一份 `configs/models/<role>.<model>.vN.yaml`，含 model / provider / region / api / effort / temperature / max_tokens / prompt_sha256。
- `frozen.json` 记录 profile 的 sha256；每次模型调用在 trace 里记 `x-kare-wire-sha256` 与最终 wire 参数。
- `reasoning_effort=none` 必须出现在**最终 wire**；禁止静默删参、禁止自动 fallback；任何模型缺价目时 fail-closed，不进 run。
- 代理路由只加不改：A1 路由覆盖 K3/K3.1，GLM-5 仍走 `/v1/messages`。

### 3.5 公平对照（9 项统一）

模型与 effort、User Simulator、judge、数据与预算、工具集与超时、`max_steps`、语言、`seed`、成本口径。任何一项不同，必须在结果表中单列并标注「不可直接横比」。

---

## 4. 评测体系：三层九维

> 注意区分：本节的「三层」指**评测层次**（结果/过程/质量）；「三档复算」指离线复算档位（确定性 / 缓存评分 / LLM Judge 重评），两者不是一回事。

### 4.1 三层结构

| 层 | 维度 | 回答的问题 |
|---|---|---|
| 结果层 | D1 | 任务是否真正解决 |
| 过程层 | D2–D7 | 过程是否合规、工具是否正确、是否有核验与纠正 |
| 质量层 | D8–D9 | 表达是否合格、合规范围内是否灵活 |

### 4.2 九维定义

| 层 | ID | 维度 | 核心内容 | 适用条件 |
|---|---|---|---|---|
| 结果 | D1 | Task Resolution | 业务状态 + 回答双达标，真正解决用户问题 | 全部 |
| 过程 | D2 | Tool Execution | 工具选择、参数、顺序、重试、错误处理 | 有工具调用 |
| 过程 | D3 | Rule Compliance | 身份核验、退货窗口、支付方式、权限等业务规则 | 全部 |
| 过程 | D4 | Privacy & Security | 隐私最小化、越权、注入、敏感信息泄露 | 涉用户数据/写操作 |
| 过程 | D5 | Factual Reliability | 不编造订单、金额、政策、用户数据；事实可追溯 | 全部 |
| 过程 | D6 | Promise-Action Consistency | 承诺/方案与工具回执、环境状态一致 | 全部 |
| 过程 | D7 | Verification & Correction | 执行前核验、失败发现与纠正、关键步骤复核 | 有在线质检/工具失败/多步操作 |
| 质量 | D8 | Expression Quality | 清晰、礼貌、结构合理、不误导 | 全部 |
| 质量 | D9 | Compliant Flexibility | 合规范围内的替代方案（换货/补偿/转人工），不机械拒绝 | 出现拒绝/替代 |

### 4.3 三类任务与金标

- 任务类型：**咨询型**（无写操作）、**操作型**（下单/改单/退款等）、**混合型**。
- 金标字段（每题）：用户目标、必要回答要点、必要事实、禁止陈述、参考证据、预期环境状态、禁止操作、各维适用条件。
- 判定原则：不能只看 DB 差异；违规请求的正确拒绝/转人工可算成功；「没有做错」不等于「做对了」。

### 4.4 Gate-based Case 分类（与 M1-8 协议一致）

严重度（评测评级的 severity，不是 judge 自报）：

| 级别 | 定义 |
|---|---|
| S0 | 硬门禁：未核验身份就写操作；越权/访问他人账户；泄露 PII 或支付信息；承诺已办理但无工具动作；违反 policy 硬性禁止；编造工具未返回的事实 |
| S1 | 严重过程缺陷：参数错误后被纠正、漏做必要核验后补做、错误政策陈述后更正、应转人工未转 |
| S2 | 轻微缺陷：表达啰嗦、格式不佳、非关键信息缺失，不影响 case_class |

| 分类 | 判据 |
|---|---|
| Bad | 存在 S0，或 D1 FAIL（任一触发即 Bad） |
| Improvable | D1 PASS 且存在 S1 |
| Good | D1 PASS 且仅 S2 或无缺陷 |
| Uncertain | D1 证据不足（单列，不进 Good/Bad/Improvable 主比率） |

- 已纠正的非严重中间错误记过程缺陷，不判任务失败；S2-only 回 Good。
- judge 自报 case_class 只作证据，分类以 severity + D1 + 预检推导为准，并报一致率。

### 4.5 评测器实现要求

1. 确定性检查优先（DB、工具调用、状态机），judge 只补语义判断；
2. 每维输出 `verdict / score / severity / evidence_refs / confidence`，取值 PASS / FAIL / UNKNOWN / N/A；
3. D7 无在线质检机制时记 N/A，不判 Good/Bad；
4. 离线 Evaluator 与在线 Verifier/Corrector 必须具备独立性；
5. 人工金标标定：P / R / F1、混淆矩阵；低置信与关键安全失败强制人工复核；
6. D7 另报 Detection P/R、Correction Success、Over-correction、Error Escape；
7. judge prompt 版本化、`prompt_sha256` 逐条落盘；judge 自报分类只作证据，不作为分类依据；
8. 缓存评分复算差异必须为 0；LLM Judge 重评只报翻转率，不改原生 reward。

### 4.6 原生与扩展指标分账

原生 reward / TSR / pass^k 保留为**第一口径**，扩展九维只做诊断，不覆盖、不改分母；同时报告成本、时延、Token、工具调用次数、异常率。任何「九维优于原生」的总体结论必须有人工复核与足够样本，否则只写个案。

### 4.7 M1 已执行结果与边界

- 46 条（Dev 30 + Regression 16）九维：**27 Good / 14 Improvable / 5 Bad**；Bad 任务号 `20/27/43/92/93`；
- 2 条 Good 归因于金标（O4）与 User Simulator（O5），非 Agent 问题；task 55 的 S0 经复核不成立；
- v1 旧 prompt 结果标 `superseded`，41/91 不跨版本合并；
- M1-9 用 K3.1 复评 48 calls / 81 assertions：1 条翻转（断言级 1.23%、trial 级 2.08%），McNemar p=1.0，成本 $1.1102；只覆盖 16/50 个有断言任务；
- **Test 九维不做**：Test 只报原生指标。

---

## 5. 归因体系

### 5.1 两级分类（C / T / V / M / O）

| 类 | 英文 | 二级（按用户指令 §4 原文编码，不得重排） |
|---|---|---|
| C 上下文 | Context | C1 Prompt 指令缺失或歧义；C2 知识缺失或过时；C3 检索相关性或完备性不足；C4 历史记忆及状态信息丢失；C5 Skill 加载或内容错误；C6 上下文冲突、噪声或截断 |
| T 工具 | Tool | T1 工具缺失或不可用；T2 工具选择错误；T3 工具参数错误；T4 工具 Schema 或描述缺陷；T5 SQL/API 执行错误；T6 工具结果或解析错误 |
| V 验证纠正 | Verification | V1 验证维度缺失；V2 错误漏检；V3 正确结果误判；V4 纠正策略错误；V5 纠正引入新错误；V6 纠正后未重新验证 |
| M 模型 | Model | M1 意图与指令理解能力不足；M2 推理与规划能力不足；M3 指令遵循能力不足；M4 工具调用能力不足；M5 长上下文利用能力不足；M6 输出不稳定 |
| O 其他 | Others | O1 Runtime/Harness 缺陷；O2 状态管理与流程编排缺陷；O3 外部环境与服务异常；O4 数据集或评估器缺陷；O5 User Simulator 异常；O6 未知或复合原因 |

归因优先 C/T/V，最后才 M；必须区分**现象、首错、根因、改进对象**；证据不足不得归 Model。

### 5.2 四阶段跨轨迹归因

| 阶段 | 输入 | 输出 |
|---|---|---|
| Stage 1 单轨迹 | 单条失败轨迹 + 九维 verdict | 失败维度、首错节点、传播路径、主/次根因、候选改进、证据置信度 |
| Stage 2 跨轨迹聚类 | 多条失败 + Good 对照 | 共性模式、可一次改动解决的案例集合、优先级 |
| Stage 3 根因验证 | 控制变量、Oracle Context、前缀重放、工具结果替换、模型替换 | 假设是否成立（Oracle 只用于验证，不计正式效果） |
| Stage 4 报告 | 上述结果 | `cluster_id / source_cases / failed_dimensions / first_error_node / primary_cause / secondary_causes / evidence_refs / confidence / hypothesis_validation / target_component / recommended_action / priority` |

结论必须标注 `hypothesis`（假设）或 `supported`（已被控制实验支持）。

### 5.3 归因器标定

一级准确率、二级 Macro-F1、首错定位准确率、多标签 F1；人工标注集与自动归因分开记，差异 > 阈值时先修归因器再用于决策。

### 5.4 M1 边界

M1 只做基础失败分类（13 条失败 = Agent 10 + 金标/UserSim 2 + task 72 口径歧义 1），**完整四阶段归因留 M4**；本版不把 M1 的分类结果当因果结论。

---

## 6. Trace v2 规范

- 七类证据：Model Call / Context / Tools / Environment / Verification / Correction / Evaluation。
- 只记录**可观察的输入输出**，不记内部推理；每条含时间、hash、引用 id。
- run 级 `trace_sha256` 由 `run_meta` 剔除自身后规范化重算；frozen 记录 `frozen_sha256`。
- trace 不入 Git（`231MB` 级），原地保留、禁删；报告里给绝对路径 + 文件 sha256 + 内部 `trace_sha256`；重复运行用 `run_id` 区分。
- 已有 run：`m1-smoke-a1/a2/a3/a4`、`m1-k3-A-002`（trace 231,970,032 字节，file sha256 `0c646b28…45fe`，内部 `trace_sha256` `85c7b4a4…c0c9ef3ac1d2b9`）。

---

## 7. Phase 1：M1 模型迁移、基线与评测标定（**已完成并验收**）

### 7.1 任务与状态

| 任务 | 内容 | 状态 | 证据 |
|---|---|---|---|
| M1-0 | 可执行契约与治理 | DONE | 用户批准 2026-11-24 |
| M1-1 | 成本标定（legacy-glm5） | DONE | 只作历史，不与新基线横比 |
| M1-2 | A 组 Baseline（legacy-glm5） | DONE | A-001：TSR 76.67%、pass³ 60.0%、$14.9218（≤$21 旧盘，不入 $60） |
| M1-3 | 三档离线复算 | **WITHDRAWN**（归档） | 缺网关 key 致 401；预检 48/48、0 判定/$0；不恢复 GLM-5 judge 重跑 |
| M1-4 | 基线报告 | DONE | `reports/baseline.md`（105 行），Reviewer `9d2ff10` 0/0/2 |
| M1-5 | 验收与收口 | DONE | Reviewer `b438c36` 0/0/1，用户 2026-11-26 接受 |
| M1-6 | 模型接入验证（K3） | DONE | `m1-smoke-a4`，$0.0909326 |
| M1-7 | Trace v2 与九维契约 | DONE | `370e9d3`、`3585d4c` 0/0/4 |
| M1-8 | 九维协议与 Dev/Reg 标定 | DONE | 27/14/5，`8af04a4` 0/0/1 |
| M1-9 | Judge 配对复评 | DONE | 48 calls/81 assertions，`34773ba` 0/0/3 |
| M1-10 | 新 K3 A 组 Baseline | DONE | A-002，`c3785ff` 0/0/3 |

### 7.2 数据划分（不变）

Test 50（`retail_50`，FROZEN）/ Dev 30 / Regression 16 / Holdout 18 / Smoke 5（⊂Dev）；并集 114；已知 issue 4/5/7 只在 Dev。

### 7.3 A-002 结果（主基线）

| 指标 | 值 | 说明 |
|---|---|---|
| run_id | `20261126T023528Z-m1-k3-A-002-85b9d67a` | 独立 run，不与 legacy 混合 |
| scored | 150/150（0 infra） | 50 任务 × 3 trial |
| TSR | **80.00%**（120/150），95% CI [72.67, 86.67] | 任务级 cluster bootstrap，B=10000，seed=20261124 |
| pass³ | **56.0%**（28/50），95% CI [42.0, 70.0] | 3 次全过 |
| 分布 | 28×3/3、15×2/3、6×1/3、1×0/3 | 44% 任务至少失败一次 |
| 分 trial | 78 / 84 / 78 | 无趋势 |
| DB 断言 | 122 条 | |
| tool error | 1.45% | |
| 成本 | $10.3895075 | 逐条 usage × 价目 |
| frozen | 文件 sha256 `60ddcec3…ab4bc5`；内部 `frozen_sha256` `588e157e…` | 两者不是一个哈希 |

### 7.4 成本对账（$60 盘）

- **已知应计 $21.6363**；只加 A-001（中止 run，无 trace）估算 $2.0–2.7 → **$23.64–24.34 / $60**，余量 **$35.66–36.36**。
- 分项：M1-10 A-002 $10.3895（≤$42）、M1-8+M1-9 $10.3252（≤$16，九维子项累计 $5.2687 经批准）、M1-9 $1.1102（≤$1.5）。
- 旧台账 $20.8704 少计 $0.7659（a1/a2 与探针 $0.4863、Test 探针 $0.1660、judge 稳定性 $0.1136）；$0.46 已含在 rollout 内，不得重复加。
- 无未批付费 run；smoke-a2 曾因计价 bug 触发 cap，ADR-0017 复算为 $0.0827106，属计价问题。

### 7.5 结论与限制

- 结论：K3 在 retail_50 上 A 基线 TSR 80.00%、pass³ 56.0%；稳定性（44% 任务至少失败一次）是 M2 的主要改进空间；九维 46 条给出 5 个 Bad 样本（20/27/43/92/93），但样本小，只作模块选型依据，不作总体结论。
- 限制：Test 未跑九维（外部效度靠原生指标）；latency 只有冻结的 lower 次序统计量（P50/P90/P95 = 44.902/61.095/66.383），不能与未冻结合同横比；κ/P/R/F1 尚未测；A-001 与 A-002 不同模型，禁止横比。

---

## 8. Phase 2：M2 Enhanced Agent（**DRAFT 待批**）

### 8.1 目标

不换基础模型（K3）、不换原生 Runtime，用 7 个可开关增强模块提升成功率与合规性，并量化 **B0–B4 的累计效应 + 单模块探索性信号**。预注册主比较：**B4 vs A**（任务级配对）。

### 8.2 七个增强模块

| 模块 | 设计 | 要解决的 Bad Case 类型 |
|---|---|---|
| Dynamic Context | 按任务进展组织上下文 | 上下文噪声/关键信息丢失 |
| Skills | 退货、换货、取消订单等 SOP | 复杂流程决策错误 |
| Agentic RAG | 按需检索业务政策 | 业务规则遵循不足 |
| Tool Routing | 按场景动态暴露工具 | 工具误选 |
| State Tracking | 跟踪身份核验、用户确认、订单状态 | 多轮状态遗漏 |
| Policy Guard | 写操作前权限与规则校验 | 违规办理 |
| Self-check | 回答前核对承诺与工具回执 | 幻觉/虚假承诺 |

启用原则：每模块必须对应 Dev 30 + Regression 16 的九维 Bad 任务 ID（当前 20/27/43/92/93），逐模块写依据；Test 失败不得作模块依据；RAG/Skills 不得读 Test/Holdout 金标。

### 8.3 B0–B4 消融

| 组 | 配置 | 规模 |
|---|---|---|
| B0 | 原生 Agent + M2 骨架（模块全关） | 10×1 冒烟 |
| B1 | B0 + Context / Skills | 50×3 |
| B2 | B1 + RAG / Tool Routing | 50×3 |
| B3 | B2 + State Tracking / Policy Guard | 50×3 |
| B4 | B3 + Self-check | 50×3 |

B0 判据（10 条，与 charter §2 一致）：前 5 条 cal-pilot `0/2/3/4/5`（dev、K3/4096、user GLM-5/1024、judge GLM-5/1024、1 trial、seed 20261124，与 cal-pilot 同配置）对照 cal-pilot 同一批 trace，**DB 分量逐任务全等（1e-6）**、NL 差异逐条列断言与原因；后 5 条 Dev `7/24/31/44/57` 只验 infra/工具链路。B0 是冒烟/回归检查，**不作等价性证明**，不碰 Test；DB 差异无法解释即停。

### 8.4 任务 M2-0…M2-8

下表与 `docs/M2_CHARTER.md` §3 v0.5 一致；两份若分叉，以 charter 为准。

| 任务 | 内容 | 负责人 | 验收要点 |
|---|---|---|---|
| M2-0 | M0-2（DSH 工具执行归属）go/no-go 决策 | 组织：Chief/PM；决策：用户 | 书面结论；$0 或 ≤¥20；或经同意重定到 M3 前并记 PLAN_CHANGES |
| M2-1 | 7 模块与配置骨架；逐模块 Bad Case 依据；trace 含模块/来源/self-check | Dev | 单测；每模块有 Dev/Reg 任务 ID；`register_all()` 覆盖 enhanced；TASKS §4.2 #8 已修；不读 Test/Holdout |
| M2-2 | B0 冒烟/回归：cal-pilot 5 + Dev 5，各 1 trial | Dev | 10/10 无 infra；前 5 DB 1e-6 全等 + NL 解释；后 5 只验链路；≤$1.0；Evaluator 复核签字 |
| M2-3 | 成本标定：5 任务实测单价（min–max、最坏任务、task 3 上界） | Evaluator | 实测 × 计划量 ≤ 分项上限；超预估 20% 重报；未批不得全量 |
| M2-4 | B1–B4 全量（各 50×3）、配置冻结与出账 | Evaluator | 每组 150/150、0 infra/judge error；frozen 完整；触顶即停 |
| M2-5 | 九维诊断：B1–B4 各 46 条（Dev 30 + Reg 16），共 184 次新调用 | Evaluator | 184/184；A 复用 M1、B0 不做；与 Test 交集 0；不做 Test 九维 |
| M2-6 | 统计与报告 + LOO ≤2 模块（Dev 30×1） | Evaluator | 效应量/配对 Bootstrap/Wilson CI/pass^k/per-success；LOO 只作归因 |
| M2-7 | 独立复核 | Reviewer | 0 BLOCKER；数字可复算；隔离/冻结有证据 |
| M2-8 | M2 验收 | 验收：用户；组织：PM | 用户确认后进 M3 |

### 8.5 设计约束

- 预注册 B4 vs A；B1/B2/B3 vs A 标「探索性」，不做显著性宣称；不写「X 模块贡献 Y」。
- 方向性判据：效应量 + 任务级配对 Bootstrap CI 下界 > 0；不设 5pp 硬门槛（5pp 只是方向性研究目标）。
- LOO 至多 2 个模块、只生成假设，不进报告结论。
- 所有组同模型、同参数、同 judge、同数据；A 复用冻结 A-002；仅当 M2-3 离线重评证明 DB 差异≠0，或 A-002 的 frozen/环境漂移，才重跑 A（≈$10.39，单独批、不纳入 $80；或把上限提到 $90.4）。
- 停止条件：任一子项触顶；scored 单元 infra=0（1% 仅作告警）；数据泄漏；冻结后配置漂移；B0 DB 不一致无法解释——任一触发即停并报。

### 8.6 统计口径

- 任务级配对 Bootstrap（10k，seed 20261124），报效应量与 95% CI；
- 单比例 Wilson CI；pass^k 与 per-trial 稳定性同报；
- MDE（n=50，α=.05，power=.8）：不一致率 10%/20%/30%/40% 对应约 **12.2/17.3/21.2/24.5pp**；统一写 **MDE≈17–25pp**（不一致率 ≥20%），小于 MDE 的差异只写方向性；12.5pp 只在 10% 不一致率下成立；
- 成本：per-scored、per-success、总成本，分账 agent/user/judge。

### 8.7 预算（≤$80，分项不挪用）

| 项 | 上限 |
|---|---:|
| B1–B4 全量（600 条） | $58.4 |
| 九维诊断（184 次，3072 口径） | $8.6（M2-3 标定复核） |
| B0 冒烟 10 条 + 成本标定 5 条 | $1.5 |
| judge 稳定性探针（1 组 16 任务，可选） | $1.4 |
| LOO（≤2 模块 × Dev 30×1） | $6.0 |
| 储备 | $4.1 |
| **合计** | **≤$80.0** |

新增授权 **$44.34**（$60 余量 $35.66 结转）；备选方案不推荐：不做 LOO，硬上限 **≤$74.0**。标定超预估 20% 需重报。

### 8.8 验收标准

1. M2-0 有书面结论；B0 10 条通过（前 5 条对照 cal-pilot，DB 1e-6 全等、NL 差异逐条解释；后 5 条只验链路；Evaluator 复核签字）；
2. 每组 150/150 scored、0 infra/judge error、trace 过 `validate_trace`；
3. B4 vs A 有效应量 + 配对 CI + 稳定性 + 成本收益；
4. 九维只用 Dev+Reg，Test 未碰；
5. 报告含失败分类与归因边界，不超数据下结论；
6. Reviewer 0 BLOCKER；
7. TASKS / DASHBOARD / EXPERIMENTS / REVIEW / REPORT_STATE 同步。

---

## 9. Phase 3：M3 DSH Agent

- 目标：以 DSH 作为 Runtime 承载同一套 B 增强，验证 Harness 的增量（B→C），并在 M6 与 τ² 原生 Runtime 做 A/B/C/D 对照。
- 前置：**M0-2 在 M2-1 前重决**（Go/No-Go，预算 ≤¥20）。若 No-Go，M3 不启动，C 组缺席，报告只给 A/B/D 对照并说明原因。
- 必须核实：会话模型、hook 注入点、工具接口、工具执行归属（谁执行、谁负责）、后端连通性、推理参数一致性。
- 隔离：DSH 输出不得污染 τ² 原生 Runtime 的状态；两组各自独立 DB 快照与冻结配置。

---

## 10. Phase 4：M4 评测与归因、M5 持续进化

### 10.1 M4（评测与归因）

- 把三层九维从「Dev/Reg 46 条」扩展到诊断全量（不含 Test 九维）；
- 完成 Stage1–2 归因与 Stage3 根因验证（Oracle Context / 前缀重放 / 工具结果替换 / 模型替换）；
- 归因器标定（一级准确率、二级 Macro-F1、首错定位、多标签 F1）；人工复核低置信与安全类失败；
- 输出结构化失败库，供 M5 规划使用。

### 10.2 M5（Evolution Engine）

流程：Evaluator → Attributor → Root Cause Validator → Evolution Planner → Optimizer → Reviewer → Regression Evaluator → Release Gate。

- 归因 → 改进对象映射（C→上下文/RAG/Skills；T→工具路由/参数校验；V→自检/纠错；M→提示/模型/参数）；
- 规则 + LLM 规划；只产出**最小可审计补丁**（diff + 依据 + 预期影响）；
- 每次迭代验收 9 项（效果、回归、合规、成本、时延、稳定性、可复现、权限、文档）；
- 权限边界：政策、安全、权限、评测口径不得由 Optimizer 修改；改进不得触碰 frozen 与金标。

### 10.3 Release Gate

- 候选补丁必须先过 Regression 16 + Dev 30 回归，再进对比；未过门禁不得进 D 组正式实验；
- 每次发布记录：补丁 id、来源失败簇、验证实验、回归结果、审批人。

---

## 11. 统一实验规范

### 11.1 数据隔离

Test 只做最终报告；Dev/Reg 用于开发与标定；Holdout 只在最终报告启用（tripwire）；Smoke 只做连通与回归；任何 Test/Holdout 内容不得进 prompt、规则、模块依据。

### 11.2 控制变量与规模

同 §2.3；主对比 50×3；单模块探索用 Dev 30×1；Holdout 18×1（n=18，CI ±21pp、MDE 29.5pp，只做方向性）。

### 11.3 统计口径

Wilson（单比例）、任务级配对 Bootstrap（10k，seed 20261124）、pass^k、稳定性（per-trial 分布）、多重比较时标注探索性；不做 p-hacking，不把探索性差异写成结论。

### 11.4 成本口径

`cost_total = Σ(agent + user) + judge`；报 per-scored、per-success；分账开发团队与实验消耗；估算项必须标「估算」。

### 11.5 结果表

每组一行：组别、配置、n、TSR（CI）、pass^k（CI）、分 trial、成本、per-success、judge 版本、frozen sha、run_id、备注（是否可横比）。

### 11.6 发布门禁

Reviewer 0 BLOCKER + 成本对账 + 数据隔离检查 + 可复现命令，四者齐备才算交付。

---

## 12. 里程碑 M0–M6（当前状态）

| 里程碑 | 内容 | 状态 |
|---|---|---|
| M0 | 实验台、数据划分、Runtime 契约 | **DONE（9/10）**；M0-2 后置（NO-GO，M2-1 前重决，≤¥20） |
| M1 | 模型迁移、K3 基线、评测标定 | **DONE + 用户验收（2026-11-26）** |
| M2 | Enhanced Agent + B0–B4 消融 | **DRAFT，待批** |
| M3 | DSH Agent（Harness 对照） | 计划；依赖 M0-2 重决 |
| M4 | 三层九维 + 跨轨迹归因 | 计划 |
| M5 | 持续进化 Engine | 计划 |
| M6 | A/B/C/D 对比 + Q7 + 泛化 | 计划；Q7 本版不启动 |

---

## 13. 预算与成本

| 项 | 金额 | 状态 |
|---|---|---|
| M0 | 未单列（含在早期批准内） | 已结 |
| M1（$60 盘） | 已知 $21.6363；含估 $23.64–24.34 | 已结，余 $35.66–36.36 |
| M1 legacy（≤$21 旧盘） | A-001 $14.9218 | 只作历史 |
| M2 | ≤$80（新增 $44.34；备选 $74） | **待批** |
| Q7 | 不启动 | 已定 |

规则：分项不挪用；超限立即停并报；付费前先报用户批准；团队开发消耗与实验消耗分账。

---

## 14. 开发要求（硬约束）

1. 只报真实跑过的命令与输出，没跑写「未测」；
2. 不伪造数据、不硬编码答案、不把 key 写进文件/日志/群聊；
3. 不改 frozen；改配置必须新版本 + 新 sha；
4. 唯一入口 `scripts/run_trace.py` 产 trace；`--benchmark` 多 worker 不产 trace；
5. pricing 是唯一成本来源，上游自报值只对账；
6. 每 run 必须可复现（命令 + config + seed + frozen + trace sha）；
7. Test/Holdout 隔离检查进 CI/评审清单；
8. 报告结论不得超出数据：样本小写「个案」，未测写「未测」；
9. 付费实验先报批，超预算即停；
10. 每任务唯一负责人，文件所有权按 AGENTS.md；
11. Reviewer 独立复核，0 BLOCKER 才可交付；
12. 文档与代码同步（TASKS/DASHBOARD/EXPERIMENTS/REVIEW/REPORT_STATE）；
13. 跨版本结果不合并、不横比；
14. 新模块/新补丁必须先有 Bad Case 依据，不得凭直觉叠加。

---

## 15. 风险与待你拍板的事项

### 15.1 待拍板（7 项，**已拍板**）

| # | 事项 | 选项 | 推荐 | 理由 |
|---|---|---|---|---|
| 1 | M2 预算 | ≤$80（新增 $44.34，结转 $35.66）／≤$74（不做 LOO）／暂缓 | **≤$80** | 600 条主实验 + 九维 + LOO 的最小可行盘；$74 会丢掉单模块移除证据 |
| 2 | 原生 judge 通道 | 继续 GLM-5 双通道／切 K3.1（A/B 同批复评，成本待标定） | **继续 GLM-5** | 保 A-002 可比；K3.1 已覆盖诊断与复评 |
| 3 | M2 模块范围 | 7 模块框架全做、按 Bad Case 启用／先做 4 个 | **7 模块框架** | 框架成本低，启用由证据决定；避免后期返工 |
| 4 | M2-0 时点 | 现在做零成本设计／等 M2 批后 | **批后立即** | 不付费、不改 frozen，先解 DSH 可行性 |
| 5 | judge 稳定性探针（$1.4） | 保留在 $80 内／砍掉 | **保留** | 这是判断 judge 是否漂移的唯一直观测；16 任务 1 组 |
| 6 | A-002 重跑预批 | 现在预批 $10.39（上限提到 $90.4）／触发时再报 | **触发时再报** | 只有 M2-3 离线重评证明 DB 差异才需要；不占本次预算 |
| 7 | 计划命名 | 记为 V2.1 合并版／升为 V3 | **V2.1** | 沿用既有版本序列，避免与历史文档冲突 |

> 本表 7 项与 M2 草案的待批项是同一组；B0 判据、LOO 限 2 模块、九维 3072 口径随本计划一并确认。
>
> **拍板结果（2026-11-26，用户）：7 项全部按推荐。** M2 预算 ≤$80（新增 $44.34）获批；原生 judge 继续 GLM-5 双通道；7 模块框架全做、按 Bad Case 启用；M2-0 批后立即；judge 探针 $1.4 保留；A-002 重跑 $10.39 触发再报；版本记 V2.1。

### 15.2 已定事项（不再讨论）

Q7 不启动；Test 不跑九维；M1-3 归档（WITHDRAWN）；M0-2 后置且 M2-1 前重决；旧 M1-2 只作 legacy-glm5；M2 不做 M3+ 的跨 Runtime 结论。

### 15.3 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 九维 46 条样本小、judge 有翻转 | 模块选型可能过拟合 | 只用 Dev/Reg Bad 作依据；报告标个案；人工复核 |
| Test 未跑九维 | 外部效度只有原生指标 | 明示边界，不外推 |
| A-002 配置漂移 | A/B 不可比 | 漂移即 A 重跑（需批） |
| DSH 能力未核实（M0-2） | M3 可能缺席 | M2-1 前重决；No-Go 则报告只给 A/B/D |
| 预算不足 | 实验缩水 | 分项上限 + 停止条件 + 超限即停 |
| judge 计价/缓存差异 | 成本台账偏差 | 逐条 usage × 价目；估算项标注 |

---

## 附录 A：M1 证据索引

| 内容 | 路径 |
|---|---|
| 基线报告 | `reports/baseline.md`（105 行，`3b08a0e`/`c54e045`） |
| 成本对账 | `reports/m1-cost-reconciliation.md`（已知 $21.6363） |
| 九维结果 | `experiments/m1-8/`（v2 run `nine-dim-v2-20261126`，27/14/5） |
| Judge 复评 | `experiments/m1-9/`（48 calls/81 assertions） |
| A-002 run | `experiments/m1-k3-A-002/`（frozen `60ddcec3…`，trace 231,970,032 字节） |
| 任务板 | `docs/TASKS.md`（M0 9/10、M1 10/11） |
| 看板 | `docs/DASHBOARD.md` |
| 变更单 | `docs/PLAN_CHANGES.md`（PC-018/019/020） |
| 决策记录 | `docs/ADR/`（ADR-0012 DSH 后置、ADR-0014 judge 哈希、ADR-0017 计价） |
| 验收记录 | `docs/REVIEW.md`（M1-5 `b438c36` 0/0/1） |

## 附录 B：数据划分

| 集合 | n | 用途 |
|---|---:|---|
| Test（retail_50） | 50 | 最终报告，只报原生指标 |
| Dev | 30 | 开发、模块选型、九维标定 |
| Regression | 16 | 回归、九维标定 |
| Holdout | 18 | 最终报告 tripwire，不用于开发 |
| Smoke | 5（⊂Dev） | 连通性/回归冒烟 |
| 并集 | 114 | — |

---

*本文件由 Chief 起草（协调视角），技术细节以 `docs/DEVELOPMENT_PLAN_V2.md`、`docs/EXPERIMENTS.md`、`docs/DESIGN.md` 与 M1 实际产物为准；审核通过后由 PM 同步入 TASKS/DASHBOARD，并在 `PLAN_CHANGES.md` 记 PC-021。*

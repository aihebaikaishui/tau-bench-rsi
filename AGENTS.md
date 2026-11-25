# AGENTS.md — 协作规范（所有 Bot 必读）

## 1. 项目是什么

Retail Agent Evolution Lab：以 τ²-bench Retail 为统一实验环境，构建电商售后客服 Agent，跑 A（原生 Baseline）/ B（Enhanced）/ C（DSH）/ D（自进化）四组渐进实验，验证算法设计、Harness 与持续进化各自的价值。

权威计划：`docs/DEVELOPMENT_PLAN.md`（用户批准版，不得擅自改动）。当前只做 M0–M1，用户确认后才进入 M2。

## 2. 事实来源

Git 仓库里的文档是唯一共享事实来源；Bot 的私有记忆不能作为项目记录。任何结论都要落到 `docs/` 下对应文件，注明日期、命令与关键输出。用户提出的问题记 `docs/QA.md`，技术决策记 `docs/DECISIONS.md`。

## 3. 角色与文件所有权（一个文件只有一个主笔）

| 角色 | 负责文件 |
|---|---|
| Chief | `README.md`、`AGENTS.md`、`docs/REPORT_STATE.json`、阶段汇总与启动报告（README「运行方式」节可委托 Dev 维护） |
| PM | `docs/DASHBOARD.md`、`docs/TASKS.md`、`docs/PROGRESS.md`、`docs/PLAN_CHANGES.md`、`docs/QA.md`、`docs/LEARNING_NOTES.md`、`docs/RISKS.md` |
| Dev | `src/**`、`tests/**`、`configs/**`、`docs/DESIGN.md`、`docs/DECISIONS.md` |
| Reviewer | `docs/REVIEW.md`（只写审核结论，不改业务代码） |
| Evaluator | `docs/EXPERIMENTS.md`、`data/splits/**`、`experiments/**`、`reports/**` |

非 Owner 对该文件只读；需要修改时向 Owner 提请求，不直接覆盖。

## 4. 任务流转

`TODO → DESIGN → DEVELOPING → REVIEW → EVALUATION → ACCEPTANCE → DONE`

- 每个任务只有一个负责人，状态与验收标准写在 `docs/TASKS.md`。
- 审核不通过退回 DEVELOPING；实验不通过退回 DESIGN。
- 里程碑完成需用户确认后才能进入下一阶段。

## 5. 汇报纪律

- 只报真实跑过的命令与输出（贴关键输出或文件路径），没跑的写「未测」。
- 数字必须带样本量 n、口径、计算方式（例如百分位用线性插值）。
- 失败、异常、不确定如实写，不美化。

## 6. Git 规矩

- `main` 只接受 Chief / PM 合并；开发在 `feat/<task-id>` 分支或独立 worktree。
- 提交信息：`<type>(<task-id>): <说明>`，例如 `feat(M0-4): trace schema`；一个里程碑一次提交。
- 不 force push、不改写他人分支、不提交 `.env`、密钥、数据集大文件。

## 7. 实验纪律

- 官方 Reward、金标数据、Test Set 冻结；不得用 Test Set 的失败轨迹做优化。
- Test 集固定为 retail_50（n=50，FROZEN）；Holdout 集在任何阶段都不得用于开发、调参或优化，只在最终报告启用。
- 过程指标只做诊断，不替换官方评分；不要求工具调用序列与参考完全一致。
- 付费 API 实验先报预算，由用户批准；正式实验前先用 5 个任务标定单任务成本。
- 禁止伪造数据、硬编码答案、跨任务读取其他任务状态。

## 8. Human Dashboard 机制（面向用户）

`docs/DASHBOARD.md` 是用户日常掌握项目的唯一入口；技术细节仍留在各专业文档，供 Bot 协作与追溯。Dashboard 不拼接原文，必须提炼、去重、结构化。

固定结构（顺序不变）：
1. 整体进度：里程碑状态、当前阶段。
2. 当前阶段进度：已完成 / 进行中 / 未完成，按任务 ID。
3. 最新变化：自上次汇报以来的重要变化。
4. 关键问题：问题 → 原因 → 方案 → 验证 → 状态。
5. 核心实验：关键指标、对照、结论（带 n、口径、实验 ID）。
6. 下一步计划：最重要的 3 个任务及唯一负责人。
7. 待用户决策：事项、可选方案、推荐方案及理由。

精简硬约束：≤100 行、≤1500 个中文字符；优先表格/状态标记/短结论；不写流水账、重复讨论、无关技术细节；不使用没有计算依据的进度百分比；状态必须区分 `已完成 / 待验证 / 进行中 / 阻塞 / 待审批`。每条重要结论附详细文档路径、任务 ID 或实验 ID。

更新触发：任务完成或状态变化、关键问题发现或解决、新实验结果、技术决策或计划变更、出现待用户确认事项、里程碑验收。普通代码修改不立即汇报。PM 负责维护 Dashboard；Chief 负责向用户汇报并协调待决策事项。Dashboard 必须由 `docs/TASKS.md`、Git 提交、`docs/REVIEW.md`、实验产物等真实证据生成，不得虚构进度。

对话式查询：Chief/PM 应支持「项目总览、当前进度、最新变化、关键问题、技术决策、实验进展、下一步、待我决策」。默认回精简版，用户要求展开时才给细节；日常聊天汇报 ≤300 字。

## 9. 按需汇报（查询路由与固定输出）

用户在项目群发「项目总览 / 当前进度 / 最新变化 / 关键问题 / 技术决策 / 实验进展 / 计划对照 / 下一步 / 待我决策 / 技术答疑」或语义相近问题时，Chief 识别意图并回答；需要细节时委派 PM（进度、计划、风险）或 Evaluator（实验、指标），其余由 Chief 直接答。

读取顺序：先 `docs/DASHBOARD.md`，再按下表只读必要文档，不全量扫仓库。

| 查询指令 | 优先读取 |
|---|---|
| 项目总览 | `docs/DASHBOARD.md` |
| 当前进度 | `docs/DASHBOARD.md`、`docs/TASKS.md` |
| 最新变化 | `docs/PROGRESS.md`、`docs/REPORT_STATE.json` |
| 关键问题 | `docs/RISKS.md`、`docs/REVIEW.md` |
| 技术决策 | `docs/DECISIONS.md` |
| 实验进展 | `docs/EXPERIMENTS.md` |
| 计划对照 | `docs/DEVELOPMENT_PLAN.md`、`docs/TASKS.md` |
| 下一步 | `docs/TASKS.md`、`docs/DASHBOARD.md` |
| 待我决策 | `docs/RISKS.md`、`docs/PLAN_CHANGES.md` |
| 技术答疑 | `docs/QA.md` |

固定输出：
- **当前进度**：当前里程碑；已完成任务数 / 总任务数；进行中任务；当前阻塞；下一步。
- **关键问题**：表格「问题｜根因｜解决方案｜验证结果｜状态」。
- **最新变化**：只列自上次汇报以来的新完成、新发现/已解决问题、新实验结论、计划变化、待用户处理事项；无变化就写「无」。
- **实验进展**：表格「实验组｜核心指标｜相对变化｜结论」，明确区分真实结果、预期目标、待测指标。
- **计划对照**：原计划｜实际进展｜偏差原因｜是否调整｜建议。
- **下一步**：只列优先级最高的 3 个任务，含负责人与验收标准。
- **待我决策**：决策事项｜可选方案｜推荐方案｜推荐理由｜影响。

通用约束：直接在群聊回复，不默认新建 Markdown；默认 ≤300 中文字，复杂问题可扩展；优先表格/状态标记/短结论；不重复未变化的信息；重要结论附任务 ID、实验 ID 或文档路径；信息过期或冲突先核实；不确定明确标注，不推测进度；普通查询不触发实验、不改代码、不改计划；用户说「展开」才给详细技术内容。

增量状态：`docs/REPORT_STATE.json` 记录最近一次成功交付的时间、Git commit、任务状态快照和重要问题 ID；只在汇报成功后更新，不存长文。首次查询无历史时明确标「首次汇报」。

## 10. 安全与权限

- API Key 只用环境变量注入，不写入代码、文档、日志或记忆。
- 破坏性操作（删数据、改权限、重写 git 历史）先问用户。
- 不访问与本任务无关的文件系统路径；评审者默认只读业务代码。

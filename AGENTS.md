# AGENTS.md — 协作规范（所有 Bot 必读）

## 1. 项目是什么

Retail Agent Evolution Lab：以 τ²-bench Retail 为统一实验环境，构建电商售后客服 Agent，跑 A（原生 Baseline）/ B（Enhanced）/ C（DSH）/ D（自进化）四组渐进实验，验证算法设计、Harness 与持续进化各自的价值。

权威计划：`docs/DEVELOPMENT_PLAN.md`（用户批准版，不得擅自改动）。当前只做 M0–M1，用户确认后才进入 M2。

## 2. 事实来源

Git 仓库里的文档是唯一共享事实来源；Bot 的私有记忆不能作为项目记录。任何结论都要落到 `docs/` 下对应文件，注明日期、命令与关键输出。用户提出的问题记 `docs/QA.md`，技术决策记 `docs/DECISIONS.md`。

## 3. 角色与文件所有权（一个文件只有一个主笔）

| 角色 | 负责文件 |
|---|---|
| Chief | `README.md`、`AGENTS.md`、阶段汇总与启动报告（README「运行方式」节可委托 Dev 维护） |
| PM | `docs/TASKS.md`、`docs/PROGRESS.md`、`docs/PLAN_CHANGES.md`、`docs/QA.md`、`docs/LEARNING_NOTES.md`、`docs/RISKS.md` |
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

## 8. 安全与权限

- API Key 只用环境变量注入，不写入代码、文档、日志或记忆。
- 破坏性操作（删数据、改权限、重写 git 历史）先问用户。
- 不访问与本任务无关的文件系统路径；评审者默认只读业务代码。

# QA — 问题与答复记录

格式：Q / A / 日期 / 提出人；未决问题标 OPEN。

## Q1 模型与预算

- Q：四组实验统一的「基础模型 / User Simulator / Judge」分别用哪个？预算上限多少？（2026-11-24，Chief 提出，待用户答复）
- 备选：全部 DeepSeek（deepseek-account）；Agent 用 DeepSeek、Judge 用更强模型；走已有 Bedrock GLM-5 网关。
- 状态：OPEN

## Q2 项目目录位置

- Q：项目放在 `/Users/ghhe/Projects/my_github/retail-agent-evolution-lab` 可以吗？（2026-11-24，Chief 提出）
- 状态：OPEN（默认按此路径）

## Q3 M0 范围

- Q：M0 是否只做「调研 + 骨架 + 评估器骨架 + 数据划分」，不跑任何付费任务？（2026-11-24）
- 状态：OPEN（默认是）

## Q4 数据口径二选一（阻塞 M0-6 与 M1 预算）

- Q：最终评估用哪套 Test？两套都已生成（PROVISIONAL，`verify_splits.py` → ALL CHECKS PASSED）：
  - **A `official40`**：Test = 官方 test n=40（train/test 严格不相交），Smoke 5（`46,63,67,76,99`）/ Dev 30 / Regression 39。
  - **B `retail50`**：Test = `retail_50.json` n=50（与官方 train 重叠 28、与 test 重叠 22；与公开榜单可比），Smoke 5（`3,46,67,76,99`）/ Dev 29 / Regression 30。
- 事实：Retail 共 114 条；官方 train 74 / test 40；「50 冻结」≠「官方 test」。官方 test 中 task 5 是上游 open issue，Test 不剔除，报告需单列含/不含该任务 TSR。`retail_50` 的 frame.digest 不可复现，冻结只认文件 sha256。
- 影响：Test 口径与样本量（40 或 50）、能否与官方榜单比、最终评估成本（B 高 25%）。
- 参见：`docs/PLAN_CHANGES.md` PC-003；两套划分详情 `data/splits/README.md`。
- 状态：OPEN（等用户拍板；拍板后删除另一套目录并记录理由）

## Q5 M0 阶段的付费调用额度

- Q：M0-2 的 DSH demo 与 M1-1 冒烟必然产生模型调用；是否允许「M0 阶段 ≤N 次 demo 级付费调用」，上限多少？QA Q3「M0 不跑任何付费任务」与 M0-2 冲突。
- 建议：允许 M0-2 单次 spike 限额（如 ≤¥20 或 ≤50 次调用），超限先报批。
- 状态：OPEN（阻塞 M0-2 的 demo 部分；静态源码核实不受阻）

## Q6 5pp 目标是否降级

- Q：n=50 时 5pp 只相当于 2.5 个任务，检测 5pp（80% power）需约 300–800 任务级样本。是否把「提升 5pp」从验收目标降为方向性期望，主结论改为「任务级配对 Bootstrap CI + 下界是否 >0」？
- 依据：`docs/reviews/Evaluator.md` B3、`docs/reviews/Reviewer.md` MAJOR 7。
- 状态：OPEN（不阻塞 M0，阻塞 M6 结论表述）

## Q7 消融实验是否必进最终报告

- Q：B0–B4、C0–C2、D0–D3 约 12 个配置，若全部进报告，轨迹量是主实验的 3–5 倍。是否必需？
- 状态：OPEN（决定 M1 之后预算量级）

## Q8 `docs/reviews/` 归属与生命周期

- Q：四份计划审查放在 `docs/reviews/`，不在 AGENTS §3 所有权表。是否定为「一次性产物，Chief 汇总进启动报告后归档」？
- 建议：是；后续正式评审结论仍写 `docs/REVIEW.md`。
- 状态：OPEN（PM 建议，待 Chief 确认）

# V2-Evaluator — 评测设计审核（2026-11-24）

审的对象：`docs/DEVELOPMENT_PLAN_V2.md` @2402150（310 行）。只审评测与统计口径，不改原文。
**结论**：划分与三层指标骨架可放行；但有 3 条 BLOCKER 必须改——judge 口径未拆、Holdout 功效被高估、per-successful 成本无算式。改完可进 M1，否则报告会出现不可复现或越界结论。

## BLOCKER

**B1 TSR 不是纯确定性量，V2 却把它写成「唯一主口径」。** Retail 112/114 条 `reward_basis=[DB, NL_ASSERTION]`，NL 判定是 LLM（`src/tau2/evaluator/evaluator_nl_assertions.py:209` 调 `generate`；`src/tau2/config.py:24` 默认 `gpt-4.1-2025-04-14`、temp 0），且可用 `TAU2_NL_ASSERTIONS_LLM` 换模型。V2 §3.1 要求 judge 也走 Bedrock GLM-5，则「官方 reward」随 judge 变。必须：① `frozen.json` 写 judge 模型/版本/temp/prompt sha256 与「是否偏离上游默认」；② §4.3 把 DB（确定性）与 NL（judge）分量分列，TSR 复算依赖缓存 verdict；③ 用 **Dev** 构造校准集量化 judge 差异并报 flip 率（禁 Test）；④ 换 judge 后不得声称与上游榜单数字可比。

**B2 Holdout n=18 撑不起「泛化」结论。** Wilson 95% CI ±21.0pp（p=.5）；配对 MDE（discordance 0.2）≈29.5pp。§7.7「任何进化结论必须附 Holdout」会把 18 条噪声当证据。改为预注册 tripwire（例：Holdout TSR 比同版本 Regression 低 >X pp，或出现安全违规即拒绝发布），结论句式只能是「未发现退化」，禁止写「保持/提升」；X 在 M5 前写死在 Release Gate。

**B3 per-successful cost 无算式，且 judge 成本不在官方字段。** `get_cost` 只汇总 agent/user 两侧（`src/tau2/utils/llm_utils.py:599-627`），judge 调用不计入；TSR≈0.5 时 per-successful 是比率估计。写死：`cost_total = Σ(角色 token×单价) + judge 调用`；`per_success = cost_total / successes`；CI 用任务级配对 Bootstrap 同时重算分子分母；`successes=0` 记 N/A，不得记 0 或 ∞。

## MAJOR

**M1 统计表述要写死参数。** n=50、p=.5 的单比例 Wilson 半宽 ±13.4pp（EXPERIMENTS.md 写 13.9 是正态近似；统一用 Wilson 并注明）；配对 MDE 12.5–21.7pp（discordance 0.1–0.3），5pp@80% 需 314–942 任务。必须写死：配对单位 = `task_id`（trials 嵌套在任务内，禁止按轨迹重采样）、10,000 次、seed=20261124、并报 discordant 对 (b,c) 与 b−c；A/B/C/D 有 6 个两两比较，需预注册主比较（建议 A vs D）或做 multiplicity 控制。

**M2 三层里 M1 到底能算什么。** 可机械算：官方 reward 的 DB 分量（逐任务、`1e-6` 容差）、tool calls、分角色 token、`duration` 的 avg/P50/P90、agent/user cost。依赖 judge：TSR/reward 的 NL 分量（须带 judge 版本 + 缓存 verdict）。M4 前统一「未测」：Tool Semantic Accuracy、Policy Violation、False Promise、Over-refusal、Response Quality。M1 报告出现后者任何数字即违规。

**M3 5 任务标定给不出区间。** n=5 的 Bootstrap CI 无意义（值全同则退化为单点，易被读成「稳定」）。只能给逐任务 min–max 与 max，用于预算量级；1.3 安全系数不是统计上界。建议 Smoke 每任务 ≥2 trials 再报方差，否则标「方差未测」；task 3 有 12 个金标动作，单列上界。

**M4 §8.2 控制变量仍有缺项**：judge temperature/args、`max_steps` 与超时**数值**、每 trial 的 seed 列表、价格表版本与生效日期、网关模型 revision 是否可 pin、User Simulator 参数、工具重试策略、`k=3` 与每任务 trials≥3 的一致性、`error_trials` 定义。缺一项即不可复核。

**M5 §8.3 结果表缺列**：CI、`error_trials`、Regression 与 Holdout 行、avg turns、judge flip rate。且 §8.1「报告单列含/不含 issue 的 TSR」在 retail50 下是空转——`4/5/7` 全在 Dev、Test 无 issue，措辞应改为「Test 无已知 issue；Dev 分析时标注 4/5/7」。另「与公开榜单可比」未核实榜单分母，暂不宜作承诺。

## MINOR

- P50/P90 用 `numpy.percentile` 线性插值，须写进表注；n=50 不报 P95 同意。
- Smoke ⊂ Dev：Dev 独立任务仍 30，但若分析剔除 Smoke 只剩 25，报告必须声明；Holdout 不含 Smoke。
- 三层②「缓存 verdict 差异=0」需定义 cache key（`task_id×trial×judge 三元组×prompt sha256`）并校验 cache 文件 sha256，否则空缓存可伪造 0 差异。
- 三层① 的浮点比较统一 `1e-6` 容差，与官方 `is_successful` 一致。

## 附录 A 五问结论

- **Q1 可行**：已核实 50+30+16+18=114，Smoke `3,46,67,76,99` ⊂ Dev，Test/Dev/Regression/Holdout 两两不交，`manifest.json:sets[*].sha256` 与五份文件实测一致（2026-11-24）。Smoke⊂Dev 不占额成立；注意 Dev 含 issue `4/5/7`。
- **Q2 不够**：见 B2，只能当 tripwire。
- **Q3**：见 M2。
- **Q4**（后端工具格式等价性）属 Dev 域，评测侧只要求：若两套 Runtime 工具调用格式不等价，`tool calls` 不可跨组直接比，报告须标注 trace 来源差异。
- **Q5 阈值不够严**：Tier① 可判，但需固定容差与比较粒度；Tier② 的「0 差异」需 cache key + 文件 sha256 双重证明；建议 replay 离线断网、只读缓存文件，并在 CI 里比对 cache sha256。

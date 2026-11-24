# REVIEW — 独立审核记录

> 所有者：Reviewer（本文件只记审核结论与证据；不改 `src/**`，不替 Dev 重写实现）。
> 记录规则：每个审核对象一节（`PLAN-*` / `M0-*` / `M1-*`），问题分级 BLOCKER / MAJOR / MINOR，结论只写「通过 / 不通过」。
> 结论变更必须附复核日期与命令输出；未跑过的写「未测」，不写「看起来没问题」。

---

## PLAN-001 `docs/DEVELOPMENT_PLAN.md`（2026-11-24）

- 审核对象：`docs/DEVELOPMENT_PLAN.md`（542 行，仓库 commit `9e2b11b`，用户批准版）
- 上游基线：`sierra-research/tau2-bench` main @ `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（2026-11-20），只读 clone 于 `/tmp/tau2-review`
- 方法：通读计划 → 对照上游源码/数据逐条求证 → 独立复算任务集合与评估口径 → 跑 `data/splits/verify_splits.py`。**未跑任何付费评测。**
- 同级过程产物：`docs/reviews/Reviewer.md`（一次性审查，细节更细）；本节的结论以本文件为准。

### 结论：**不通过（计划阶段）**

方向（四组对照、官方 Reward 冻结、单一冻结口径）成立，但按计划原文直接开工会在四处返工：数据口径、指标定义、工具执行归属、可复现性；且预算被低估 2–5 倍。改完可复审。**在 Q4 口径与预算未定之前，不接受任何成功率数字。**

### BLOCKER

**B1. 「官方 50 冻结任务」与 §4.2 冒烟命令不是同一批任务，存在 114 / 40 / 50 三套分母。**
- 证据：`data/tau2/domains/retail/tasks.json` 共 114 条；`split_tasks.json` = train 74 / test 40 / base 114；「50 冻结」是 `data/tau2/task_subsets/retail_50.json`（sha256 `dc7490f0…`，seed 42 分层，frame=base 114），只在 `--benchmark text` 时由 manifest 展开并校验 digest（`src/tau2/runner/presets.py:292,429-453`）。
- 计划 §4.2 用 `--benchmark none` 且未钉 task_id → 默认 base 前 5 条，实测为 id `0–4`；而 `retail_50` 前 5 条是 `6/8/11/13/14`（实测均属官方 **train**，不属 test）。
- 交叉泄漏：`retail_50` ∩ 官方 test = **22/40**，∩ train = **28/50**；§8.1「从剩余任务构造 Dev/Regression」若按官方 train 抽，会把 28 条测试任务放进开发池。
- 现状：已升级为 `docs/PLAN_CHANGES.md` PC-003 + `docs/QA.md` Q4，两套划分已生成（PROVISIONAL），`verify_splits.py` 我独立复跑 → `ALL CHECKS PASSED`。
- 关闭标准：用户对 Q4 拍板 → 选中 `manifest.json` 的 `status` 改 `FROZEN`、删除另一套；任何 run 的 `frozen.json` 必须写死 benchmark/revision/subset sha256/commit/显式 task_ids；冒烟禁用 `--num-tasks`，只用 `--task-ids`。

**B2. 「离线复算差异 ≤ 0」在官方实现下不可达（原 TASKS M1-3 表述）。**
- 证据：Retail `reward_basis` 实测为 112 条 `(DB, NL_ASSERTION)` + 2 条 `(DB)`，**0 条 COMMUNICATE**；40 条任务含 1–4 条 `nl_assertions`，由 LLM judge 判定（`docs/evaluation.md:54,58,73`）；`tau2 evaluate-trajs` 会对 results 内嵌任务重评（`src/tau2/cli.py:1027-1046`），judge 重跑可能翻转；零售域 `communicate_checks` 为 null。
- 计划 §4.4「能够从保存的 Trace 离线复算」未给判定阈值，与 M1-3 的「≤0」不是同一要求。
- 现状：TASKS M1-3 已改为两档（复用已存 verdict 差异=0；重跑只报翻转率 + judge 版本；DB 分量逐任务全等），但仍是 **PROPOSED**，未经 Chief/用户批准。
- 关闭标准：两档验收获批；M1-3 报告同时给 judge 模型/prompt hash/翻转率；DB 分量不等即判失败。

### MAJOR

1. **指标定义与官方字段不对齐**（§4.3）：`Task Success Rate` 的「有效执行」未定义（官方先剔 `INFRASTRUCTURE_ERROR` 再算，`src/tau2/metrics/agent_metrics.py:128-150`）；`DB Accuracy` / `Communication Accuracy` 被写成同级结果指标，实际 DB 是 reward 乘积因子、COMMUNICATE 在零售 114 题出现 0 次（`communicate_info` 非空的 36 题只是诊断）；`pass^3` 官方是 `pass_hat_k = C(s,k)/C(n,k)`（`agent_metrics.py:113`），仅 k=trials 时等价于「3 次全成功」。→ M0-5a 每个指标补「官方字段名 / 分母 / 是否 gate reward」三列。
2. **金标泄漏只有禁令、没有技术措施**（§5.2「不得读取测试任务金标」）。金标与 Agent 同仓：`tasks.json[*].evaluation_criteria.actions`（112 条非空，task 0 有 5 条参考轨迹）与 `nl_assertions`；上游还把完整 `Task` 传给自定义 Agent 工厂（`src/tau2/runner/build.py:173 task=task`）。C/D 组若用默认 DSH profile（含 shell/file 工具）即可读 `data/`；Optimizer 亦可改 golden。`docs/TASKS.md` 里**没有任何任务**负责实现隔离与验收 → 需落到 M0-4/M1-5，关闭标准是「Agent 进程读 `data/` 必报错」的可执行测试 + 工具白名单入 trace。
3. **工具执行归属未定**（§6.4 只有「禁止两个 Runtime 重复执行」的约束）：orchestrator 自己执行 tool_calls（`src/tau2/orchestrator/orchestrator.py:327,931`），DSH 内部 loop 也执行。必须二选一并写进 DESIGN：(a) DSH 内部执行、Adapter 只回文本（官方 trace 无 tool 消息，过程指标只能取自研 trace）；(b) DSH 经绑定的 Environment 执行、orchestrator 不重复执行。另需实测多进程/`--workers` 是否打断进程内 MCP 与 DB。
4. **自定义 Agent 接入缺启动路径**（§5.3「通过注册机制接入」）：`--agent` 的 choices 在 `add_run_args` 时由 `get_options()` 固化（`src/tau2/cli.py:78-83`），registry 为模块级单例，入口只有 `tau2 = tau2.cli:main`（`pyproject.toml:96`）；需自建 console 入口先 import 扩展。上游硬约束：assistant 消息 `content` 与 `tool_calls` 互斥（`src/tau2/agent/AGENTS.md:37`），DSH 常两者并存，adapter 必须规范化。工厂签名须 `factory(tools, domain_policy, **kwargs)`（`src/tau2/registry.py:112-136`）。
5. **§5.5「提升 5pp」在 n=50 下不可判定**：5pp ≈ 2.5 个任务，单比例 95% CI 半宽约 ±13.9pp；配对设计检测 5pp 需数百任务。已提 PC-006（降为方向性期望，主结论改「效应量 + 任务级配对 Bootstrap CI + 下界是否 >0」），待批。
6. **三个过程指标无定义来源**（§4.3）：`Tool Semantic Accuracy` / `Policy Violation Rate` / `False Promise Rate` 无出处、无 rubric、无一致性校验。官方已有 `src/tau2/judges/tool_use.py` 可优先复用；自研 judge 必须记模型/rubric 版本/prompt hash/人工抽检一致性。
7. **预算规模按 600 条报批明显不足**（§8.3）：未含消融（B0–B4、C0–C2、D0–D3 约 12 配置）与 D 组迭代重跑，实际约 1,350–2,850 条（PC-004）。且一条轨迹含 Agent + User Sim + judge 三次计费，成本口径必须写清。
8. **`docs/STARTUP_REPORT.md:28` 有一处事实错误**：「改成冻结集后前 5 条 id 6/8/11/13/14 落在官方 test」——实测这 5 条全部属官方 **train**，不属 test（`retail_50` ∩ test 的 22 条里不含它们）。结论（改用 `--task-ids`）不变，但依据必须改正，否则会误导 Q4 判断。

### MINOR

1. 默认冒烟的 5 条 `0–4` 中含 task 4（上游 open issue `issue_2b74ee61`），不构成泄漏但会污染冒烟通过率；显式 task_id 时排除。
2. `data/splits/*/manifest.json` 的 `source` 路径指向 `/tmp/...` 与另一 Bot 的工作区（`/Users/ghhe/Projects/my_github/tau2-bench/...`），仓库自身不可复现；sha256 已足够，但应把路径换成「upstream repo@commit + 获取命令」，或在冻结时把 4 个 ID 清单与 sha256 一并入库。
3. 两套 PROVISIONAL 划分目录并存；Q4 前若有脚本误用，结果无效。建议 `verify_splits.py` 增加「实验模式拒绝非 FROZEN manifest」。
4. `docs/REVIEW.md` 的所有权冲突：AGENTS §3 归 Reviewer，`docs/TASKS.md` M0-8 却把 REVIEW.md 列为 PM 产出。建议：Reviewer 写结论，PM 只能以引用方式加汇总（对应 QA Q8）。
5. Latency 只能按 simulation `duration` 报（`src/tau2/data_model/simulation.py:1111-1113` 无单次调用时延）；「Token 预算」不是 tau2 CLI 参数，需 adapter 自实现并写入 `frozen.json`。
6. custom run 的 resume 需 `--auto-resume`（`docs/running-the-benchmark.md:276`）；`--benchmark none` 的 User Simulator 默认 `gpt-4.1-2025-04-14`，与 released benchmark 的 `gpt-5.5` 不同（`:199-201`），照抄 §4.2 命令会静默改变模拟用户模型。

### 已独立核实成立（正面）

- 上游事实：114 任务；train 74 / test 40 / base 114；issues 4/5/7；`retail_50` 50 条、sha256 `dc7490f0…`、与 train 重叠 28 / test 22；`retail_50` 前 5 条 `6/8/11/13/14` 均属 train；默认前 5 条 `0–4`。
- 评估：final reward = reward_basis 乘积（`docs/evaluation.md:58`）；judge 默认 `gpt-5.5` / NL-assertion `gpt-5.4-mini-2026-03-17`（`:73`）；`pass_hat_k` 存在（`agent_metrics.py:113`）；`tau2 run-pass3` 存在；`SimulationRun` 有 `agent_cost` / `user_cost` / `agent_usage`（`simulation.py:1117-1126`），token 与成本可复算。
- 数据划分：用我自己的 clone 复跑
  `python3 data/splits/verify_splits.py --tasks /tmp/tau2-review/data/tau2/domains/retail/tasks.json --split /tmp/tau2-review/data/tau2/domains/retail/split_tasks.json --subset /tmp/tau2-review/data/tau2/task_subsets/retail_50.json`
  → `official40: smoke=5 dev=30 regression=39 test=40 union=114 disjoint=yes`、`retail50: smoke=5 dev=29 regression=30 test=50 union=114 disjoint=yes`、`ALL CHECKS PASSED`；两套 test 与上游定义集合相等（含顺序）。
- 参考资料 5 个 URL 全部 HTTP 200。
- AGENTS §6「不伪造数据、不硬编码答案」与 §8「Reviewer 只读业务代码」在本轮执行中未被违反（本轮未改 `src/**`）。

### 未验证（不得当成结论）

- 任何成功率、成本、时延数字：**未跑付费评测**，且口径未定。
- DSH 能力（Hook / Skills / 上下文管理 / 进程内 MCP）：只读了 GitHub master 的 SDK README（stdio JSON-RPC 子进程；`dsh_home` 必填），**未在本机 spike，无 file:line**；M0-2 给出 go/no-go 前，§6.2 的能力描述只能算假设。
- judge 翻转率：需 5 任务标定实测，未跑。
- `build_splits.py` 重生成后与现有文件的逐字节 diff：未做（只做了独立校验脚本）。

### 复审条件（全部满足则本节改「通过（计划阶段）」）

1. Q4 拍板，选中划分 FROZEN、另一套删除并留删除理由。
2. §4.2 命令改为官方口径或显式 `--task-ids`；§4.3 指标三列落表；§8.2 种子/超时/Token 预算可执行；§8.4 gate 可判定。
3. M1-3 两档验收与 PC-006 结论口径获批。
4. 泄漏防护有可执行测试通过（Agent 读 `data/` 报错、工具白名单入 trace）。
5. `docs/STARTUP_REPORT.md:28` 事实错误已更正。

---

## 复核命令与输出（可重跑）

```bash
# 1) 任务集合交叉复核（2026-11-24）
python3 - <<'EOF'
import json
sp=json.load(open('/tmp/tau2-review/data/tau2/domains/retail/split_tasks.json'))
sub=json.load(open('/tmp/tau2-review/data/tau2/task_subsets/retail_50.json'))['task_ids']
ts=json.load(open('/tmp/tau2-review/data/tau2/domains/retail/tasks.json'))
from collections import Counter
print({k:len(v) for k,v in sp.items()})
print('overlap train',len(set(sub)&set(sp['train'])),'test',len(set(sub)&set(sp['test'])))
print(Counter(tuple(t['evaluation_criteria']['reward_basis']) for t in ts))
print('nl_assertions',sum(1 for t in ts if t['evaluation_criteria'].get('nl_assertions')))
print('first5', [t['id'] for t in ts[:5]], sub[:5])
print('issues',[t['id'] for t in ts if t.get('issues')])
EOF
# 输出：{'train': 74, 'test': 40, 'base': 114} / overlap train 28 test 22 /
#       Counter({('DB','NL_ASSERTION'):112, ('DB',):2}) / nl_assertions 40 /
#       first5 ['0','1','2','3','4'] ['6','8','11','13','14'] / issues ['4','5','7']

# 2) 划分完整性（2026-11-24，ALL CHECKS PASSED）
python3 data/splits/verify_splits.py \
  --tasks /tmp/tau2-review/data/tau2/domains/retail/tasks.json \
  --split /tmp/tau2-review/data/tau2/domains/retail/split_tasks.json \
  --subset /tmp/tau2-review/data/tau2/task_subsets/retail_50.json
```

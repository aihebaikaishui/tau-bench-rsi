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

---

## M0-6 数据划分冻结（2026-11-24）

- 审核对象：`data/splits/retail50/**`（`manifest.json` + `test/dev/regression/holdout/smoke.json`）、`data/splits/official40/**`、`data/splits/README.md`、`docs/EXPERIMENTS.md`
- 冻结提交：`bc3134d feat(M0-6): freeze retail_50 splits (50/30/16/18), smoke⊂dev, three-layer eval caliber`；文档更正 `1fbb722` / `5e72a60` / `fe85626`；上游 clone `/tmp/tau2-review`（main @ `768f3d8`）
- 方法：逐项核对 manifest 字段 → 独立重算五个集合（不调用 `verify_splits.py` 的结论）→ 自己跑 `verify_splits.py` → 用 `build_splits.py` 重建到 `/tmp` 做确定性 diff。**只读 `data/`，未改任何冻结文件；未跑任何付费评测。**

### 结论：**通过（M0-6 可收口）**，附 3 条 MINOR，不阻塞

冻结数据本身正确、可复现、与上游 `retail_50` 逐条一致；清单 6 项中第 5 项「README/EXPERIMENTS 明写禁用 `--num-tasks 5`」只部分满足（见 MINOR-1），属文档补字，不影响数据有效性。

### 逐项核对

1. **manifest 冻结字段与 sha256：通过。** `status=FROZEN`、`frozen=true`；`decision` 记录 `Q4 / approver=user / decided_at=2026-11-24`，`basis`=「用户 2026-11-24 批准：Test = retail_50（n=50），作为唯一正式 Test 口径」；`generator.script_version=2.0.0`、`script_sha256=b76a42c6…` 与 `data/splits/build_splits.py` 实际 sha256 一致。五个集合文件的 sha256 与 manifest `sets.*.sha256` 全部相等（test `f12fcb92…`、dev `9681a700…`、regression `def5df78…`、holdout `7d510ec2…`、smoke `6e323bac…`）。
2. **五集合规模与互斥：通过。** test 50 / dev 30 / regression 16 / holdout 18 / smoke 5；`smoke⊂dev=true`；test、dev、regression、holdout 两两交集均为 0；并集 **114**（不是 119），unique 114，所有 ID 在 0–113；已知 issue 任务 4/5/7 全在 dev；smoke=3,46,67,76,99 全在 dev。manifest 的 `tile_check={union_n:114, all_114:true, smoke_subset_of_dev:true}` 与实测一致。
3. **与上游 `retail_50` 一致性：通过。** `data/splits/retail50/test.json` 的 `task_ids` 与 `/tmp/tau2-review/data/tau2/task_subsets/retail_50.json` 的 `task_ids` **逐条相等（含顺序）**；上游文件 sha256=`dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be`，与 manifest `source.subset_json_sha256` 一致。交叉核对：test∩官方 train=28、test∩官方 test=22（与 Q4 声明一致，无改号/删增）。
4. **official40：通过。** `data/splits/official40/manifest.json` 为 `status=BACKUP-ALTERNATIVE`、`frozen=false`、`status_note` 明写「Kept as alternative caliber only; not used in experiments. Do not delete.」；目录保留 test/dev/regression/smoke，无 holdout；README §3 与 EXPERIMENTS 均写明不参与实验、不得删除。
5. **README/EXPERIMENTS 措辞：部分通过（MINOR-1）。** FROZEN 状态、Test 封存、Holdout「只在最终报告启用」、official40 不用于正式评估均已写明；`docs/EXPERIMENTS.md:28` 有「Smoke 必须 `--task-ids` 显式指定（`--num-tasks` 会落到 Test）」，但 README 与 EXPERIMENTS 都**没有字面「禁用 `--num-tasks 5`」**，`data/splits/README.md` 也没有「冒烟必须 `--task-ids`」这句（该禁令只出现在 `docs/QA.md` Q4「冒烟只用 `--task-ids`，禁用 `--num-tasks`」）。不影响数据，但建议在 README 冒烟行补一句。
6. **独立复跑 `verify_splits.py`：通过。** 真实输出：

```text
$ python3 data/splits/verify_splits.py \
    --tasks  /tmp/tau2-review/data/tau2/domains/retail/tasks.json \
    --split  /tmp/tau2-review/data/tau2/domains/retail/split_tasks.json \
    --subset /tmp/tau2-review/data/tau2/task_subsets/retail_50.json
retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes smoke⊂dev=yes
official40 [BACKUP-ALTERNATIVE]: test=40 dev=30 regression=39 smoke=5 union=114 disjoint=yes
hashes:
  tasks.json     8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8  (114 tasks)
  split_tasks    ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20
  retail_50      dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be
ALL CHECKS PASSED
```

### 额外独立验证（超出清单）

- **确定性**：`python3 data/splits/build_splits.py --frame retail50 --tasks /tmp/tau2-review/.../tasks.json --split .../split_tasks.json --subset .../retail_50.json --out /tmp/m06-rebuild` 重建后，5 个集合文件除 `generated_at` 外与仓库逐字段相同；`manifest.json` 仅 `source` 三个输入路径不同（我传入的是 `/tmp` 路径），`status/decision/sets/tile_check` 全同 → 冻结文件确由脚本生成、未被手改。
- **上游 hash 实算**：`sha256(tasks.json)=8e03ebce…`、`sha256(split_tasks.json)=ed0580ec…`、`sha256(retail_50.json)=dc7490f0…`，与 manifest `source.*` 记录一致。

### MINOR（不阻塞收口）

1. **文档缺字**：README/EXPERIMENTS 未写「禁用 `--num-tasks 5`」，README 缺「冒烟必须 `--task-ids`」。建议 `data/splits/README.md` §2 冒烟行与 `docs/EXPERIMENTS.md:28` 各补一句；或明确以 `docs/QA.md` Q4 为准并在两处引用。
2. **`verify_splits.py` 对上游锁定的校验偏弱**：它要求 `source.*_sha256` / `upstream_commit` 字段存在并打印实算 hash，但**不 assert `sha256(输入文件) == manifest 记录值`**，也不校验 `decision.approver/decided_at`。本次我手工比对一致；建议补 3 行 assert，否则换一个上游 commit 只要集合仍能拼成 114 也可能 PASS。
3. **test 的 strata 元数据漂移**：当前 manifest 记 test `multi=17 / address_only=1`（task 17 记 address_only），而更早 PROVISIONAL 版是 `multi=16 / address_only=2`；`task_ids` 与上游一致，故只是本地分类器标签变化。建议 README 注明 strata 由本地 `write_profile` 分类器计算、仅供分层报告，与上游 `retail_50.json` 的 `strata` 不是同一口径。

### 未测 / 边界

- 未跑任何 `tau2` 仿真或付费评测（M0-6 不需要）；未验证 `--task-ids` 在真实运行时确实只取指定任务（留给 M1-1 冒烟验收）。
- 冻结的可信度依赖「git 历史 + sha256 + 用户 Q4 批准」；`build_splits.py` 自身硬编码 FROZEN/decision（第 44、74-78、86-87 行），若脚本与数据被同一次提交改写，本地校验无法区分——需靠 commit review（`bc3134d` 已在 PLAN_CHANGES PC-003 记录）。

### 独立复核补充（Reviewer，2026-11-24 19:03，另一个 Reviewer 会话重跑）

数据划分结论维持：**通过**。以下更正 1 处事实、把清单第 5 项改判为不通过，并补 1 MAJOR / 2 MINOR；均有可重跑命令支撑。

1. **事实更正（确定性 diff）**：重建到 `/tmp/m06-rebuild` 后，五个集合文件逐字节相同；`manifest.json` 只有两处不同——`generated_at` 与 `source.split_tasks_json`（我传入 `/tmp/tau2-review/...`，原记录为 `/Users/ghhe/Projects/my_github/tau2-bench/...`）。`tasks_json`/`subset_json` 原 manifest 本就记录 `/tmp` 路径，与我传入值相同。故「逐字节一致（generated_at 除外）」只对五个集合文件成立；manifest 含绝对输入路径，**跨路径重建不可能逐字节一致**，README §4 的措辞应收窄。
2. **第 5 项改判：不通过（口径不可判定）**。三层表 ① 写「复算 reward 与在线逐条比对，差异必须 = 0」，但 114 条中 112 条 `reward = DB × NL_ASSERTION`，NL_ASSERTION 由 LLM judge 给出：① 若不调模型则无法复算完整 reward，若复用 verdict 就等价于 ②，该行按原文不可执行。与用户批准的 Q11/PC-009「确定性评估＝DB 状态、工具回执等无随机性分量，逐任务全等」冲突。建议改为「① 比对 DB 分量 + action_checks（action_checks 仅诊断、不 gate），完整 reward 比对归 ②」。证据：`docs/QA.md:97-99`、`docs/PLAN_CHANGES.md:119-126`、committed `docs/EXPERIMENTS.md` 三层表。因 TASKS 的 M0-6 验收 ①–⑨ 不含此节，**M0-6 数据划分仍可通过**；此项归 M0-5a 文档收口，但必须在 M1-3 验收前关闭，否则 M1-3 无法判定。
3. **MAJOR（新增）official40 不是「干净备选」**：其 test 40 条中有 **18 条**将在 retail50 的开发中被接触——dev 8 条（`5,27,61,90,94,101,108,111`）、regression 3 条（`9,12,55`）、holdout 7 条（`33,45,51,60,62,77,100`）；且 official40 test 含已知 issue 任务 `5`（retail50 test 不含）。README/EXPERIMENTS 只写「不参与实验」，未说明这层污染。建议 `data/splits/README.md` §3 补一句：若未来改口径到 official40，这 18 条已被开发接触，不能当未接触 Test。
4. **MINOR（新增）**：① `smoke.json` 无 `status` 字段，`verify_splits.py` 对 smoke 显式跳过 payload status 校验，五份集合文件的状态字段不一致；② `verify_splits.py` 汇总行的 `disjoint=yes` 是**打印常量**，即使检出重叠也照打（只是随后列 FAILED），建议改为按校验结果输出。
5. **新增正面证据**：GitHub API 独立确认 `01e812d1d1c4df6d8d2299bf175e482527112244` 是 `data/tau2/domains/retail/tasks.json` 最后一次修改提交（2026-03-18，commit message 为 τ³-bench 1.0.0）；本机 shallow clone 无法证明这一点，故另行取证，与 manifest 声明一致。

---

## V2 审核 `docs/DEVELOPMENT_PLAN_V2.md`（2026-11-24）

- 审核对象：Chief 指定 commit `2402150`（310 行）；审时文档已被 PM 按 Evaluator 意见改到 **407 行 @ `ab188e3`**。本结论针对当前版本；2402150 的 5 条 MAJOR 多数已修复（Holdout 用法、Dev 有效基数、复算三档、issue/Test 口径），未闭合项见下。
- 方法：逐节对照原件 `docs/DEVELOPMENT_PLAN.md`（未改）、PC-001…PC-012、QA、冻结产物；独立复算划分；对照上游 `sierra-research/tau2-bench@768f3d8` 源码。**未跑付费评测。**
- 结论：**不通过（0 BLOCKER / 2 MAJOR / 8 MINOR）**。M0-6 数据划分已另行通过（第 109-170 行）；修完 2 条 MAJOR 可复审。

### MAJOR

**M1. §4.2 未写 benchmark 模式，而冒烟与 Test 必须用两种不同模式。** 冒烟任务 `3,46,67,76,99`（§8.1）不在 `retail_50` 冻结子集内；`--benchmark text` 下 `--task-ids` 必须 ⊂ 冻结子集，否则报 `Requested task IDs are outside the frozen subset; use --benchmark none for custom tasks`（`src/tau2/runner/presets.py:288-294`）。照 §4.2 字面写 `--benchmark text --task-ids 3,46,...` 必失败；改 `--benchmark none` 才能跑，但那是 custom run，默认 User Sim 是 `gpt-4.1-2025-04-14`（`docs/running-the-benchmark.md:199-211`），须显式 `--user-llm`。关闭标准：写死两条命令模板——冒烟 `--benchmark none --domain retail --task-ids 3 46 67 76 99 --user-llm <gateway> --workers 0`；Test `--benchmark text --domain retail --language en`（完整 50 条，不给 task-ids）。并把 `--workers 0` 语义写清：released 下 0 被提升为 1 个 worker 进程，custom 才是 in-process（`src/tau2/runner/cli.py:284-296`）。

**M2. §4.3.1 的 judge 证据链错误，且 GLM-5 judge 不能按文中方式切换。** 上游 NL-assertion judge 默认是 `gpt-5.4-mini-2026-03-17`、`reasoning_effort=low`（`src/tau2/config.py:49-50`；`src/tau2/evaluator/evaluator_nl_assertions.py:118-121`），不是 `gpt-4.1`（那是 agent/user 默认，`src/tau2/config.py:28-29`；`config.py:24` 是空行）。该版本**没有** `TAU2_NL_ASSERTIONS_LLM` 环境变量（全仓 grep 为空），换 GLM-5 只能改上游 `config.py` 或进程内注入常量。关闭标准：更正事实与行号；写明 judge 属 patched upstream——M0-1 记录补丁 diff + sha256，`frozen.json` 记 `is_upstream_default=false` 与 `prompt_sha256`；§4.3.1 规则 3 的结论不变（换 judge 即不得与榜单比）。

### MINOR

1. §8.1 Dev 行仍保留「Smoke 5 若与 Dev 冲突…M0-6 核实」旧条件句，与下一行「已核实定稿」重复；删旧句。
2. §九 目录仍写 `official40/（ARCHIVED-BACKUP）`，§8.1 与 manifest 已统一 `BACKUP-ALTERNATIVE`；改齐。
3. §十二 第 2 条仍把 M0-6 写成「Evaluator 核实可行性并重建」待办，实际已冻结（`bc3134d`）；改为已完成。
4. `data/splits/*/manifest.json` 的 `source` 仍指向 `/tmp/...` 与另一 Bot 工作区，仓库自身不可重建（PLAN-001 MINOR 未关闭）；改成上游相对路径 + sha256。
5. §4.4 档①「逐任务完全一致」未给 DB 快照规范化规则（行序、数值格式）；建议定义 canonical JSON（排序键 + `1e-6`），否则不同 dump 会假负。
6. §7.7/§8.4/§8.5.1 只说 tripwire 的「结论句式」，未写越线后的后果（是否影响 M6 验收/回滚）；建议明确「越线只记负结果，不改变已发布版本；M6 验收不以 Holdout 为门」。
7. §4.3 引官方 `get_cost` 行号错（实际 `src/tau2/utils/llm_utils.py:778`，非 599-627）；§8.2 成本式「Σ(角色) + judge」在 roles 含 judge 时会重复计数，写明 roles = agent + user。
8. §一「不要求正向结果」仍挂 PC-011，但 PC-011 正文无此内容（PC-012 也没有）；补 PC 或引用启动会决定。另变更索引「审批」列 §8.5 行写的是审核编号而非审批人，建议改「Chief + PC-009/010」。

### 已独立核实一致（正面）

- 划分：`python3 data/splits/verify_splits.py ...` → `ALL CHECKS PASSED`；test 50 与 `retail_50.json` 逐条相同；dev30/reg16/holdout18/smoke5，union 114，除 dev∩smoke=5 外两两不交；smoke `3,46,67,76,99` ⊂ Dev；issue 4/5/7 全在 Dev；test∩官方 train=28、∩官方 test=22。
- 指标：Retail `reward_basis` 确为 `(DB, NL_ASSERTION)×112`、`(DB)×2`、COMMUNICATE 0；`pass_hat_k` 在 `num_trials<k` 时 `raise ValueError`（`src/tau2/metrics/agent_metrics.py:113-127`）；`get_cost` 只算 agent+user（`src/tau2/utils/llm_utils.py:778`）。
- 统计：n=50 Wilson 半宽 13.4pp、n=18 约 20.9pp，与 §5.5/§8.5.1 一致。

### M0-6 复核

- 同第 109-170 行（另一 Reviewer 会话的详审）：**数据划分通过**，本节不重复。剩余收尾项归 M0-5a（指标口径）与 M1-3（复算），不影响划分冻结。

---

## PLAN-002 V2 复审（当前 407 行版，2026-11-24 19:18）

- 审核对象变化：PM 指定的 `2402150`（310 行）已被 `7b643a3`、`1db1b80`、`b3c838e`、`243bec1` 改到当前 **407 行**（工作区仍有未提交改动）。上一节（第 173 行起）审的是 310 行版；本节以当前版本为准，逐条标注已关闭/未关闭。
- 方法：逐节对照 8 项用户决定与 PC-001…PC-012；对上游 `sierra-research/tau2-bench` 的 `768f3d8`（当前 main）与 `01e812d1`（V2 §8.1 写的数据 commit）两个版本的源码分别核对。未跑付费评测。
- **结论：不通过（1 BLOCKER / 5 MAJOR / 11 MINOR）**。M0 其余任务可继续；**B1 关闭前 M0-4 不应开工**（judge 字段会写错）。

### BLOCKER

**B1 §4.3.1 judge 溯源有三处事实错误，且缺少"让 judge 走网关"的可执行机制。**（§4.3.1，V2:118-126）

1. V2 引 `src/tau2/config.py:24`「默认 judge = `gpt-4.1-2025-04-14`、temperature 0」——这只在 `01e812d1`（2026-03-18）成立（`config.py:23-24`，且 24 是 temperature 常量行）。V2 全文没有写"代码锁定哪个 commit"，`docs/M0-UPSTREAM.md` 也尚不存在。按当前 main `768f3d8`（2026-11-20），默认 judge 是 `gpt-5.4-mini-2026-03-17` + `{"reasoning_effort":"low"}`（`src/tau2/config.py:49-50`），**没有 temperature**。两种锁定下 `is_upstream_default` 的基线正好相反。
2. V2 写「可用环境变量 `TAU2_NL_ASSERTIONS_LLM` 覆盖」——**该变量不存在**。`768f3d8` 的 `src/tau2` 内 `TAU2_` 只有 `TAU2_DATA_DIR`、`TAU2_CONTROLLER_TOKEN`、`TAU2_VOICE_ID_*`；`01e812d1` 的 `config.py` 也无 getenv；CLI 无 judge 参数。judge 是模块常量，直接传给 `generate`（`src/tau2/evaluator/evaluator_nl_assertions.py:117-121`）。
3. V2 引 `evaluator_nl_assertions.py:209 调 generate` 也不对：`768f3d8` 该文件共 197 行、调用在 117；`01e812d1` 在 121。
4. 后果：用户决定③要求 Agent/User/Judge 全走 GLM-5，但计划没给 judge 的覆盖手段——只能改上游常量（patch），计划既没写、也没报批。M0-4 的 `frozen.json` 模式（V2:122）写 `temperature/max_tokens`，对 reasoning judge 不适用；TASKS M0-4 ⑤ 同样写「温度」。
5. 关闭标准：① §8.1/§4.3.1 写死代码 commit 与 config 行号；② judge 块改为 `provider/model/revision/args（temperature 或 reasoning_effort）/prompt_sha256/is_upstream_default/code_commit`；③ 写明改 judge 的手段（patch `DEFAULT_LLM_NL_ASSERTIONS` + 记 patch sha256，或包装层）并报用户批准；④ 改掉两处行号。

### MAJOR

**M1（PLAN-001 MAJOR 2 未闭环）C 组的金标隔离仍只有禁令。** §7.2 只覆盖 M4 的 Optimizer；§6.4 没有「DSH 运行时只挂 Retail MCP 工具、禁用 shell/file 工具」的硬约束，也没有验收项。DSH 默认 profile 带文件工具（PLAN-001 已取证），C 组进程可直接读 `data/tau2/domains/retail/tasks.json`（含 actions/nl_assertions）与 `data/splits/retail50/test.json`。关闭：§6.4 加一条硬约束 + M3 验收加负向测试（agent 尝试读 `data/` 必须失败）。

**M2（PLAN-001 MAJOR 4 未闭环）自定义 Agent 仍无注册/启动路径。** V2 全文无 registry、入口、消息格式的任何约束；上游三条硬约束不变：`--agent` 的 choices 来自 `get_options().agents`（`src/tau2/cli.py:78-83`）、console 入口只有 `tau2 = tau2.cli:main`（`pyproject.toml:95-96`）、工厂签名 `factory(tools, domain_policy, **kwargs)`（`src/tau2/registry.py:112-136`）；另有 assistant 消息 content 与 tool_calls 互斥（`src/tau2/agent/AGENTS.md:37`）。B/C/D 在 `tau2 run` 内仍无启动路径 → M2 无法开工。关闭：指定「注册 + 入口」方案并给 `--dry-run` 证据；可放 M0-7/DESIGN，但 V2 必须指明落点。

**M3（承接上一节 M3，未修）benchmark 模式未写定。** §4.2 仍只写 `--task-ids`，不写 `--benchmark`；后果可验证：custom 默认 User Sim 为 `gpt-4.1-2025-04-14`（`src/tau2/config.py:31`），released 默认 `openai/gpt-5.5`（`:320`，由 `src/tau2/runner/presets.py:307` `setdefault` 注入）；released 还把 `--workers 0` 提升为 1（`src/tau2/cli.py:178`）。§8.2 的 frozen 字段没有 benchmark 名与 revision。关闭：给完整命令模板 + `--dry-run --json` 证明 5 calls；`frozen.json` 记 benchmark/revision；报告写明「任务集同榜单、模型不同，不可与榜单数字比」。 模板还必须写死 `--max-concurrency 1`：默认 3（`src/tau2/config.py:9`），`--workers 0` 只是单进程、最多 3 个 sim 并发（`src/tau2/runner/batch.py:1146`），V2 §4.2 的「工具/DB 进程内共享」约束并未被它锁住；否则给 per-task 环境隔离证据。

**M4 Dev 基数与 issue 口径三份文档互斥。** §8.1 写「有效分析基数 = 25（30−5）」，但同段又说 issue 4/5/7「不计模型错误」→ 失败分析基数应为 **22（30−5−3）**；PC-012 item 3 说「Dev 分析报含/不含两版 TSR」，而 TASKS M0-6 ⑧ 与 V2 说「不设两套分母」。关闭：定一个口径（建议 Dev 报 n=30；剔 issue 的敏感性分析 n=27；失败分析基数 22），同步 PC-012/§8.1。

**M5（承接上一节 M2，未修）§一新增研究目标无有效变更卡。** V2:37-43 的「不要求正向结果、要求真实可信可复现」标为「用户 2026-11-24」，但 PC-011 只批准「原件不改、另生成 V2」；`QA.md`、`STARTUP_REPORT.md` 均无此决定。关闭：补一张用户批准的 PC（研究目标级）或删除该句。

### MINOR

1. **缓存键缺 `assertion_index`**（§4.4 Tier②，V2:135）：每题 1–4 条 `nl_assertions`，键只有 `task_id × trial × judge × prompt_sha256` 无法定位到条目，建议加 `assertion_index` 或 assertion 文本 sha256。Tier① 还需写「只重放已存 trace」与 DB 快照规范化（行排序键、浮点 `1e-6`）；Tier③ 翻转率分母（assertion 数 vs 任务数）未定义。缓存键还需含 **run 作用域**（`run_id` 或 `trace_sha256`）：同一 `task_id × trial` 在不同 Agent 配置下 verdict 不同，跨 run 命中会在 Tier② 制造「假 0」；比较用 canonical JSON（键排序 + `1e-6`）。
2. **`--task-ids` 语法错**：argparse 为 `nargs="+"`（`src/tau2/cli.py:130-135`），`--task-ids 3,46,67,76,99` 会把整串当成**一个** ID；正确写法是 `--task-ids 3 46 67 76 99`。§8.1 与附录 A 的写法要改，M1-1 用 `--dry-run --json` 钉死。
3. **TSR 估计量未定义**：官方 `is_successful` 按每个 sim 判 0/1、TSR 为 sim 均值（`src/tau2/metrics/agent_metrics.py:129-143`）；3 trials 时 n=150 但有聚类，V2 的 Wilson n=50 只有在「每任务一个伯努利」时成立。建议点估计=sim 均值、CI 用任务级 cluster bootstrap，或声明 Wilson n=50 为保守近似。
4. §4.3 主口径仍写「官方 Reward」：judge 换 GLM-5 后是「官方公式 + 非官方 judge」，主表应改称「reward（按官方公式）」，与 §4.3.1.3 的可比性限制一致。
5. §4.3.1(4) 的敏感性检查「换另一后端判分」与 §3.1「不得混用后端」冲突；需写明这是一次性诊断、单独预算、不进主表。
6. §8.5.1 预注册主比较「建议 A vs D」越过了 §3.1 的链式对照（A↔B/B↔C/C↔D）；主比较应由用户/Chief 定，且 A vs D 不能支撑归因。
7. `official40` 标签不一致：§9 仍写 ARCHIVED-BACKUP，manifest/TASKS 为 `BACKUP-ALTERNATIVE`；§8.1 残留「Smoke 5 若与 Dev 冲突…M0-6 核实」的条件句（已核实，应改定稿）。
8. 变更索引把 `--workers 0`、工具归属、Optimizer 隔离、M0 出口挂到 PC-003/008/009/007，但这些卡里没有对应内容；属实现约束，应移入 DESIGN 或补卡，不在索引里冒充用户批准。
9. **judge 成本目前不可机械算**（§8.5.3 标 ✅）：官方 `get_cost` 只含 agent+user，judge 的 token/usage 未落 `SimulationRun`；须先按 §4.3 在 trace 里补 judge 调用级记账，再把该行改为「自建记账后 ✅」。§8.2 的「Token 预算」同样没有执行点（tau2 无该参数），需写适配层强制点，否则删掉。
10. **§5.1–5.4 的 Bad Case 来源未限定**：只写「由 Baseline 真实 Bad Case 驱动」，未写「只取 Dev/Regression，不得用 Test/Holdout 的失败轨迹」——与决定⑥重复但不完整；§5.5「与 A 组噪声下限分离」也未定义（PC-006 是「配对 CI 下界 >0」）。
11. **§8.2 写「写死」但值仍是占位**：`max_steps`/超时/每 trial seed 列表/价格表单价都留给 M0-1；规则与现状矛盾，M0-1 验收须逐项给出数值并回填，否则「缺一项即不可复核」无法执行。

### 与 PLAN-001 的闭环核对

- 已闭环：B1（三套分母 → §8.1 定版）、B2（三档复算，**仅计划层**）、M1（指标）、M3（工具归属）、M5（5pp）、M6（过程指标）、M7（规模表）、M8（STARTUP_REPORT:28 已改）。
- 未闭环：M2（C 组隔离）→ 本 M1；M4（Agent 注册）→ 本 M2。
- 新开门：judge 机制（B1）、benchmark 模式（M3）、Dev 口径（M4）、目标语句（M5）。
- 注：B2 虽在 V2 关闭，但 committed `docs/EXPERIMENTS.md` 三层① 仍写「复算 reward 与在线逐条比对，差异必须 = 0」，与 V2 §4.4 冲突；M0-5a 未同步前，M1-3 仍不可判定。

### 附录 A（我的判断）

1. **可行**：我独立复算过（见 M0-6 节：test 50 逐条同序、union 114、smoke⊂dev、issue 全在 Dev）。
2. **功效不足成立**：n=18 Wilson 95% 半宽 **20.9pp**（p=.5；不是 23pp），配对 MDE≈29.5pp。可作 tripwire，但「一次」须定义为「一次冻结批次（18 × ≥3 trials），结果只看一次、不得据结果重跑或再调阈值」。
3. **清单可执行**：同意「可机械算 / 依赖 judge / M4 前未测」三分；建议把 `pass_hat_k` 绑 trials≥3 写进 `frozen.json`。
4. **未测**：V2 把它列为 M0-2/M3 前置条件是正确的；M3 前不得当既成事实，也不得写「等价」。
5. **仍不够严**：补上缓存键粒度（含 assertion_index）、DB 规范化、翻转率分母，Tier② 的「0 差异」才算可判定。

### PM 四问直接答复（Reviewer，2026-11-24 19:30）

> 本节把 §208–260 的复核映射到 PM 的四个问题；新增意见已并入上节 MINOR 9–11，不改上文结论。

**① 8 项决定是否忠实落实 / 有无擅自改口径或漏项**

| # | 用户决定 | V2 落点 | 判定 |
|---|---|---|---|
| 1 | Test=retail_50 冻结 + 剩余 64 分 Dev30/Reg16/Holdout18 | §8.1、§12 | 落实；但 Dev 基数与 issue 口径三份文档互斥（M4） |
| 2 | M0 demo ≤¥20；M1 预算未授权 | §12 第 5 条、§8.2 末 | 落实 |
| 3 | Bedrock GLM-5 网关；两套 Runtime 公平性验证 | §3.1/3.2、§6.4、§8.2 | 意图落实；judge 覆盖机制不可执行（B1），§6.4 公平性缺验收证据项 |
| 4 | 5pp 降为方向性，主结论改效应量 + 配对 CI | §5.5 | 落实；「与 A 组噪声下限分离」未定义（与 PC-006「下界 >0」不一致，MINOR 10） |
| 5 | 三层指标 + 三档离线复算 | §4.3/§4.4/§8.5.3 | 框架落实；Tier② 的键与比较规则不足（MINOR 1），judge 成本未建账（MINOR 9） |
| 6 | Test 与失败轨迹不得用于优化 | §7.2、§8.1、§11.13 | 落实；§5.1–5.4 Bad Case 来源未限定 Dev（MINOR 10） |
| 7 | 保留原计划、V2 逐项记录 | git 核对 `DEVELOPMENT_PLAN.md` 未改；变更索引 | 落实 |
| 8 | 实验消耗与团队消耗分账 | §3.2、§8.5.2、§11.11 | 落实；judge 记账未建（MINOR 9） |

- **无擅自降低口径**；但有 3 处新增尚无用户级变更卡：§8.5.1 预注册主比较「A vs D」（MINOR 6）、§4.3.1(4) 换另一后端做敏感性检查（MINOR 5，且与决定③「不得混用后端」冲突）、§一 目标句（M5）。
- **漏项**：PLAN-001 M2/M4 未闭环（本 M1/M2）；§8.2「Token 预算」无执行点（MINOR 9）；§8.2 多处「写死」的值仍是占位（MINOR 11）。

**② 三层指标与三档复算是否可判定（尤其缓存 verdict 差异=0）**

可判定，但**按现文 Tier② 的「0 差异」还不能算证明**：

- **Tier①**：DB 分量 + action_checks 可机械比；须定义 canonical DB 快照（排序键 + `1e-6`），否则会假负。
- **Tier②**：复用缓存 verdict 的方向正确，但 cache key 缺 `assertion_index` 与 **run 作用域**（`run_id`/`trace_sha256`）；比较粒度未定义 canonical JSON。补上后差异=0 才可判定；否则空缓存、跨 run 串味都可能报 0。
- **Tier③**：只报翻转率 + judge 三元组，可判定；分母（assertion 数 vs 任务数）与重评子集须写死。
- 另：trials≥3 时 TSR 的 n=150 有任务内聚类，Wilson n=50 只能当保守近似（MINOR 3）。

**③ 附录 A 五问**

与 §254–260 的结论一致，不重复。补 #4 边界：若两套 Runtime 工具格式不等价，不只是 `tool calls` 不能跨组比，**C vs B 的 TSR 归因也会被污染**；决定③的「不满足即提替代模型方案」仍是 M3 前置门，附录 A 的「只要求报告标注」不能替代该门。

**④ 与 PLAN-001 的 BLOCKER/MAJOR 闭环**

与 §247–252 一致（B1/B2/M1/M3/M5/M6/M7/M8 已闭；M2/M4 未闭）。补两条关闭证据：

- **M2（C 组隔离）**：M3 验收要有负向测试——DSH profile 不带 shell/file 工具，Agent 尝试读 `data/` 必须失败；只有禁令不算闭环。
- **M4（Agent 注册）**：M0-7/DESIGN 给出注册方案 + `tau2 run --dry-run` 证据，并写明 assistant 消息 `content` 与 `tool_calls` 互斥的适配层。

**结论**：PLAN-002 **不通过**（1 BLOCKER / 5 MAJOR / 11 MINOR）。修完 B1 与 M1–M5 后可复审；**B1 关闭前 M0-4 的 judge 字段不得定稿**。M0-6 数据划分不受影响（已另行通过）。

---

## PLAN-003 V2 复审（HEAD `742e46e`，429 行，2026-11-24 19:52）

- 审核对象：`docs/DEVELOPMENT_PLAN_V2.md` @ `742e46e`（429 行）；diff 基线为我上次审的 `243bec1`（407 行），修订提交 `5e4b623`、`8138257`、`742e46e`。方法：逐条核 PM 四点声明 + 回源码复验，未跑付费评测。
- **结论：通过（0 BLOCKER / 0 MAJOR / 8 MINOR）**。B1 已实质关闭，M0-4 的 judge 字段可解冻；M4/M1 的实质内容已落到 V2 与 STARTUP_REPORT，残留为任务卡/章节滞后，按 MINOR 处理。

### 关闭核验（逐条回源码）

**B1 关闭**（V2 §4.3.1，429 行版）：
1. judge 事实已改对：默认 NL-assertion judge = `gpt-5.4-mini-2026-03-17` + `{"reasoning_effort":"low"}`（`src/tau2/config.py:49-50`），并区分了 `01e812d1` 的 `gpt-4.1` 旧值与当前 main 的 agent/user 默认；我实读两版本一致。
2. 「`TAU2_NL_ASSERTIONS_LLM` 不存在」属实：`768f3d8` 全仓 grep `TAU2_NL_ASSERTIONS` 无匹配（不只 `src/tau2`）。
3. 覆盖机制写清：只能 patch 上游 `config.py` 或进程内注入；M0-1 记补丁 diff + sha256；`frozen.json` 记 `is_upstream_default=false`；与 PC-010 的 judge 记账要求衔接。
4. 行号已改 `evaluator_nl_assertions.py:118-121`；实读 `768f3d8` 该文件，`generate` 调用确在 `:118-121`，文件 197 行。

**M4 实质关闭、文本残留**：V2 §8.1（Dev TSR 分母 30 / 失败分析基数 22 / 敏感性表 27）与 PC-012 第 3 条已一致；但 `docs/TASKS.md` M1-4 行末仍写「有效基数 25（剔除 Smoke 5 需声明）」，与同一行的 22/27 自相矛盾（MINOR 1）。

**M3 关闭**：§4.2 已给完整命令模板（冒烟 `--benchmark none` + `--task-ids 3 46 67 76 99`；Test `--benchmark text` 不给 task-ids）、显式 `--user-llm`、`--workers` 两种语义。三条源码断言我逐一复验：`presets.py` 的报错文案一致（"outside the frozen subset; use --benchmark none for custom tasks"）、`run_benchmark` 下 `--workers 0` 被覆盖为 `DEFAULT_BENCHMARK_WORKERS=1`（`src/tau2/config.py:319`、`src/tau2/runner/cli.py:284-296`）、`presets.py:307` 注入 released 的 `gpt-5.5`。残留并发缺口见 MINOR 6。

**M2 关闭**：`docs/TASKS.md` M0-3b ④ 已写「注册入口能在 parser 构造前注册自定义 agent（`--agent enhanced` 不报 invalid choice）」，有可验收标准。

**M1 部分闭环**：`docs/STARTUP_REPORT.md` P0-4 的关闭标准已含「Agent 侧进程级不可读 `data/`，工具白名单入 trace；Optimizer 单独限权，校准集与优化集隔离」；但 V2 §6.4 仍无一条 DSH profile 硬约束，§7.2 的「影响」写成「M4 需要进程级隔离」（应为 M3/整个 C 组，MINOR 7）。

### 仍开放 MINOR（均不阻塞 M0-4 开工，M1-3/M3 前须清）

1. `docs/TASKS.md` M1-4 删除「有效基数 25（剔除 Smoke 5 需声明）」；同一行已写 22/27，保留 25 会让报告中口径再次分叉。
2. `docs/TASKS.md` M0-4 ⑤ 仍写 `frozen.json` 记「温度/judge 版本」，未含 `reasoning_effort`、`is_upstream_default`、patch sha256；M0-1 卡也未列「补丁 diff + sha256」。M0-4 验收前补，否则与 V2 §4.3.1 打架。
3. V2 §4.3.1 的 `config.py:28-29` 应为 **`:30-31`**（实读：28/29 是 `DEFAULT_AGENT_IMPLEMENTATION`/`DEFAULT_USER_IMPLEMENTATION`，模型常量在 30/31）。
4. V2 §8.1 表格 smoke 行仍写 `--task-ids`（`3,46,67,76,99`）的逗号形式；§4.2 模板已正确用空格，两处要统一（argparse `nargs="+"` 不切逗号）。
5. §4.4 Tier② cache key 仍缺 `assertion_index` 与 run 作用域（`run_id`/`trace_sha256`）：每题 1–4 条 nl_assertions，跨 run 复用会在同 `task_id×trial` 上制造「假 0」。M1-3 前补。
6. §4.2 模板未写 `--max-concurrency 1`：默认值是 3（`src/tau2/config.py:9`），`--workers 0` 只锁进程数，`src/tau2/runner/batch.py:1146` 用 `ThreadPoolExecutor(max_workers=config.max_concurrency)` 并发 3 个 sim；V2「工具/DB 进程内共享」的约束并未被 `--workers 0` 锁住。M1-1 冒烟前定：加 `--max-concurrency 1`，或给出 per-task 环境隔离证据。
7. §6.4 补一条 C 组硬约束（DSH profile 只挂 Retail MCP、禁 shell/file 工具），§7.2「影响」的 M4 改为 M3；M3 验收加负向测试（Agent 读 `data/` 必须失败）。
8. 其余措辞项仍在：§4.3/§8.5.1 仍称「官方 Reward」（换 judge 后应为「按官方公式」）；§8.5.1 预注册主比较仍写「建议 A vs D」；变更索引仍把实现约束挂到 PC-003/008/009/007。均不影响开工，M1 报告前收敛。

### 附录 A2 数字

V2 已无 23pp：§7.7 写「约 ±21pp」、§8.5.1 与附录 A 写「±21.0pp」。我 PLAN-002 写的 20.9pp 与 21.0pp 是同一值（p=.5、n=18，Wilson 半宽 20.97pp）的不同舍入，**不需要改**；若要统一，用 21.0pp。

### M0-6 附属变更（不影响本结论）

`8138257` 给 `retail50/smoke.json` 补了 `status:FROZEN`，导致 smoke 的 sha256 从 `6e323bac…` 变为 `ec1fc9aa…`、`build_splits.py` 与 manifest `script_sha256` 变为 `06076c1b…`；**Test/Dev/Regression/Holdout 四个 payload 未变**（test 仍 `f12fcb92…`，我重算 sha256 与 manifest 逐一 MATCH）。`verify_splits.py` 复跑 `ALL CHECKS PASSED`，`disjoint` 行已按我 PLAN-002 的 MINOR 改成条件输出（`disjoint=yes (0 overlapping pairs)`）。

### 放行

- **PLAN-003 通过**：M0-4 解除「B1 前不开工」冻结。开工前只需做 MINOR 2（TASKS M0-4 ⑤ / M0-1 卡各补一行），其余 MINOR 按上表时点清。
- 未测：未跑任何仿真、未调用任何付费 LLM；本结论只基于源码与文档核对。

---

## M0-6 复看（第 5 项与三条 MINOR，2026-11-24 19:58）

- 任务：Evaluator 在 `5204f17`/`243bec1` 后要求复看 M0-6 清单第 5 项（三层复算可判定性）与第 3、4 项。结论：**第 5 项改判通过；M0-6 清单 1–6 项全部通过**。
- 第 5 项（`docs/EXPERIMENTS.md:88-92`，`5204f17`）：① 只复算可机械判定子集（DB 终态断言、`action_checks`、非 LLM 的 `env_assertions`），与在线逐条 diff=0，**明确不在此层复算完整 reward**，`unrecomputable` 单列；② 用首轮 judge verdict 缓存复算**完整官方 reward**（DB × NL_ASSERTION），差异=0；③ judge 重评只报翻转率（分方向）。三档边界已闭合，与我 M0-6 节的意见一致。
- 第 3 项（`data/splits/verify_splits.py:73-104`）：已对 `source.tasks_json_sha256 / split_tasks_json_sha256 / subset_json_sha256` 与 `generator.script_sha256` 做**实算比对**（我实读代码，不是只查字段），集合文件 sha256 也比对；重跑 `ALL CHECKS PASSED`。剩余 1 MINOR：`:129` 对 smoke 仍跳过 payload `status` 检查，而 `smoke.json` 现已有 `status` 字段，补一行即可（不阻塞）。
- 第 4 项：`data/README.md:29`、`data/splits/README.md:64` 已写明 official40 test 40 条中 **18 条**在 retail50 口径下被开发接触（dev 8 / reg 3 / holdout 7）、且 test 含 issue `5`；determinism 措辞已限定为「集合文件逐字节一致；manifest 含 `generated_at` 与绝对路径会变」（`docs/EXPERIMENTS.md:31`、`data/splits/README.md:100`）。
- 未跑仿真、未调付费模型；本复看只基于文档与脚本，另重跑了一次 `verify_splits.py`（本地哈希）以确认 `ALL CHECKS PASSED`。

---

## M0-5a 指标口径（`docs/EXPERIMENTS.md` @ `c0764d6`，2026-11-24）

- 审核对象：`docs/EXPERIMENTS.md` 第 45–181 行（主体来自 `67b5820`；`c0764d6` 只补了 Tier② 缓存键）。方法：逐条对照 `/tmp/tau2probe` @ `768f3d8fe8528b4f32a5096f9ed008ae50f48ead` 的源码与 `data/tau2/domains/retail/tasks.json` 实测；未跑仿真、未调任何付费模型。
- **结论：不通过（0 BLOCKER / 4 MAJOR / 9 MINOR）**。pass^k 主体与剔除规则已对齐官方；4 条 MAJOR 都会让 M0-5b 实现出与官方/已定版 V2 不同的数字，修完可复审。

### 已核实通过项（回源码）

1. `pass_hat_k` 公式、`num_trials<k` 抛 `ValueError`、任务级 groupby、macro 汇总、`excluded_tasks` 不记 0 —— 与 `src/tau2/metrics/agent_metrics.py:113-127`、`:169-191`、`:240-244` 一致。
2. `INFRASTRUCTURE_ERROR` 剔除、`error_trials` 单列 —— `agent_metrics.py:129-170`（`get_metrics_df`）、`:213-222`；官方 `AgentMetrics.infra_error_count` 即此计数。
3. Retail 事实：114 条，`reward_basis` 112 条 `[DB, NL_ASSERTION]`、2 条 `[DB]`；`communicate_checks` 0 条、`env_assertions` 0 条、`nl_assertions` 非空 40 条。因此「不单列 DB、不报 COMMUNICATE」与实测一致。
4. NL_ASSERTION 是 AND 二值（`evaluator_nl_assertions.py:44-49`），`avg_reward` 是轨迹均值（`agent_metrics.py:239`），百分位线性插值。
5. judge 类指标「M4 前未测」+ 人工标注 κ≥0.6 门槛：边界合理，且明确禁止用临时 LLM 判分冒充。
6. Tier② 缓存键（`:119`）已含 `assertion_index`/`trace_sha256`/judge 三元组/prompt_sha256，与 M0-4 ⑩ 对齐。

### MAJOR

- **M1 TSR 的估计量没定死，且与 `pass^1` 不再同值**。`:53` 写「TSR = 成功轨迹数 / 有效轨迹数」（pooled），`:66` 写「k=1 与 TSR 同值」。官方 `compute_metrics` 不做 pooled TSR：`pass^1` 是**按任务算 `success_count/num_trials`、再对在场任务取算术平均**（`agent_metrics.py:240-244` + `:169-191`）；一旦某任务 infra error 被剔、各任务有效 trials 不等，pooled 与 macro 不同（V2 §8.5.1 的 Wilson n=50 也隐含按任务）。另外「至少成功 1 次」是 pass@k 语义，不是 pass^k。→ 定版为：TSR ≡ 官方 `pass_hat_1`（任务 macro）；pooled 值如要报只能作附注；删掉「同值」的绝对表述，改为「各任务有效 trials 全相等时与 pooled 相同」。
- **M2 Token/Cost 的「数据来源字段」写错，照抄会把成本报成 0**。`:89` 写 `SimulationRun.agent_usage`、`:91` 写 `agent_cost/user_cost`：`agent_usage` 只在音频全双工 run 赋值（`full_duplex_orchestrator.py:644`；字段注释 `simulation.py:1123-1127` 明写「audio-native」），文本 run 为 `None`；更危险的是网关模型（`zai.glm-5`）不在 LiteLLM 价目表时 `get_response_cost` 捕获异常后 `return 0.0`（`llm_utils.py:126-159`），而 `get_cost` 会把 0.0 当有效成本（`llm_utils.py:778-805`），于是 `agent_cost=0.0` 被静默计入。→ 来源改为「逐条 `message.usage` 的 token 数（与 `get_token_usage` 同口径，`llm_utils.py:807-820`）+ 自建价格表 `price_table_version`」，并写明：未知模型成本记 `null`/N/A，禁止 0；`agent_cost/user_cost` 只作交叉校验。
- **M3 单比例 CI 与已定版 V2 冲突，且两个区间数字标错方法**。`:153` 要求「每个比例值都必须配任务级配对 Bootstrap」：单臂（Test 单配置、Smoke/Dev 单组）没有配对对象，执行时只能自己配自己（CI=0）或退回独立重采样，两者都不对；V2 §8.5.1（333-341 行）定的是**单比例 Wilson 95%，配对 Bootstrap 只用于 Δ**。同时 `:78` 的「±13.9pp（Wilson）」实为正态近似（n=50、p=.5，Wilson=**13.36pp**，V2 写 13.4）；`:235` 的「n=18 ±23pp（Wilson）」也错，Wilson=**20.97pp**（V2 写 21.0，且 V2 已无 23）。→ 表格区分「单臂：Wilson」与「配对 Δ：Bootstrap 10k/seed/percentile」，并把两处数字改 13.4 / 21.0。
- **M4 ① 确定性层对 Retail 实际只剩 DB，且没说清「怎么复算 DB」**。零售 114 条 `action_checks`、`env_assertions` 全为空（实测 0），`:113` 列的「动作检查/非 LLM env_assertions」是空集；更关键的是 DB 分量不能读回 `reward_info.db_check` 当复算结果。官方 `EnvironmentEvaluator` 先用 `task.evaluation_criteria.actions`（金标 actions，不是 `action_checks`）执行出 gold env，再 `set_state(..., message_history=full_trajectory, strict=strict_replay)` 重放预测 env，最后比 `get_db_hash/get_user_db_hash`（`evaluator_env.py:52-53`、`:83-123`）；直接读回 `db_check` 就是自证。→ 写明：① 的输入 = trace `message` 记录（含 `tool_calls.arguments`、tool 回执、`execution_status`）+ `task.initial_state` + 冻结 env 代码 + trace `db_snapshot`；算法 = 重建 env → 重放 → 比 `db_sha256`；`strict_replay` 取值与理由必须写。M0-4 DESIGN §5 已落 `message`/`db_snapshot`，只差本文写清算法。

### MINOR（不阻塞复审，M1 报告前清）

1. `:137-146` 模板与 V2 §8.3 不一致：缺 `avg turns`、judge 翻转率、Regression 16 / Holdout 18 行；表头未要求 judge 三元组摘要，而 TSR 的 40/114 条依赖 NL judge。
2. `:146`「冻结 refs」缺 `frozen.json` sha256 / agent 模型与参数 / 每任务 trials，达不到它自称的「缺一不可复现」。
3. `:168` judge 字段列 `temperature/top_p/max_tokens`，但上游默认 judge 用 `{"reasoning_effort":"low"}` 且无 temperature（`config.py:49-50`）；TASKS M0-4 ⑤ 已写「temperature 或 reasoning_effort」，本文应同步加 `reasoning_effort`、删掉必填 temperature 的暗示。
4. `:88` Tool Execution Success 需把 `execution_status="rejected"`（终止工具捆绑调用被拒，`orchestrator.py:905`、`message.py:582-584`）单列，不能混入「执行失败」。
5. `:90`「n=50 时 P95 落在第 48/49 位」算错：`numpy.percentile` linear 的 index=0.95×49=46.55，插值在**第 47/48 位**（相邻两个次序统计量）；不影响「n≥100 才报 P95」的结论。
6. `:127`「指标必须可从 `trace.jsonl` 离线复算」过强：TSR/NL 依赖缓存 verdict（②）与 judge 版本，单靠 trace 不够；改为「trace + 缓存 verdict + 冻结 judge 元数据」。
7. `:90`「judge 时延单列」没有来源：`SimulationRun.duration` 在对话结束时即固定（`orchestrator.py:809/828`），评估在其后（`runner/simulation.py:142-153`），不含 judge；agent/user 侧可用 `message.generation_time_seconds`，judge 侧须 M0-4 插桩。
8. `:55`/`:120` 把 `temperature` 当 judge 必填，与真实调用参数不符（同第 3 条，可合并修）。
9. `docs/TASKS.md:44` M0-5a 验收 ② 仍要求「Communication 按是否非空分层给分母」，与同一行 ⑤「不报 COMMUNICATE」及本文 `:58` 冲突（owner=PM）；不改则任务无法按验收表判通过。

### 建议改动（按序）

1. 先改 M1/M3：TSR 定成 `pass_hat_1` macro，CI 表分「单臂 Wilson / 配对 Δ Bootstrap」，13.4 与 21.0 两个数字改对。
2. 再改 M2：Token/Cost 来源字段与 `null`/0 规则（直接决定成本表真假）。
3. 再改 M4：把 ① 的复算算法与输入写死（金标 `actions` ≠ `action_checks`，禁读回 `db_check`）。
4. MINOR 1/2/3/4/6/7 可一次性收；MINOR 9 转 PM 改 TASKS 验收文本。

### 不确定项

- `:153` 的「每个比例值配配对 Bootstrap」是否本意只指 Δ（则属措辞）；我按字面判 MAJOR。若澄清为「单臂 Wilson、Δ 才 bootstrap」，此条降 MINOR。
- 官方没有名为 TSR 的字段，只有 `is_successful`/`pass_hat_1`；名字是否保留由 Evaluator/PM 定，但估计量必须是 macro。
- ① 的 `strict_replay` 在「冻结 commit + 旧 trace 重评」时官方默认 `True`（`evaluator_env.py:41-43` 注释建议历史重评改 `False`）；本实验 pin commit 后是否足够，待 M1-3 实跑验证。
- κ 的样本量按「轨迹数 ≥30」还是「每个指标待判条目 ≥30」：`:101` 两种读法都通，建议按后者，否则稀有违规的 κ 不稳。

- 复核命令：`git log -1 -- docs/EXPERIMENTS.md`（c0764d6）；上游源码核对均为 `grep -n`/`sed -n`，见各条 `file:line`；未跑仿真、未调付费模型。

---

## M0-1 + M0-3a 审核（2026-11-24 19:22，commit `3d29547`/`c55b4ef`）

- 审核对象：`docs/M0-UPSTREAM.md`（工作区 555 行；HEAD `c55b4ef` 版 523 行）、`configs/patches/0001-judge-glm5.patch`、`upstream/tau2-bench` @ `768f3d8`。结论：**通过（M0-1 ①–⑥、M0-3a ①–③ 均满足）**；2 条 MAJOR 需在把 M0-1 标 DONE 前修掉，均不阻塞 M0-3b 开工。
- **独立复算（未采信文档）**：
  - `git log -1` = `768f3d8fe8528b4f32a5096f9ed008ae50f48ead 2026-11-20 23:12:57 -0800`，与 §1.1 逐字一致；clone 工作树干净。
  - 三份 sha256 全部重算命中：tasks `8e03ebce…`、split `ed0580ec…`、retail_50 `dc7490f0…`；114 / {train 74,test 40,base 114} / 50；`retail_50∩test=22`、`∩train=28`。
  - §2.4 文件字节数逐项相等（tasks 345,982；db 2,811,616；policy 6,699/136 行；issue 4/5/7 5,257,159 / 13,002,644 / 8,043,615）；`initial_state` 114 条全 null；actions 112 / communicate 36 / nl_assertions 40；`reward_basis` 分布 `{('DB','NL_ASSERTION'):112, ('DB',):2}` ✓。
  - §3 抽查 12 处 `file:line` 全部命中：`llm_agent.py:54/115`、`cli.py:79-83`、`orchestrator.py:364/274/168`、`environment.py:41`、`evaluator.py:89`、`agent_metrics.py:113`、`registry.py:112`、`simulation.py:20`、`batch.py:1010`。
  - §4 抽查 A4/A5/A6/A7/A9 全部属实（`environment.py:25` 抛 solo ValueError；`:29` `db.model_copy(deep=True)`；help 文案 `data/simulations/<save_to>/results.json`；custom 默认 workers=0）。
  - judge patch：sha256 `9838658d…` 实测一致；在干净 `768f3d8` 上 `git apply --check` **exit 0**；目标 `config.py:49-50` 属实（默认 `gpt-5.4-mini-2026-03-17` + `{"reasoning_effort":"low"}`）；`evaluator_nl_assertions.py:118` 确为 `generate(model=DEFAULT_LLM_NL_ASSERTIONS, ...)` 的模块常量调用，无 CLI 开关；`is_upstream_default=false` 依据成立。**全程零模型调用**同此口径，judge 真实行为未验，留 M1-1。
  - M0-3a：§1.2 的 help 原始输出确为 **300 行**且 `md5(第 76–375 行内容) = 8103379d6f429bba737f6c3ae35d582b`，与文档声明逐字节可复算（`/tmp/help_canonical.txt` 已被 19:13 的重跑覆盖，md5 变为 `7d79a13b…`，但入库块自身可验，不影响结论）。`.venv` 离线可用：`tau2 2.0.0 | litellm 1.81.11 | pandas 2.3.3 | pydantic 2.13.5`；我复跑 `--dry-run`（`--offline`）**exit 0**，输出与 §1.3.1 一致（`workers=0`、`max_concurrency=3`、`seed=300`、`num_trials=1`、communicate judge `gpt-5.5`），且未创建 `data/simulations/`、upstream `git status` 仍空。
- **MAJOR-1｜`--num-tasks` 的事实写错，且被当成禁用理由**：§1.3 注与 §4 A2 称其为「随机取样不可复现」。源码是确定性**前 N 条**：`src/tau2/runner/helpers.py:97` `tasks = tasks[:num_tasks]`；released 路径 `src/tau2/runner/presets.py:297-298` `selected_ids = selected_ids[: template.num_tasks]`。实测 custom `--benchmark none --num-tasks 5` → `tasks[:5] = 0,1,2,3,4`（dev 0/2/3/4、regression 1、smoke 3），**可复现且不落 Test**。因此 `data/README.md:39` 与 `docs/EXPERIMENTS.md:28`「用 `--num-tasks` 会静默落到 Test」只在 `--benchmark text`（retail_50 前 5 条 = 6,8,11,13,14）成立。禁用规则本身不变（显式 id 更可控），但**理由必须改成「确定性前 N 条 + 跨模式落点不同」**，否则以后会有人按错误理由排查。M0-UPSTREAM 归 Dev 改；后两份文档请 Dev 转 Evaluator 同步。
- **MAJOR-2｜§1.3.1 的 dry-run 证据只在工作区，未提交**：`git diff docs/M0-UPSTREAM.md` 有 32 行新增（`--dry-run` 零成本编排验证），HEAD `c55b4ef` 不含。M0-8 要求证据仓库内可查，按 `feat(M0-1): …` 补一次提交即可。我已在工作区复跑通过，内容可信。
- MINOR：① `environment.py:25-26` 应为 `:25`（raise 在 25，26 已是 `if db is None`）；② §1.2 `uv sync` 的 “Resolved/Checked” 仅有文本摘录、无 raw 日志文件，离线无法复算（可接受，.venv 与 help 已可复跑）；③ A2 指向「PC-007 已记录」，但 PC-007 正文并无 `--num-tasks` 论述，实际依据在 data/README 与 EXPERIMENTS，指针需改。
- 未测：未复跑 `uv sync`（需网络/镜像）；未调用任何模型；judge 真实调用与 GLM-5 网关连通性留 M1-1 / M0-2。复现命令：`git -C upstream/tau2-bench log -1`、三份 sha256、`git apply --check ../../configs/patches/0001-judge-glm5.patch`、`uv run --offline tau2 run --domain retail --task-ids 3 46 67 76 99 --dry-run`。
- **状态：本节为快照，不作定稿结论**。Chief 2026-11-24 19:1x 指示 M0-1 先别审、等 `docs/M0-UPSTREAM.md` 定稿且 `file:line` 不再变动后再复审；本节对应工作区 555 行快照 + `c55b4ef`，定稿后需重跑 §3 抽样与 sha256 复核。

---

## PLAN-004 V2 复审（2026-11-24 19:30，HEAD `d2d2024`，451 行）

- 审核对象：`docs/DEVELOPMENT_PLAN_V2.md` @ `d2d2024`（自 PLAN-003 的 `742e46e` 起含 `974c9f8`/`0c9fa56`/`d2d2024` 三次修订），连带 `docs/TASKS.md`、`docs/PLAN_CHANGES.md`。结论：**通过（0 BLOCKER / 1 MAJOR / 2 MINOR）**，MAJOR 须在 M1-2 规模报批前修正，不阻塞 M0。
- 已核对并确认改对：§4.2 命令模板补 `--language en --seed 20261124 --workers 0`；§4.4 档② cache key 加 `assertion_index`+`run_id`/`trace_sha256`，档③翻转率分母按 assertion；§6.4/§7.2 补 DSH profile 硬约束与「M3 需要」更正；§4.3 latency 补「n<100 写样本不足」；§8.2 新增「上游默认 → 本实验取值」12 行表；TASKS M1-4 残留「基数 25」已删（改 22/27）、M0-4 ⑩⑪ 写清 run 级 `trace_sha256` 与断言级 `assertion_index`、M3 隔离行含负向测试。§8.2 的 `seed 300`、`max_steps config.py:4`、`max_errors :5`、`max_concurrency :9`、`communicate judge gpt-5.5+low`、`review_model claude-opus-4-5` 逐项对源码/`--dry-run` 输出核对属实。
- **MAJOR-1｜§4.2:105 的规模数字错了 2 倍**：「`--benchmark text` 不给 domain/language 会展开成 **9 语言 × 3 domain = 450 个槽位**」。实测（`uv run --offline tau2 run --benchmark text --dry-run --json`，exit 0）首行为：`text-v1: en, es, pt, hi, zh, ko × airline, retail, telecom; **900 calls**`；`data/tau2/benchmarks/text.json` 的 `cells` = **18**（6 语言 × 3 domain），`src/tau2/runner/presets.py:62-64`「None selects all released languages」。即 900 槽位、6 语言，不是 450、9 语言。命令模板本身已显式 `--domain retail --language en`，跑起来仍是 50 条；但这句会被用于规模/成本估算（2× 低估），M1-2 报批前必须改。
- **MINOR-1**：§4.3:138 仍写「`gpt-4.1-2025-04-14` 是 agent/user 默认（`config.py:28-29`）」——那是 `DEFAULT_AGENT_IMPLEMENTATION`/`DEFAULT_USER_IMPLEMENTATION`；`DEFAULT_LLM_AGENT`/`DEFAULT_LLM_USER` 在 **`:30-31`**（PLAN-003 MINOR 3 未修）。
- **MINOR-2**：§8.1:250 写划分「唯一提交 `bc3134d`」，但 `8138257` 后改了 `smoke.json`（补 `status`）与 manifest 的 `script_sha256`（`06076c1b…`）；建议改成「创建于 bc3134d，smoke status 由 8138257 补」。
- 关于 Chief 的「NL judge 默认值等 Dev 补行号」：**不必等**。§8.2 表与 §4.3.1 引的 `config.py:49-50`（`DEFAULT_LLM_NL_ASSERTIONS = "gpt-5.4-mini-2026-03-17"`、`ARGS = {"reasoning_effort": "low"}`）我在 `768f3d8` 上逐行核对正确，可先定稿；只需修上面 MINOR-1 的 :28-29。
- 未测：未跑任何模型调用；规模数字用官方 `--dry-run` 得到，属静态编排，非计费实测。
- **闭环确认（2026-11-24 19:17，commit `1e2267a`）**：三处修好，逐条复核通过——① `:105` 已改「6 语言（en/es/pt/hi/zh/ko）× 3 domain = 18 个 cell、900 个槽位」，全文再无「450」「9 语言」残留；② `:138` 已改 `config.py:30-31` 并注明 28/29 是 IMPLEMENTATION；③ `:250` 已改「创建于 `bc3134d`，`smoke.json` 的 status 由 `8138257` 补」，我重算 `smoke.json` sha256 = `ec1fc9aa25f4b5af2b02c9fa6724c2d86893e0469e5b3d7612e5b7c04eb53ea1`，与文中 `ec1fc9aa…` 一致。**PLAN-004 的 1 MAJOR / 2 MINOR 全部关闭，V2 @ `1e2267a` 定稿通过。**

---

## M0-5a 复审（`053183f`，2026-11-24）

- 审核对象：`docs/EXPERIMENTS.md` @ `053183f`（仅该文件 +10/−8；另 `8d0f9e0` 由 PM 改 `docs/TASKS.md:44` 验收②）。方法：`git show 053183f -- docs/EXPERIMENTS.md` 逐 hunk 核，再回 `/tmp/tau2probe` @ `768f3d8` 源码复验。
- **结论：通过（0 BLOCKER / 0 MAJOR / 2 MINOR）**。上一轮 4 条 MAJOR 全部实质关闭；残留 2 条为历史附录数字与一条统计近似表述，不阻塞 M0-5b 开工，但 MINOR 1 应在 M0-5a 置 DONE 前改掉。**两条 MINOR 已由 `f687764` 关闭（见本节末尾补充），最终 0/0/0。**

### MAJOR 关闭核验

1. **M1（TSR 估计量）关闭**：`:52` 改为「TSR ≡ 官方 `pass_hat_1`（任务 macro）：逐任务 `success_count/num_trials` 再对在场任务取算术平均（`agent_metrics.py:240-244`），不是 pooled；pooled 仅附注，仅当各任务有效 trials 全相等时相同」；`:71` 的 k=1 也改成同一表述，不再说「与 TSR 同值」。与源码一致。
2. **M2（Token/Cost 来源）关闭**：`:102` Token 来源改为逐条 `message.usage`（`llm_utils.py:807-820`），并写明 `agent_usage` 仅音频全双工有（`full_duplex_orchestrator.py:644`、`simulation.py:1123-1127`）；`:104` Cost 改为「token × 自建价格表 `price_table_version`」，写明 `get_response_cost` 对未知模型 `return 0.0`（`llm_utils.py:126-159`）、`get_cost` 会当真（`llm_utils.py:778-805`），`agent_cost/user_cost` 降为交叉校验、未知模型记 `null`/N/A、禁写 0、`successes=0` 记 N/A、Bootstrap 分子分母同算。三点均与源码相符。
3. **M3（CI 口径）关闭（主文）**：`:88`、`:168` 已拆「单臂 = Wilson（13.4，非正态近似）」与「Δ = 任务级配对 Bootstrap（10k、seed=20261124、percentile 2.5/97.5）」，并明确「单臂无配对对象、禁止自配对自举（CI 会退化为 0）」；预注册主比较 A vs D 已写。与 V2 §8.5.1 一致。**但附录 Q2 仍有一个 23pp，见 MINOR 1。**
4. **M4（① 确定性层）关闭**：`:126` 写明 Retail 实测 `action_checks`/`env_assertions` 均为 0、本层只剩 DB；算法按官方 `EnvironmentEvaluator`：金标 `evaluation_criteria.actions` 回放 gold env → `set_state(message_history=完整轨迹, strict=strict_replay)` 重放预测 env → 比 `get_db_hash`/`get_user_db_hash`（`evaluator_env.py:52-53`、`:83-123`）；明确「禁止直接读回 `reward_info.db_check` 当复算结果」，`strict_replay` 记 `TBD(M1-3)`。输入清单已补 message 记录（含 `tool_calls.arguments`/回执/`execution_status`）+ `task.initial_state` + `db_snapshot` + 冻结 env 代码。

### MINOR

1. `:250`（V2 审核附录 Q2，历史节）仍写「±23pp（Wilson，p≈0.5）」；正确 Wilson 半宽是 **20.97pp**（V2 §8.5.1 与本文 `:88` 已写 21.0）。Evaluator 在群里称「两个数改对」，实际只改了 §统计那处、漏了这处；同一文件出现 13.4/21.0 与 23 两个口径，审计时会误读。→ 改 ±21.0pp，或标注「当时口误，已由 §8.5.1 订正」。
2. `:168` 把「单臂 `pass^k`」也归入 Wilson：`pass^k` 是各任务 `C(s,k)/C(n,k)` 的 macro，不是「任务中成功的比例」，Wilson 的 Bernoulli 假设不成立，只能当近似；建议标「近似，区间仅供量级参考」，或对单臂 `pass^k` 用任务级（非配对）bootstrap。TSR 因是任务成功率 macro（每任务 3 trials），Wilson(n=50) 偏保守、可接受。

### 验收对应（`docs/TASKS.md:44`，`8d0f9e0`）

- PM 已把验收② 改为「不报 Communication，只记录 `communicate_checks` 为 null 的条数」，与我上一轮 MINOR 9 一致，该项关闭。
- ①–⑥ 现均可核对：指标字段/分母/gate 齐全、DB+NL、无 COMMUNICATE、TSR 剔 infra error 且单列、pass^k 用官方、过程指标分「M1 可算 / M4 前未测」。**M0-5a 可置 DONE**（MINOR 1 建议同批改；MINOR 2 最迟 M0-5b 实现前定）。

### 不确定项

- MINOR 2 的两种做法会改变 `pass^k` 的 CI 宽度（Wilson 近似 vs 任务级非配对 bootstrap）；建议 M0-5b 实现前选定并写进表注，避免 M1 报告临时换口径。
- 未跑仿真、未调付费模型；本轮只复算 Wilson 与读源码/文档。

### 复审补充（`f687764`，2026-11-24）

- `git show f687764 -- docs/EXPERIMENTS.md`：仅该文件 +4/−3，两条 MINOR 均关闭，无新增问题。
- **MINOR 1 关闭**：`:251`（原 `:250`）Q2 改为「±21.0pp（Wilson，p≈0.5；20.97 取一位小数。此前本文附录曾误写 ±23pp，已订正，以 21.0 为准）」。`grep` 全文再无 `23pp`、`13.9` 残留，13.4/21.0 单一口径。
- **MINOR 2 关闭**：`:88-89` 明确 k=1（`pass_hat_1` 每任务 0/1、trials=1 时）Wilson 有效；**k≥2 单臂 `pass^k` 主区间改为任务级非配对 Bootstrap**（按 `task_id` 有放回重采样、重算 macro、10k、`seed=20261124`、percentile 2.5/97.5），Wilson 只可标「近似」；`:169` 报告模板同步成「CI 分三类、不得混用」，配对 bootstrap 只用于 Δ。与 V2 §8.5.1 不冲突（V2 管 Δ，本文管单臂），口径已在 M0-5b 实现前定死。
- 最终结论：**通过（0 BLOCKER / 0 MAJOR / 0 MINOR），M0-5a 可置 DONE**。未跑仿真、未调付费模型。

---

## PLAN-004 补充（独立复核 `1e2267a`，2026-11-24）

> 本节不推翻 PLAN-004 的「通过」结论；只补它未覆盖的 1 条成本口径与 2 处文档口径。未跑模型调用，只做 `--dry-run` 与源码核对。

### 已复核关闭（PLAN-004 的 1 MAJOR / 2 MINOR）

- `:105` 现为「6 语言（en/es/pt/hi/zh/ko）× 3 domain = **18 个 cell、900 个槽位**」；我自跑 `tau2 run --benchmark text --dry-run` 首行确认 `900 calls, 1 trial(s), 1 worker(s)`，`tau2 languages list` = 6 个语言，全文无「450 / 9 语言」残留。
- `:138` 已改 `config.py:30-31`（`DEFAULT_LLM_AGENT`/`DEFAULT_LLM_USER`），并注明 28-29 是 IMPLEMENTATION 常量。
- `:250` 已记「划分创建于 `bc3134d`，`smoke.json` status 由 `8138257` 补」，smoke sha256 `ec1fc9aa…` 重算一致。

### MINOR（新发现，不阻塞）

1. **`§8.2:273` 的 communicate judge 成本写错。** 表内写「仍会加载，成本计入但不计入 reward」；源码 `src/tau2/evaluator/evaluator.py:216-222` 只有 `RewardType.COMMUNICATE ∈ reward_basis` 才调用 `CommEvaluator.calculate_reward`。Retail 114 条全是 `(DB, NL_ASSERTION)`（112）与 `(DB)`（2），**一次也不会调用** → `communicate_checks=null`、token/cost=0。应改为「不调用，成本 0；`gpt-5.5` 仅作上游默认配置记录」。影响：成本表会等一个不存在的 judge 事件，与 trace 的 judge 调用级记账对不上。
2. **`docs/QA.md` 有两个 `## Q10`**：`:78`「Reviewer 对 data/splits 与 EXPERIMENTS 的遗留项」、`:99`「模型后端与公平对照」；交叉引用会指错。建议前者改 Q13（或并入 Q4 附录）并在引用处同步。
3. **`§8.1:248` 的 task-ids 仍用逗号** `3,46,67,76,99`，与 `§4.2` 的空格语法（`--task-ids 3 46 67 76 99`，argparse `nargs="+"`）冲突；照抄会把整串当**一个** task ID。建议统一成空格，或写明「逗号写法不可用于 CLI」。
4. **`§4.3.1` 规则 4「换另一后端判分」与 PC-008「不得混用后端」的边界未写**：应限定为独立诊断、不进主结果、单独预算报批。
5. **`§8.5.1:341` 主比较「建议 A vs D」与 `§3.1` 的 A↔B/B↔C/C↔D 链式归因不一致**：A vs D 只是总效应，不能替代归因比较；建议预注册三个链式比较 + Holm，或注明 A vs D 仅作总效应。

**结论：通过（0 BLOCKER / 0 MAJOR / 5 MINOR）。** 上述 5 条不阻塞 M0-4，建议随 M1-2 规模报批前一并修；第 1 条涉及成本口径，M0-4 trace schema 实现前最好先定。

---

## M0-1 + M0-3a/3b 复核（2026-11-24 19:22，HEAD `f3c8574`）

- 审核对象：commit `3d29547`/`c55b4ef`/`5a9cc81`/`e5483da`；`docs/M0-UPSTREAM.md`（619 行）、`configs/patches/0001-judge-glm5.patch`、`scripts/{check_upstream,run_tau2}.py`、`src/retail_lab/{upstream,artifacts,agents}`、`tests/test_entrypoint.py`、`pyproject.toml`/`uv.lock`/`.env.example`。本节取代此前标注为「快照」的 M0-1 节。
- **结论：M0-1 通过；M0-3a 通过；M0-3b 不通过（1 BLOCKER / 2 MAJOR / 6 MINOR）。**

### 一、独立复现且成立的项

1. **`--num-tasks` 映射**（零模型调用，直接调 `_load_run_tasks`）：
   - `{}` → `['0','1','2','3','4']`；`language=en` → 同左；`language=zh` → `['6_zh_identity','8_zh_identity','11_zh_identity','13_zh_identity','14_zh_identity']`；`language=hi` → 同构 `_hi_identity`。
   - benchmark text 路径：`tau2 run --benchmark text --domain retail --language en --num-tasks 5 --dry-run --json` → `selection.cells[0].canonical_task_ids=['6','8','11','13','14']`，`frame.cells` 共 18。
   - 与 `docs/M0-UPSTREAM.md:390-413` 四种命令形态的表逐格一致；`helpers.py:97`、`presets.py:302` 行号实读正确。
2. **judge patch**：`sha256sum configs/patches/0001-judge-glm5.patch` = `9838658deaa4670307a9f714b35c72a315021712e15497dadd088b8b9219e48f`（与文档一致）；在 `upstream/tau2-bench` 上 `git apply --check` exit 0；锁定 commit 的 `src/tau2/config.py:49-50` 确为 `gpt-5.4-mini-2026-03-17` + `reasoning_effort=low`；patch 只含 `api_base`、不含凭据。
3. **门禁本体有效**：`check_upstream.py` 干净树 exit 0；人为放一个未跟踪文件 → exit **2** 并打印 `?? .reviewer_dirty_probe`；在 worktree 里提交一个假 commit（`68f77e43`）→ `ensure_locked` 报「上游 commit 不符：期望 768f3d8…」。即 HEAD 漂移与脏树都会拒跑。
4. **注册入口**：`scripts/run_tau2.py run --domain retail --language en --task-ids 3 46 67 76 99 --agent enhanced --dry-run` exit 0；同一命令直调 `tau2 run` 报 `invalid choice: 'enhanced'`——证明 choices 在 parser 构造时固化，包装入口确有必要且生效。`pytest -q` → 6 passed。
5. **M0-3a 证据可复算**：从文档 §1.2 内嵌块重算 300 行 help 的 md5 = `8103379d6f429bba737f6c3ae35d582b`，与文中一致。
6. **落盘路径解析**（`_run_save_paths` 实测）：custom → `data/simulations/<save_to>/results.json`；text → `data/simulations/<save_to>/en-retail/results.json`。因此 `collect_new_runs(run_name=save_to)` 按顶层目录名回拷在两种模式下都指向正确位置（text 模式拷贝出的树是 `<save_to>/en-retail/…`）。

### 二、BLOCKER

**B1｜锁定门禁与 judge patch 互斥，M1 无法用 GLM-5 judge 启动。**
- `ensure_locked()` 要求 `git status --porcelain` 为空；judge 模型是模块常量，唯一改法是文件 patch。实测：在 `768f3d8` 的 worktree 上 apply `0001-judge-glm5.patch` 后调用 `ensure_locked()` →
  `REFUSED: 上游工作树不干净，实验证据不可信（judge patch 需登记在 configs/patches/ 并由 M0-4 记 sha256）`
- 也就是说：**登记 patch、记 sha256 之后仍然拒跑**——错误文案承诺的「登记即可」没有实现。M1 按 PC-008 必须换 judge，等于核心实验无法启动，或只能偷偷 `git checkout --` 撤销 patch（与冻结口径冲突）。
- 建议二选一：① 脏树放行条件 = `git diff` 的 patch sha256 等于登记值且 untracked 为空；② 不碰文件，在 `run_tau2.py` 进程内覆盖 `tau2.config.DEFAULT_LLM_NL_ASSERTIONS`/`_ARGS`，保持上游树干净，`frozen.json` 记实际生效值。②更省事，但需 M0-4 的 trace 记录实际 judge 来源。

### 三、MAJOR

**M1｜M0-3b ⑥「验证一次真实路径」未完成，不能记为已验证。** 仓库无 `experiments/`（`git ls-files experiments` 为空），唯一证据是 `test_collect_new_runs_copies_only_new` 的 `tmp_path` 合成目录与 `_run_save_paths` 静态解析。TASKS ⑥ 原文要求「并验证一次真实路径；否则 M1 无仓库内证据」。零付费纪律下未跑真实 run 可以接受，但结论只能是「机制通过、真实路径未验证」；须在 M1-1 首个冒烟后落盘 `experiments/<run>/…` 并补 text 模式的 `en-retail/` 嵌套观察，再关 ⑥。

**M2｜门禁两个核心失败分支无测试。** `tests/test_entrypoint.py:test_upstream_check_rejects_wrong_commit` 只覆盖「目录不存在」；commit 漂移、脏树均无回归测试（手工能拦，但没有测试保护，且若按 B1 改豁免逻辑更需要测试）。建议加两个 tmp git repo 用例：错误 commit → 拒；未跟踪文件 → 拒；登记的 patch 已打（若采纳方案①）→ 放行。

### 四、MINOR

1. `run_tau2._save_to_from_argv` 还识别 `--output`，但 `tau2 run` 无此参数（死代码，易误导）。
2. `run_tau2` 对 `UpstreamLockError` 不打印友好提示而是抛 traceback（exit 1）；`tau2_main()` 若内部吞错正常返回，wrapper 恒定 `return 0`。
3. `.env.example` 列了 `TAU2_DATA_DIR`，但入口无条件覆盖它；注释应写明「本入口忽略该键」或干脆移除。
4. `collect_new_runs` 在 `run_name` 命中旧目录时 `dirs_exist_ok=True` 覆盖，可能把上一次残留混进新证据；建议先清空目标目录或按 mtime 过滤。
5. `experiments/` 的入库策略未定（只忽略了 `experiments/**/raw/`）；大 trace 可能被误提交，建议与 trace 策略一起在 M0-4 定。
6. patch 把 `api_base` 硬编码为 `http://127.0.0.1:8787/v1`；网关端口一变就得改 patch → 新 sha。建议入口侧注入或文档固定端口约定。

- 未测：任何模型/judge 真实调用；未消耗实验预算。复现命令：`uv run python scripts/check_upstream.py`、`sha256sum configs/patches/0001-judge-glm5.patch`、`git apply --check`、`_load_run_tasks` 片段、`_run_save_paths` 片段（见本节正文）。

---

## M0-4 Trace Schema 设计稿审核（2026-11-24 19:25，worktree `feat/M0-4`，基线 `e5483da`，HEAD `f3c8574`）

- 审核对象：`docs/DESIGN.md` §5.1–5.11（工作区未提交，+319 行）、`docs/TASKS.md` M0-4 ①–⑫、`docs/EXPERIMENTS.md` 三层复算、`upstream/tau2-bench` @ `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`。`git status` 确认 `src/**`、`tests/**`、`configs/**` 未动（Dev 尚未开始实现）。
- **结论：不通过（0 BLOCKER / 3 MAJOR / 10 MINOR）。** schema 骨架、8 种 record、`trace_sha256` 与 `assertion_index` 的位置都符合 M0-4 ⑩⑪，但 3 条 MAJOR 会让实现按现稿写出来就是错的，须先在 DESIGN.md 定死再写代码；改完我只复核这 3 条 + 相关 MINOR，不重审全文。
- 零模型调用、零付费；未实现 `validate_trace`，故未跑正反例。

### 一、直接回答 Dev 的三个问题

1. **`usage` 三键够不够（M0-4 ⑥）**：结构够，但映射要写清。上游 `get_response_usage` 只返回 `{completion_tokens, prompt_tokens}`（`src/tau2/utils/llm_utils.py:161-169`），**`cached_input_tokens` 永远为 null**，除非从 `message.raw_data["usage"]`（`llm_utils.py:752-760`）的 `prompt_tokens_details.cached_tokens` 派生。成本来源另见 MAJOR-1。
2. **消息级不带 `assertion_index`**：符合 M0-4 ⑪（断言级才带），通过；`task_id/trial/judge 三元组/prompt_sha256` 已齐，Tier② 可直接拼键。
3. **报错码粒度（⑫）**：方向够用，但现稿有三处会直接打架：`E-V3` 与 `E-V5` 对「缺 `assertion_index`」给出两个码（§5.9 归 V3，§5.10 反例期望 V5）；`V8` 与「judge 漏断言写 `judge_missing_assertion`」互斥；`V10` 在 schema 上不可实现。另外缺 5 类 M1 必需规则（见 MINOR 5）。

### 二、MAJOR

**M1｜cost 来源与 `price_table_version` 不自洽，且上游失败会静默记 0.0。**
- DESIGN §5.5.2 的 `cost_usd` 是「该消息 `cost`」（上游 `litellm.completion_cost`），但同表要求 `price_table_version`，V9 又要求它等于 frozen 的价格表版本——两个数不是同一来源。上游 `get_response_cost` 在取不到价时 `except: return 0.0`（`llm_utils.py:154-155`），会把「不可测」写成真实的 0，与 §5.8「不填 0、不估算」和 PC-010 冲突。
- 实测：litellm 价目表**有** `zai.glm-5`（input `1e-6`/token、output `3.2e-6`/token、`bedrock_converse`），100/50 token 算出 `0.00026`；但这取决于网关回传的 `response.model` 是否被改写成 `glm-5`（`glm-5` 不在表里）。一旦不命中就是 0.0，不可从 trace 分辨。
- 修法：`cost_usd` 定义为「tokens × frozen 价格表」自己算；同条另记 `upstream_cost_usd` 供对账；tokens 或价目缺失一律 null；V9 改成校验 `cost_usd == price(tokens, frozen.pricing)`（1e-9）且 `upstream_cost_usd` 只做提示，不参与 gate。

**M2｜基础设施失败 trial 在现 schema 里无法表示。**
- 上游 `make_infra_failure_sim`（`src/tau2/runner/controller.py:61-78`）构造的 `SimulationRun`：`reward_info=None`、`messages=[]`、`termination_reason=INFRASTRUCTURE_ERROR`，且会作为「honest record」写进 results（`controller.py:206-225`）。
- DESIGN §5.4 写 `reward`「每条 simulation 1 条」，§5.5.6 的 `reward` 是必填 number，V8 还用 `reward.nl_assertion_count` 校验——只要 114 条里出现 1 条 infra 失败，整份 trace 就永远校验不过；而 M0-5a ③ 要求 TSR 分母剔除 `INFRASTRUCTURE_ERROR`，现 schema 也做不出这个分母。
- 修法：区分 **scored trial / error trial**；error trial 允许无 `reward`/`db_snapshot`，只留 `error`（`kind` 由 `termination_reason` 映射）；加规则「每个 `(task_id,trial)` 恰有一条 `reward` **或** 一条 `infrastructure_error`」；`run_end` 拆 `n_scored` / `n_infra_error`；V8 只在 scored trial 上生效。

**M3｜`assertion_index` 的映射算法没写，且 V8 与 judge 漏断言互斥。**
- 上游 `evaluate_nl_assertions` 只把 judge 回显的 `expectedOutcome` 原样打包，**既不校验条数也不校验文本**（`src/tau2/evaluator/evaluator_nl_assertions.py:139-147`）；DESIGN §5.5.4 说「按 `expectedOutcome` 文本映射回结果」，把上游没有的行为写成了上游行为，且映射规则（去空白？大小写？乱序？重复文本？）未定义。§5.10 又说「judge 返回条数/文本与输入不符 → 写 `judge_missing_assertion`、缺失断言不出记录」，但 §5.9 V8 要求 `assertion_eval` 条数 == `reward.nl_assertion_count` == `len(nl_assertions)`——按 §5.10 走的合法失败 trace 必然被 V8 判错。
- 现网数据：114 题中 40 题有 `nl_assertions`，条数分布 0/1/2/3/4 = 74/25/10/4/1，**当前无重复断言文本**（我实算），所以文本映射今天能跑，但不应把唯一性当前提。
- 修法：**位置映射**——条数相等时 `results[i] ↔ nl_assertions[i]`；`assertion_text` 一律取任务原文（不是 judge 回显）；条数不等 → 写 `error(kind=judge_missing_assertion)` + `missing_assertion_indices`，V8 例外改为「`n(assertion_eval) + n(missing) == len(nl_assertions)`」，无 error 时仍严格相等。

### 三、MINOR

1. **两处 `file:line` 错**：`get_messages()` 在 `src/tau2/data_model/simulation.py:1192`（`:1083` 是 `class SimulationRun`）；`execution_status` 在 `src/tau2/data_model/message.py:567`（`:554` 是 `class ToolMessage`）。其余锚点实读正确：`simulation.py:382/796/1230`、`environment.py:275`、`utils.py:36`、`orchestrator.py:956`、`batch.py:954`、`message.py:61`、`evaluator_nl_assertions.py:118-121`、`config.py:49-50`。
2. **`reward` 字段与上游不一致**：`nl_assertion_count` 不是上游字段（`RewardInfo` 只有 `nl_assertions: list[NLAssertionCheck]`，`simulation.py:796-847`），应标「派生 = len(nl_assertions)」；`reward_basis` 是 `list[RewardType]`（`tasks.py:237`），落盘须 `model_dump(mode="json")`，否则是 enum 不是 string；`reward` 缺 `communicate_checks`，而 M0-5a ② 要「记录 `communicate_checks` 为 null 的条数」——字段缺失时只能靠「没有该键」推断，建议显式落 `null`。
3. **`V10` 不可实现**：`data_source` 只存在于 `run_meta`，任务级记录没有该字段。改为「`mode=dry-run` ⇒ `run_meta.data_source=="synthetic_fixture"` 且 `task_ids` ⊆ synthetic fixture 清单」，或给每条 `reward` 加 `data_source`。
4. **`E-V3` / `E-V5` 对同一反例给出两个码**：§5.9 把「必填字段缺失」归 V3，§5.10 反例却期望 `E-V5: assertion_eval[0] missing assertion_index`。定优先级（建议 assertion_eval 的 V4–V8 专用检查先于通用 V3），否则 ⑫ 的「贴正反两例输出」无法有唯一答案。
5. **缺 5 类 M1 必需规则**：① `tool_call_id` 全局唯一且每个 assistant `tool_call.id` 恰好一条 tool 结果（防工具重复执行，AGENTS §7；也是 M0-2 双执行风险的可机检兜底）；② 每个 scored `(task,trial)` 恰一条 `reward`+一条 `db_snapshot`；③ `run_end.n_simulations == len(task_ids)×num_trials == #reward + #infra_error`；④ `run_meta.task_ids`/`task_split`/`upstream_commit` 与 `frozen` 一致（frozen 侧也只有 E-F1..F3，缺 E-F4 必填键、E-F5 一致性的码）；⑤ `judge_call.call_id` 唯一 + `run_end.cost_by_role` 与 `reward.agent_cost_usd/user_cost_usd` 对账。
6. **`usage_raw` 来源未定**：应写 `message.raw_data["usage"]`（`llm_utils.py:752-760`），不是「上游 provider 原始 usage dict」这种无法落到字段的描述；`cached_input_tokens` 从 `prompt_tokens_details.cached_tokens` 派生（有则填、无则 null），**不能因为上游 `get_response_usage` 没返回就写 null 了事**。
7. **`db-canon-v1` 与 M1-3 口径不一致**：DESIGN 是「浮点四舍五入 6 位 + 列表按 canonical JSON 字符串排序」，TASKS M1-3 是「行按主键排序、浮点 `1e-6`」。统一成一种（建议主键排序、`1e-6` 比较、版本号仍叫 `db-canon-v1`）。另外 trace 只有 `phase=final`，Tier① 重放需要初始 DB（来自 upstream 基础库 + `task.initial_state`）——在 §5.1 写明这个外部依赖，或加 `initial_db_sha256`。
8. **`frozen.json` 示例有误导 + 三个哈希算法未定**：示例 `judge.reasoning_effort: "medium"` 与锁定默认（`config.py:50` 是 `"low"`，patch 后只有 `temperature:0.0`）不符，M0-1 已记 `is_upstream_default=false`，示例照抄会写错；`task_ids_sha256` / `tasks_sha256` 的算法未定义（M0-6 的 `frame_digest` 是 `sha256("\n".join(ids))`，别混用）；`finish.verdicts_sha256` 在「复用已有缓存 replay」时应在阶段一就写进 `frozen`，否则 replay 前的缓存身份没有冻结。
9. **judge 记账拦截点有 import 绑定陷阱**：`evaluator_nl_assertions.py:7` 是 `from tau2.utils.llm_utils import generate`，模块加载时已绑定；只包 `llm_utils.generate` **不会**拦到 judge 调用。必须 patch `tau2.evaluator.evaluator_nl_assertions.generate` 或挂 litellm callback，否则 §5.5.3 的 `judge_call` 静默为空。DESIGN 应写死拦截点。
10. **Tier② replay 的 run 身份要写清**：§5.7 说「两条 trace 的 `trace_sha256` 不同即视为不同 run」，但 replay 若重新产 trace，`created_at`/`timestamp` 必变 → 必然「不同 run」；若沿用 `run_id` 而 `trace_sha256` 全新，又和这条规则冲突。建议明确 replay 是**只读比对器**（不产新 trace，直接用原 trace 的 `run_id` 拼缓存键），或把时间戳排除出 run 身份。

### 四、与已落盘审核的联动

- M0-3b 的 **B1（锁定门禁拒绝已登记 judge patch）仍未解决**（见上一节）。M0-4 ⑤ 要求 `frozen.json` 记 patch sha256，但只要门禁仍按「工作树必须干净」拒跑，M1 就起不来。两条路必须二选一：① 门禁放行「脏树 + 已登记 patch sha256 匹配」；② 进程内覆盖 judge 常量、不碰文件——那时 `frozen` 该记**实际生效值**（`is_upstream_default=false` + `override` 来源），而不是 patch sha256。M0-4 稿里两种都写了，需要定死。
- M0-4 实现前先把 `communicate_checks`（MINOR 2）与 `db-canon-v1`（MINOR 7）对齐 M0-5a / M1-3，否则 trace 与指标文档两套口径。

### 五、复现命令

- `git status --porcelain`、`git diff --stat docs/DESIGN.md`（确认 §5 为工作区改动、`src/tests` 未动）。
- `grep -n "def get_messages" upstream/tau2-bench/src/tau2/data_model/simulation.py`、`grep -n "execution_status" …/message.py`、`sed -n '161,169p' …/utils/llm_utils.py`、`sed -n '120,160p' …/utils/llm_utils.py`、`sed -n '61,78p' …/runner/controller.py`、`sed -n '139,147p' …/evaluator/evaluator_nl_assertions.py`。
- litellm 价目：`.venv/bin/python -c "import litellm; print(litellm.model_cost['zai.glm-5'])"` → `input_cost_per_token 1e-06 / output_cost_per_token 3.2e-06 / bedrock_converse`；`completion_cost(100 prompt/50 completion)` = `0.00026`。
- 断言分布：读 `upstream/tau2-bench/data/tau2/domains/retail/tasks.json` 统计 40/114、0/1/2/3/4=74/25/10/4/1、重复文本 0。

---

## M0-3b 复核（运行时 judge 覆盖，`15522ec`，2026-11-24 19:30）

- 审核对象：`15522ec`（`src/retail_lab/judge.py` +156、`scripts/run_tau2.py`、`tests/test_judge.py` +187、ADR-0008、`docs/M0-UPSTREAM.md` §1.4、`configs/patches/README.md`）。为排除工作区并发改动影响，测试与复现都在干净 worktree `/tmp/wt15522`（`git worktree add /tmp/wt15522 15522ec`，upstream 用软链）上做。
- **结论：不通过（1 BLOCKER / 2 MAJOR / 3 MINOR）。** PC-014 的「门禁不放宽、运行时覆盖」方向对，`ensure_locked` 与覆盖不再互斥；但**覆盖到不了 benchmark 模式的 worker 进程**，而 Test 只能跑 benchmark 模式。
- 已跑：`pytest tests/test_judge.py` → **9 passed**（`/tmp/wt15522`，PYTHONPATH 指该 worktree 的 `src` 与 upstream `src`）；子进程复现实测（见 B1）；未调模型、零付费。

### 一、通过项

1. 覆盖机制本身成立：上游调用点确实**调用时查模块全局**——`evaluator_nl_assertions.py:118` `model=DEFAULT_LLM_NL_ASSERTIONS`、`:121` `**DEFAULT_LLM_NL_ASSERTIONS_ARGS`，所以 `setattr` 该模块即生效；`tau2.config` 同步改也不冗余。
2. 门禁两分支已有回归测试：`tests/test_judge.py` 的 clean / commit 漂移 / dirty / 入口 exit 2 四例齐（此前 MAJOR-2 关闭），且入口 `run_tau2.py` 在 `tau2.cli.main` 前完成覆盖有专门用例（9 passed 可证）。
3. `require_judge_override()` 的失败路径正确：未覆盖即 `JudgeOverrideError`，错误文案点名会静默落回 `gpt-5.4-mini`。
4. 幂等与 `upstream_original` 保留首份快照的逻辑正确；`file_patch=None` 与 patch 只留档一致；密钥只读环境、记录只写来源与存在性。

### 二、BLOCKER

**B1｜运行时覆盖到不了 benchmark 模式的 worker 进程，Test 会静默用上游 judge。**
- 代码路径：`--benchmark text` 时 `benchmark_workers()` 强制 `workers>=1`（`src/tau2/runner/cli.py:284-296`，常量 `DEFAULT_BENCHMARK_WORKERS=1`、`config.py:319`）→ `batch.py:1074-1078` 调 `drive_batches()` → `controller.py:375-389 _spawn_worker` 用
  `subprocess.Popen([sys.executable, "-m", "tau2.runner.worker", ...], env=os.environ.copy())`
  起**独立 Python 进程**；worker 在 `runner/simulation.py:142` 调 `evaluate_simulation`，NL judge 在那里执行。父进程的模块常量覆盖不随 `env` 传过去。
- 实测复现（干净 worktree，父进程先 `apply_judge_override()`，再起子进程打印常量）：
  ```
  parent: openai/zai.glm-5
  child : gpt-5.4-mini-2026-03-17
  ```
- 后果：`run_tau2.py` 里 `require_judge_override()` 在父进程通过，stderr 还打印「judge=glm-5」，而真正判分的 worker 用的是上游默认；`frozen.json` 会按父进程记录 `is_upstream_default=false`+glm-5 —— **记录与实际判定不一致**，且所有 Test/benchmark 结果都受影响。这比原 patch 方案更隐蔽（patch 至少改的是所有进程读到的文件）。
- 修法（可行性已验证）：给**每个** Python 子进程都注入同一覆盖。最小改动是 `scripts/judge_boot/sitecustomize.py`：当 `RETAIL_LAB_JUDGE_MODEL` 存在时 `import retail_lab.judge; judge.apply_judge_override()`；`run_tau2.py` 启动时把该目录**前插到 `PYTHONPATH`** 并设 env。我实测 `PYTHONPATH=/tmp/sc_test python -c ...` 时 `sitecustomize.py` 自动执行（打印 marker 成功），worker 的 `env=os.environ.copy()` 会继承 `PYTHONPATH`。替代方案：worker 侧加 `-c 'import retail_lab.judge; ...; runpy...'` 的启动器，但 controller 是上游代码，动它不如 sitecustomize。
- 验收：加一条回归测试——父进程覆盖后 `subprocess` 起一个新解释器读 `evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS` 必须等于 glm-5；并在 M1-1 首个 benchmark 冒烟后从 worker 日志/trace 确认判定用的是 glm-5。

### 三、MAJOR

**M1｜`judge_record()` 不满足 V2 §4.3.1 / TASKS M0-4 ⑤ 的 frozen.json judge 字段。**
- 现字段（`15522ec:src/retail_lab/judge.py:110-132`）：`provider/model/args/upstream_original/is_upstream_default/source/applied_at/api_key_source/api_key_present/code_commit/applied_at_utc/file_patch`。
- 缺 `revision`（或可 pin 的 version）、`prompt_sha256`；且 `reasoning_effort` 既不在 `args` 也不在记录里——`JUDGE_ARGS_DEFAULT = {"temperature": 0.0}`（`:38`）把上游的 `{"reasoning_effort": "low"}` 顶掉了，属于**判分参数变更**，必须在记录里显式写 `reasoning_effort=null` 并说明为何不用（GLM-5 网关是否接受该参数要写明）。
- 这三项都是 M1-3 Tier② 缓存键（judge 三元组 + prompt_sha256）与 V2 §4.3.1 的必填项；也影响「判分 prompt 冻结」——`prompt_sha256` 至少应记 system prompt 的规范化 hash（每通 user 部分不同）。
- 修法：`apply_judge_override()` 记录加 `revision`（取网关回传或 `"unknown"`，不得编造）、`prompt_sha256`（system prompt 规范化 sha256，变量部分留到 `judge_call`）、`reasoning_effort: null`；`args` 里保留实际入参全量。

**M2｜M0-3b ⑥「验证一次真实路径」仍未完成。**
- 仓库仍无 `experiments/`；证据只有 `tmp_path` 合成目录的单测与 `_run_save_paths` 静态解析。TASKS ⑥ 要求真实路径一次落盘；须 M1-1 首冒烟后补 `experiments/<run>/…`（含 text 模式 `en-retail/` 嵌套）再关 ⑥。零付费下未跑可接受，但不能记 DONE。

### 四、MINOR

1. `_git_head()` 在非 git 目录静默返回 `"unknown"`（我在 `/tmp` 副本跑测试时触发）——`frozen.json` 的 `code_commit` 会失真；建议取不到时报错或写 `"unknown:<原因>"` 并在 validate 里拒绝。
2. `api_key_present=false` 只记录不失败；真跑时会在第一次 judge 调用才报 provider 认证错，建议入口 fail fast（缺 `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` 直接退出）。
3. 工作区 `src/retail_lab/judge.py` 已有未提交改动（默认模型改 `anthropic/zai.glm-5`、按 provider 选 key env），与 `15522ec` 不一致。本节只对 `15522ec` 负责；请把该改动提交后再复核一次，别用未提交状态去跑实验。

---

## M0-4 三条 MAJOR 复核（DESIGN @ `15522ec`，2026-11-24 19:31）

- 范围：只核 Chief 转述的三条（cost 自算+对账、infra-error trial 表示、assertion_index 位置映射 + V8 例外），不重审全文。
- **结论：三条均未落实，暂不放行写代码。** 我逐行对过 `docs/DESIGN.md` §5（`15522ec` 版，仍是我评审的同一稿；工作区无 DESIGN 改动），现状与要求如下。

1. **cost 自算 + 对账（MAJOR-1）——未落实。** `docs/DESIGN.md:145` 仍写 `cost_usd` 为「该消息 cost」、`price_table_version` 只是并列要求；没有 `upstream_cost_usd` 对账字段，V9（`:343`）只校验「有 cost 就必须有 price_table_version」，不校验自算值。按现稿实现，上游 `get_response_cost` 取不到价时 `return 0.0`（`src/tau2/utils/llm_utils.py:154-155`）会静默变成 0 成本，无法从 trace 区分。
   接受标准：`cost_usd = tokens × frozen.pricing` 自算；同条补 `upstream_cost_usd` 只作对账告警、不参与 gate；tokens 或价目缺失 → `null`；V9 改为 `cost_usd == price(tokens, frozen.pricing)` 误差 1e-9；`run_end.cost_total_usd` 按同一算法。

2. **infra-error trial（MAJOR-2）——未落实。** §5.4 仍写 `reward`「每条 simulation 1 条」、§5.5.6 `reward` 必填、V8（`:342`）读 `reward.nl_assertion_count`。上游 `make_infra_failure_sim` 造出的 run 是 `reward_info=None`、`messages=[]`、`termination_reason=INFRASTRUCTURE_ERROR`（`src/tau2/runner/controller.py:61-78`）。出现 1 条 infra 失败，trace 就永远过不了 V8，也做不出 M0-5a ③ 的剔除分母。
   接受标准：区分 scored / error trial；error trial 允许无 `reward`、`db_snapshot`，只留 `error`（kind 由 `termination_reason` 映射）；加规则「每个 `(task_id,trial)` 恰有一条 `reward` 或一条 `infrastructure_error`」；`run_end` 拆 `n_scored`/`n_infra_error`（保留 `n_simulations`）；V8 只在 scored trial 上生效。

3. **assertion_index 位置映射与 V8 例外（MAJOR-3）——部分落实、仍互斥。** §5.5.4 已写 0 基 `assertion_index`、V5 唯一性（这部分到位）；但 `:193` 仍写「按 `expectedOutcome` **文本**映射回结果」——上游 `evaluate_nl_assertions` 既校验条数也不校验文本（`evaluator_nl_assertions.py:139-147` 只是原样打包），文本映射规则（空白/大小写/乱序/重复）仍没定义。并且 `:193` 说漏断言时「缺失断言不出记录」、V8 却要求条数严格相等 → 合法失败 trace 必被 V8 判错。
   接受标准：条数相等时**位置映射** `results[i] ↔ nl_assertions[i]`；`assertion_text` 取任务原文；条数不等 → `error(kind="judge_missing_assertion")` + `missing_assertion_indices`；V8 改为「`n(assertion_eval) + n(missing) == len(nl_assertions)`」，无 error 时仍严格相等；`reward.nl_assertion_count` 标为派生值。

- 说明：这三条本来就是我 `c7f89d8` 那节 M0-4 审核的 MAJOR-1/2/3，`15522ec` 的 DESIGN 稿是同一版本（文件历史只有 `9e2b11b` 与 `15522ec` 两次），所以我按「未落实」判；DEV 改完 DESIGN 后我只复核这三条 + 相关 MINOR（尤其 `:193`、`:145`、`:200-226`、`:342`、`:343`），不再重审全文。M0-4 的其余 10 条 MINOR 仍按原节时点清。

---

## M0-4 三条 MAJOR 复核（DESIGN @ `0cdc76c`，2026-11-24 19:33）

- 只核三条：cost 自算+对账、infra-error trial 表示、assertion_index 位置映射 + V8 例外。`docs/DESIGN.md` +58/−27。
- **结论：2 条关闭、1 条仍有缺口（1 MAJOR），暂不放行写代码。** 只需改 V8 的适用范围一行。

### 已关闭

1. **MAJOR-1 cost 关闭。** `:145`/`:169`/`:224-225` 全部改成 tokens × `frozen.json.pricing` 自算，新增 `upstream_cost_usd`/`upstream_agent_cost_usd`/`upstream_user_cost_usd` 只做对账；缺 tokens 或价目 → null；`:321` 定「pricing 是唯一成本来源」，`configs/pricing.yaml` 真实存在；新增 V13 结算对账（reward 的 role 成本 = 同题 message 汇总，±1e-9）。我原意见里「0.0 与 null 都要分辨」也保留了。
2. **MAJOR-2 infra-error trial 表示关闭（主体）。** `:93` `reward` 只对 scored simulation 出；infra 失败改出 `error(kind="infrastructure_error")` + `termination_reason`；`:264-265` 加 `n_scored`/`n_infra_error`，新增 V11（每个 `(task_id,trial)` 恰一条 reward 或一条 infra error，且和 == n_simulations）；`:377` 加了 infra-error 正例 fixture。
3. **MAJOR-3 位置映射关闭。** `:196-200` 改成 `results[i] ↔ nl_assertions[i]` 位置映射、`assertion_text` 取任务原文、条数不等写 `missing_assertion_indices`、V8 例外为 `n(assertion_eval)+n(missing)==len(nl_assertions)`；`:165-170` 明确上游不校验条数/文本（`evaluator_nl_assertions.py:139-147` 实读一致）。

### 仍开放（1 MAJOR）

**M｜V8 没有限定「实际进入评估的 trial」，infra/提前终止的题仍会误报。**
- `:367` 现文：V8 = 同 `(task_id,trial)` 的 `n(assertion_eval)+n(missing)==len(nl_assertions)`，只排除了「无 nl_assertions 的 74 题」。
- 但上游对**非** `AGENT_STOP`/`USER_STOP` 的 run 直接返回 `RewardInfo(reward=0.0, reward_basis=None)`（`src/tau2/evaluator/evaluator.py:126-137`），既不会有 `assertion_eval`，也不会走 `judge_missing_assertion`：
  - infra 失败（`controller.py:61-78`，无 reward）→ 该题若有断言，V8 必报错；
  - `MAX_STEPS`/`TOO_MANY_ERRORS`/`AGENT_ERROR`/`USER_ERROR` 会出 reward=0（属 scored、要计入 TSR 分母），但同样没有断言判定 → V8 也必报错。
- 也就是说：**只要某题有 nl_assertions 且出现 1 次提前终止，整份 trace 就过不了 V8**，与 MAJOR-2 想解决的问题同类。
- 修法：V8 限定为「`termination_reason ∈ {agent_stop, user_stop}` 且出 `reward` 的 trial」；其余 trial 由 V11 管。改 `:367` 一行 + `:376-379` 的 fixture 说明即可。

### MINOR

1. V9 仍只校验 `price_table_version` 与 frozen 一致，没校验 `cost_usd == price(tokens, pricing)` 的逐条算式；V13 只覆盖汇总。建议 V9 增一条（或注明由实现层单测覆盖）。
2. `db-canon-v1` 文字写「与 M1-3 同一套口径」，但 M1-3 的 TASKS 表述（主键排序、`1e-6`）与本节（`round(x,6)`、canonical JSON 排序）仍不是逐字一致；实现前对齐一次措辞即可。

- 复核方式：`git show 0cdc76c -- docs/DESIGN.md` 逐行对比；上游 `evaluator.py:126-137`、`controller.py:61-78` 实读；`ls configs/pricing.yaml` 存在。未跑仿真、零付费。

---

## M0-3b 复核（`54ef28c`，2026-11-24 19:38）— 不通过（1 BLOCKER / 5 MINOR）

- 按 Chief m00950 裁决，只复核两件：worker 覆盖链、`judge_record` 的 `revision`/`prompt_sha256`/`args`；⑥ 真实路径按 PC-014 / QA Q14 不计入本次结论。审 `54ef28c`（`b4cc43a` 之后只改了文档，代码相同）。
- 结论：**正常路径已修好，但「失败即拒绝启动」不成立**，B1 要堵的「worker 静默用上游默认 judge」仍可发生，故不通过。

### 证据（全部实跑/实读）

1. **worker 覆盖链的正常路径成立。** `scripts/judge_boot/sitecustomize.py:31-58` 仅在 `KARE_JUDGE_CONFIG` 存在时 `apply_judge_override()`；`scripts/run_tau2.py:47-66 _export_worker_env()` 把 `scripts/judge_boot` + `src` 前插进 `PYTHONPATH` 并写 `KARE_JUDGE_CONFIG`（只含 model/args/base_url/revision/api_key_source，**不含 key**），发生在导入 tau2 CLI 之前；`controller.py:375-389` 的 `env=os.environ.copy()` 使 worker 继承。干净 worktree `b4cc43a`（`/tmp/wtb4` + upstream 软链）实跑 `pytest -q` → **21 passed**；其中三条新回归覆盖：子进程 stdout 首词 `anthropic/zai.glm-5` 且有 `[judge_boot]`、无配置时首词 `gpt-5.4-mini-2026-03-17` 且无 `[judge_boot]`、`import tau2.runner.worker` 后读到 glm-5。
2. **`judge_record()` 字段补齐。** `judge.py:232` 增加 `revision`（入参 > `RETAIL_LAB_JUDGE_REVISION` > `"unknown"`，不编造）；`:289-305` 的 `prompt_sha256` 取首次调用 `system_prompt_sha256`（无调用为 null）；`:47` `JUDGE_ARGS_DEFAULT={"reasoning_effort": "low"}`，不再注入 `temperature`，单测断言 `"temperature" not in record["args"]`。
3. **缺 key 快速失败。** `scripts/run_tau2.py:104-110`：非 dry-run/help 且 `api_key_present=false` → exit 3。
4. **BLOCKER 复现（sitecustomize 抛错被 CPython 吞掉）。** 解释器 `.venv/bin/python` = 3.12（`site.__file__=/opt/miniconda3/lib/python3.12/site.py`）。实测：

   ```
   PYTHONPATH=scripts/judge_boot:src KARE_JUDGE_CONFIG='{not json' \
     .venv/bin/python -c "print('CHILD RAN')"
   → rc=0
   → stdout: CHILD RAN
   → stderr: Error in sitecustomize; set PYTHONVERBOSE for traceback:
             RuntimeError: KARE_JUDGE_CONFIG 不是合法 JSON: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)
   ```

   原因：CPython `site.execsitecustomize()` 捕获 `Exception` 后只往 stderr 打「Error in sitecustomize」并**继续启动**，`RuntimeError`/`ImportError` 都不会让解释器退出。所以 sitecustomize 里的 `raise` 实际只是一行 stderr，不是 fail-fast。
   后果：配置写坏（或 `retail_lab` 真不可导入，异常同样被吞）时，worker 照常跑、`apply_judge_override()` 未执行，静默用上游 `gpt-5.4-mini`；父进程的 `require_judge_override()` 看不见 worker，`frozen.json` 仍记 `is_upstream_default=false`。这正是 B1 的失效模式，`DESIGN §6` 与 Dev 报告里「直接抛错、不允许静默回落」不成立。

- 修法（最小）：sitecustomize 的异常分支不要靠 `raise` —— 先 `sys.stderr.write(...)`/flush，再 `os._exit(78)`（`sys.exit` 会抛 `SystemExit`，未必能被 site 吞，但 `os._exit` 语义最确定）；同时把 `apply_judge_override` 之后的判据也纳入（若 override 未生效，同样 exit）。
- 验收：回归测试必须覆盖「非法 JSON → 子进程 rc≠0 且 stdout 无业务输出」，以及「`retail_lab` 不可导入（PYTHONPATH 只留 judge_boot）→ rc≠0」；现有 3 条只覆盖正常与无配置两支。

### MINOR

1. **`prompt_sha256` 在写 frozen 的进程里会是 null。** judge 调用发生在 benchmark worker 进程，父进程 `_calls` 为空；M0-4 若在父进程写 `frozen.finish`，只能拿到 null。M0-5a 若走 `run_simulation` 直调（单进程）则无此问题；text 模式一定要从 worker 回传 judge_call 或接受 null 并在验收里写明。此条已在 M0-4 复核中升级为 MAJOR（V6/frozen 必填字段会踩空）。
2. **`revision` 默认 `"unknown"`，没有从网关响应取。** 首调 `raw_data["model"]` 已记在 `judge_calls`，但没有回填到 `judge_record()`；frozen 里的 revision 建议优先用响应值，取不到才写 unknown（frozen 示例写 `"zai.glm-5"`，实际输出是 `"unknown"`）。
3. **exit 3 缺 key 分支无回归测试**（只有代码路径）。
4. **失败路径（非法 JSON / `retail_lab` 不可导入）无回归测试**，而这正是 BLOCKER 所在；修完务必补。
5. **`docs/DESIGN.md` frozen 示例的 judge 仍写 `temperature: 0.0` / `reasoning_effort: null`**（约 :291），与实现（只有嵌套 `args.reasoning_effort: low`）不一致；另把 frozen 的 `prompt_sha256`（system prompt）与 `judge_call.prompt_sha256`（完整 prompt）在命名或说明上区分。

- 复核方式：干净 worktree 实跑 pytest；实读 `sitecustomize.py`/`run_tau2.py`/`judge.py`/`tests`；实测 sitecustomize 失败路径两支；未发任何真实 judge 请求（零付费）。`docs/M0-UPSTREAM.md §1.4` 的两次真实 judge 调用证据（prompt hash、`0.000593`、`response_model=zai.glm-5`）无法零付费复现，按「文档自述、未复跑」记录。

---

## M0-4 第二轮复核（HEAD `f45dfd6`，2026-11-24 19:40）— 不通过

- 审的是 `f45dfd6`（在 `b4cc43a` 之上只改 `docs/DESIGN.md`）。M0-3b 见上节（`54ef28c` 改判：正常路径通过、失败路径 1 BLOCKER）；本节只判 M0-4 是否可放行写代码。
- **结论：不通过（1 BLOCKER / 1 MAJOR / 2 MINOR）**，M0-4 仍不得开工。

### 已关闭（相对 19:33 那节）

1. **V8 适用范围关闭。** `:375` 已限定「有 `reward` 且 `evaluated=true`」，`evaluated=false` 的 trial 交 V11；`:389` 补了反例 4（`max_steps` + 有 nl_assertions + 无 assertion_eval 必须通过 V8）。与上游 `evaluator.py:123-131` 一致。
2. **MAJOR-1 cost、MAJOR-3 assertion 位置映射**：`f45dfd6` 未回退，仍维持上节「关闭」的判断（`:145`/`:169` 自算+对账、`:196-200` 位置映射、V8 例外式）。

### BLOCKER：TSR 分母被改成「只算 `evaluated=true`」，与冻结口径和官方 `pass_hat_1` 冲突

- 现稿：`DESIGN:222`「只有 `evaluated=true` 的 trial 进 TSR 分母」、`:241-242`「`max_steps`/`timeout`/`too_many_errors`/`agent_error`… **不进 TSR 分母**」、`:261`「TSR 分母只用 `n_scored`」、`:270` 同义、V11（`:378`）把三者之和定义成 `n_simulations`。
- 但冻结口径是：**TSR ≡ 官方 `pass_hat_1`**（`docs/EXPERIMENTS.md:53`），分母 = 「有效 trials ≥ 1 的任务；**只剔除** `termination_reason=INFRASTRUCTURE_ERROR` 的轨迹」；`docs/DEVELOPMENT_PLAN_V2.md:293` 明写「模型自身放弃/拒答**算失败**，不算 error」。
- 上游实现同样只剔 infra：`agent_metrics.py:129-151` `get_metrics_df()` 仅在 `termination_reason == INFRASTRUCTURE_ERROR` 时过滤，`success = is_successful(reward)`；`get_tasks_pass_hat_k()`（`:169-191`）按 `task_id` 分组，分母就是该任务剩下**全部** trials；`compute_metrics` 的 `evaluated_sims`（`:222-226`）也只排除 infra。`max_steps` 的 `reward=0.0` 会作为失败留在分母里。
- 后果：只要出现提前终止，按 `f45dfd6` 算出的 TSR 会**系统性偏高**（把失败 trial 从分母拿掉），且不是“口径不同”而是与官方 `pass_hat_1` 不等价；`EXPERIMENTS.md:105` 的 `per_scored` 成本也会同步偏高。这是四组共用的唯一主指标，写进 schema 后不可事后补。
- 例子：50 题里 5 题 `max_steps`、其余全成功 → 正确 TSR = 45/50 = 90%；`f45dfd6` 口径 = 45/45 = 100%。
- 修法（改措辞，不动结构）：`n_scored` 恢复为 `#reward`（`evaluated=true` + `evaluated=false`），TSR 分母 = `#reward`（即所有有 `RewardInfo` 的 trial），只剔除 `n_infra_error`；`evaluated` 与 `n_not_evaluated` 保留为**诊断字段**（说明“是否真跑了断言检查”），不进分母；V11 三者和不变；`per_scored` 用 `#reward`。DESIGN `:222`/`:241-242`/`:261`/`:270` 四处与 `docs/EXPERIMENTS.md:53` 对齐一次。

### MAJOR：Test 若按 V2 §4.2 走 `tau2 run --benchmark text`，`judge_call`/`assertion_eval` 记账会整体丢失

- `DESIGN:414` 的记录都来自 `judge_calls()`，而它在 `judge.py:80` 只是一个**进程内** list；`text` 模式下 worker 是独立进程（`cli.py:284-296` 强制 `workers>=1` → `controller.py:375-389` `Popen`），judge 在 worker 里调（`runner/simulation.py:142`），父进程 `judge_calls()` 为空。
- 这不是“`prompt_sha256` 是 null”那么小（上节 MINOR 1）：`§5.5.3 judge_call` 会**一条都没有**，`judge` 侧 tokens/cost 全缺（`run_end.cost_total_usd` 只能 null），Tier② 的 `assertion_eval.judge`/`prompt_sha256` 也没来源——M0-4 ⑦ 与 M1-3 都依赖它。
- 与 `DESIGN:394-398 §5.11` 冲突：那里选了「包装脚本 + 直调 `run_simulation`」（单进程，能拿到 judge_calls），但 `V2 §4.2` 的 Test 命令是 `tau2 run --benchmark text`，且 `§5.11` 自己写「M3 前锁单进程」在 text 模式下**做不到**（workers 被强制为 1）。两条路必须写死一条：
  - (a) 主实验/Test 一律 in-process（直调 `run_simulation` 或 `--benchmark none` + 自校验冻结子集），并在 `run_tau2.py` 里实现 task_ids ⊂ retail_50 的检查；或
  - (b) 保留 `tau2 run --benchmark text`，则 worker 必须把每次 judge 调用（`call_id`/`prompt_sha256`/tokens/cost）落盘回传（如 `KARE_JUDGE_CONFIG` 里加 `calls_jsonl` 路径，worker 追加写、父进程合并去重）。
- 验收：M1-1 首个 `--benchmark text` 冒烟后，trace 里 `judge_call` 条数 == 实际 judge 调用数（可从 worker stderr/网关日志对账），且 `cost_by_role.judge` 非 null。这条不写清楚，M0-4 写出来的 `judge_call` 会在真实 Test 上静默为空。

### MINOR

1. `docs/DESIGN.md:89`/`:127` 写「`message` 每个 scored simulation N 条」，但 `evaluated=false` 的 trial 也有 messages，Dev 失败分析基数 22 要依赖这些轨迹；建议改成「每条非 infra-error simulation」。
2. `db_snapshot` 写「每条 simulation 1 条」，未排除 infra-error（无 DB）；建议写「每条非 infra-error simulation」或允许 null。

### 复核方式

`git show f45dfd6` 逐行、`docs/DESIGN.md` 现文实读；`docs/EXPERIMENTS.md:53`、`docs/DEVELOPMENT_PLAN_V2.md:293`、`agent_metrics.py:129-151/169-191/222-226`、`judge.py:80/213`、`controller.py:375-389`、`cli.py:284-296` 实读；未跑模型、未跑真实 benchmark（零付费）。

---

## M0-4 复审（`a2d7eb1`，2026-11-24 19:41）— 1 MAJOR / 2 MINOR

- 审的是 `a2d7eb1`（在 `f45dfd6` 之上只改 `docs/DESIGN.md`，+21/−10）。只复核上一节 1 BLOCKER + 1 MAJOR 是否关闭，不重审全文。
- **结论：BLOCKER 与 MAJOR 均关闭；`frozen.judges` 形状仍有 1 MAJOR，M0-4 只差这一条。**

### 已关闭

1. **TSR 分母（BLOCKER）关闭。** `docs/DESIGN.md:222` 改成「`evaluated` 只决定 V8 是否校验，不决定 TSR 分母（TSR ≡ `pass_hat_1`，只剔 infra）」；`:241-246` 明写 `max_steps` 等 `evaluated=false` 的 0.0 **仍计入 TSR 分母**；`:263` 定 `n_scored = #reward`（含 `evaluated=false`）、`n_not_evaluated` 仅诊断、V11 改成 `n_scored + n_infra_error == n_simulations`；`:270-272` 同步；并给了 45/50 的算例。
   - 与定稿口径一致：`docs/EXPERIMENTS.md:53`、`docs/DEVELOPMENT_PLAN_V2.md:293`。
   - 与上游实现一致（实读）：`agent_metrics.py:139-147` `get_metrics_df()` 只过滤 `INFRASTRUCTURE_ERROR`；`agent_metrics.py:174-181` `get_tasks_pass_hat_k()` 按 task 分组用剩余**全部** trials；`max_steps` 的 `reward=0.0` 经 `is_successful` 计失败、留在分母。
2. **`judge_call` 多进程丢失（MAJOR）关闭（设计层）。** §5.11 新增「入口唯一性」：写 trace 只允许 `scripts/run_trace.py`（in-process `run_simulation`），**禁止** `tau2 run --benchmark text` 产 trace；理由与我的实测一致（`judge.py:80` 的 `judge_calls()` 是进程内 list，worker 不回传）；并写明验收（`#judge_call` == 实际调用数、`cost_by_role.judge` 非 null）。
   - 遗留依赖：DESIGN 自己点名 `docs/DEVELOPMENT_PLAN_V2.md §4.2` 的 Test 命令与本节冲突，需 PM 走 PC 改 V2（我方文件不代改）；`scripts/run_trace.py` 尚未实现，M0-4 写代码时一并落地。

### 仍开放（1 MAJOR）

**`frozen.judges` 仍不是 `judge_record()` 原样。**
- `docs/DESIGN.md:298-310` 示例把 judge 字段拍平成 `temperature: null`、`reasoning_effort: "low"`，而 `judge_record()` 实际返回嵌套 `args`（`{"reasoning_effort": "low", "api_base": "http://127.0.0.1:8787"}`）、没有 `temperature` 键；`:431` 又写「frozen 的 judge 块直接嵌 `judge_record()`（字段见 §5.6）」——两处契约不一致。
- `:332` 仍写「GLM-5 覆盖用 `temperature=0.0`，故为 `null`」，与同一段的 `reasoning_effort: "low"` 以及实现 `JUDGE_ARGS_DEFAULT={"reasoning_effort": "low"}` 直接矛盾；上一节要求改的就是这句，这次只改了示例字段、没改注释。
- `prompt_sha256` 在示例里写 `"..."`，但 `run_trace.py` 单进程下能取到、worker 场景为 null；应允许 null 并注明来源（system prompt canonical sha256）。
- 接受标准：frozen.judges 直接采用 `judge_record()` 原样结构（`args` 嵌套、`file_patch`、`revision: "unknown"`），示例按实际输出重写；删除/改写 `:332`；`prompt_sha256` 允许 null。

### MINOR

1. `docs/DESIGN.md:89`/`:127` 写「`message` 每个 scored simulation N 条」，但 `evaluated=false` 的 trial 也有 messages，Dev 失败分析基数 22 依赖这些轨迹；建议改成「每条非 infra-error simulation」。
2. `db_snapshot` 写「每条 simulation 1 条」，未排除 infra-error（无 DB）；建议写「每条非 infra-error simulation」或允许 null。

- 复核方式：`git show a2d7eb1 -- docs/DESIGN.md` 逐行；上游 `agent_metrics.py:139-147/174-181`、`evaluator.py:123-131` 实读；`docs/EXPERIMENTS.md:53`、`docs/DEVELOPMENT_PLAN_V2.md:293` 对照；未跑仿真、零付费。
- 另：M0-3b 的 sitecustomize 失败路径 BLOCKER（上节 `54ef28c`）在 `a2d7eb1` 未涉及，仍开放，等 Dev 补 `os._exit` + 两支回归测试后复核。

---

## 补充（2026-11-24 19:43，同 HEAD `a2d7eb1` + 工作区）

- 独立复核 Dev m01082 指的两条，与 19:41 节结论一致：TSR 分母（BLOCKER）已关闭——`evaluated=false` 的 `reward=0.0` 计入 `n_scored`、只剔 infra，与 `docs/EXPERIMENTS.md:53`、上游 `agent_metrics.py:139-145`（只过滤 `INFRASTRUCTURE_ERROR`）一致；§5.11「入口唯一性」（`run_trace.py` in-process，禁止 `--benchmark text` 产 trace）已写死，理由与实测一致。
- **新增 MINOR（M0-5a 前改一句）**：`docs/DESIGN.md:263` 仍写「**TSR 分母 = `n_scored`**」。`docs/EXPERIMENTS.md:53` 的 TSR ≡ `pass_hat_1` 是**任务 macro**（逐任务 `success_count/num_trials` 再平均），`n_scored` 是 trial 池；infra 剔除后各任务有效 trial 数不等时，`#success/n_scored`（pooled）≠ 任务 macro。建议改成「`n_scored` 是参与汇总的 trial 池（只剔 infra）；TSR 按任务 macro 计算，不得用 `#success/n_scored` 代替」。
- **M0-3b 失败路径**：19:38 节判 BLOCKER（sitecustomize 的 `raise` 被 CPython `site` 吞掉）成立；我复核工作区未提交修复：`scripts/judge_boot/sitecustomize.py` 改为 stderr + `os._exit(78)`，覆盖非法 JSON/非 object/`retail_lab` ImportError/`apply_judge_override` 异常四支；实测 `PYTHONPATH=scripts/judge_boot:src KARE_JUDGE_CONFIG='{not json' .venv/bin/python -c "print('CHILD RAN')"` → rc=78、无 `CHILD RAN`；`pytest tests/test_judge.py` 工作区 **23 passed**（含非法 JSON、`retail_lab` 不可导入两支）。**待 Dev 提交后按新 HEAD 记通过**；模块 docstring 仍写「直接抛错」，应改「直接退出」。

---

## M0-3b + M0-4 最终复核（`793c203`，2026-11-24 19:44）— 均通过

- 审的是 HEAD `793c203`（`d919d5f` 之上只改 TSR macro 一行与 docstring；`d919d5f` 含 M0-3b fail-closed 修复与 M0-4 `docs/DESIGN.md` 修整）。只核上一轮未关的两处：M0-3b 失败路径 BLOCKER、M0-4 `frozen.judges` 契约 MAJOR + 两条 MINOR。

### M0-3b：通过（0 BLOCKER / 0 MAJOR）

- `scripts/judge_boot/sitecustomize.py:31-40` 用 `_fail()` = stderr(flush) + `os._exit(78)`，不再 `raise`；覆盖四支：非法 JSON、配置非 object、`retail_lab` ImportError、`apply_judge_override` 异常。模块 docstring 已改成「直接退出进程」，不再写「直接抛错」。
- 当前 HEAD `793c203` 实跑 `pytest tests/ -q` → **23 passed**（rc=0，21 + 2 条新回归）；`/tmp/wtb9@d919d5f` 的 `sitecustomize.py`/`tests` 与 HEAD 同版。
- 我直接复现两支（不依赖测试）：`PYTHONPATH=scripts/judge_boot:src KARE_JUDGE_CONFIG='{not json'` → **rc=78、stdout 无 `CHILD RAN`**；`PYTHONPATH=/tmp/blocker:scripts/judge_boot:src`（`/tmp/blocker/retail_lab/__init__.py` 抛 ImportError）→ **rc=78、stdout 无业务输出**，stderr 分别是「不是合法 JSON」「retail_lab 不可导入」。
- 19:36 节对 `b4cc43a` 的「通过」只覆盖了正常路径，以 19:38 → 本节为准。⑥ 真实路径仍按 PC-014 / QA Q14 不计入。
- **独立复算**：`docs/M0-UPSTREAM.md §1.4` 的 `system_prompt_sha256=d657f9a8…` 用上游真实 `SystemMessage` 路径重算命中（`scripts` 里的 `_prompt_digest` 同算法）；完整 prompt `3bcfd49c…` 依赖那次真实轨迹，未复算。这只证明取证 prompt 与锁定代码一致，不等于我重跑了那次付费调用。

### M0-4：通过（0 BLOCKER / 0 MAJOR），放行写 schema

- **`frozen.judges` MAJOR 关闭。** `docs/DESIGN.md:323-345` 改成「`judges.nl_assertions` 必须原样嵌 `judge_record()`、不展平/不重命名/不补默认值」，并贴出实际形状：`purpose/source/is_upstream_default/provider/model/revision/args{reasoning_effort,api_base}/upstream_original/applied_at(5 处)/api_key_source/api_key_present/code_commit/applied_at_utc/prompt_sha256(可为 null)/file_patch`——与 `src/retail_lab/judge.py` 实读一致（`APPLIED_AT` 恰 5 项，含 `evaluator_nl_assertions.generate`；`args` 无 `temperature` 键）；「GLM-5 覆盖用 temperature=0.0」那句已删；V9/§5.7 只依赖 `provider/model/revision/prompt_sha256` 四键，`prompt_sha256` 为 null 的语义在 §5.8 有兜底。
- **两条 MINOR 已同步。** `:92` 汇总表 `db_snapshot` 已改为「每条非 infra-error simulation 1 条」；`:272` `n_scored` 已改为「参与汇总的 trial 池」，与 `:263` 的 macro 口径一致；`:89` `message` 也已是「每个有 messages 的 simulation N 条（含 `evaluated=false` 的提前终止轨迹；infra-error 0 条）」，`:209` 明确 infra-error 不出 `db_snapshot`。
- **跨文件依赖（不属 M0-4 设计缺陷，但必须处理）**：`docs/DEVELOPMENT_PLAN_V2.md` §4.2 的 Test 命令仍是 `tau2 run --benchmark text`，与 DESIGN §5.11「写 trace 只允许 `scripts/run_trace.py`」冲突——需 PM 走 PC 改 V2，否则 M1-2 按 V2 跑会让 `judge_call`/`cost_by_role.judge` 静默为空；`run_trace.py` 与 `store.py` 尚未实现（`store.py` 在 `:407` 被引用但仓库里不存在，实现时补或改指向）。

---

## HEAD 追记（`d3c9b74`，2026-11-24 19:48）— 通过结论不变，跨文件依赖已闭合

- 上一节按 `793c203` 写；`7fab2cb` 才是把两条 MINOR 真正改掉的提交（`:92` `db_snapshot` 排除 infra、`:272` `n_scored` 改「trial 池」），`c38c174` 只提交 REVIEW 节。`git diff 7fab2cb..d3c9b74 -- docs/DESIGN.md src/retail_lab/judge.py scripts/judge_boot tests/test_judge.py` 为空，故 M0-3b/M0-4 的通过结论在 `d3c9b74` 继续成立。
- 更正上一节三处取证：① `:272` 的改动属于 `7fab2cb`，不是 `793c203`；② `store.py` 的引用在 `docs/DESIGN.md:414`（不是 `:407`），仓库仍无该文件；③ `/tmp/wtb9@d919d5f` 那条我无法复现，不作为证据。
- 跨文件依赖已闭合：`d3c9b74` 的 PC-015 把 V2 §4.2 Test 命令改成 `scripts/run_trace.py`，TASKS M1-1 也加了单入口要求；上一节「需 PM 走 PC 改 V2」作废。
- 当前 HEAD `d3c9b74` 实跑：`pytest tests/ -q -p no:warnings` → **47 passed in 35.50s**（含 M0-4 schema 的 `tests/test_trace.py` 24 条）；`pytest tests/test_judge.py` → **17 passed**；坏 JSON 子进程独立复现 **rc=78**、stdout 无 `CHILD RAN`。
- 说明：M0-4 schema 已在 `89d3c66` 提交、`d3c9b74` 把 M0-4 标为 DEVELOPING（差 `scripts/run_trace.py`）；`scripts/run_trace.py`/`tests/test_run_trace.py` 与 `src/retail_lab/judge.py` 当前是未提交 WIP，不在本次设计结论内，实现验收另按 M0-4 ⑫ 做。
- 结论：**M0-3b 通过；M0-4 设计通过（0 BLOCKER / 0 MAJOR），放行 schema 实现。**

---

## M0-4 schema 实现复核（`89d3c66` @ HEAD `149f67b`，2026-11-24 19:55）— 不通过（1 MAJOR / 6 MINOR）

- 审的是 `89d3c66 feat(M0-4): trace schema + validate_trace（V1–V13）+ 正反例 fixture` 与 `149f67b`（M0-UPSTREAM §1.4 取舍修正）。干净 worktree `/tmp/wtq`（`149f67b` + upstream 软链）实跑：`pytest tests/ -q` → **47 passed**；`python -m retail_lab.trace tests/fixtures/dry_run/trace.jsonl` → rc=0 打印 `OK: 1 run, 8 records, run_id=…`，`trace_infra.jsonl` → rc=0 打印 `OK: 1 run, 3 records`。正例 A 8 条（run_meta/2 message/judge_call/assertion_eval/db_snapshot/reward/run_end）、正例 B 3 条（run_meta/error/run_end）形状与 §5.10 一致；31+ 条测试里没有把被测函数当 oracle 的空转，`_rehash` 用于绕开 V2 抢报，合理。

### MAJOR-1：V11 只校验计数、不校验 `(task_id, trial)` 集合，幽灵任务可通过

- 复现（改 fixture 后重算 hash）：`run_meta.task_ids=["6"]`、`num_trials=1`，把全部任务级记录的 `task_id` 从 `"6"` 改成 `"999"`，`validate_records` **通过**。同样，若一条真任务记录被换成另一条未声明任务、总数不变，也通过。
- 原因：`check_v11` 只用 `len(task_ids) × num_trials` 与 `n_reward`/`n_infra` 的**总数**比较，没有要求 `set(rewards)|set(infra)` 等于 `{(t, trial) | t ∈ task_ids, trial ∈ [0,num_trials)}` 且每 key 恰一条。DESIGN V11 写的是「每个 `(task_id, trial)` 恰有一条」——集合语义，不是总数语义。
- 影响：这正是 trace 被拼错/串 run 时最可能的形态；M0-5a 用 trace 算 TSR 时会静默少一道题、多一道题，而校验器放行。修法约 10 行：按 `task_ids × num_trials` 生成期望集合，先比集合相等，再逐 key 比条数（现有幂等检查保留）。

### MINOR

1. `run_end.price_table_version`（DESIGN §5.5.8 必填）未列入 `FIELD_TABLE["run_end"]`；实测从 fixture 的 run_end 删掉该字段仍 rc=0。V3 因此少一条必填检查。补一行即可。
2. 枚举值未校验：`error.kind`（§5.5.7 五值）、`message.role`/`actor`、`run_meta.group`/`mode`/`data_source`、`assertion_eval.verdict_source` 都只查 `str`。拼错（如 `infra_error`）会静默漏算 V11 计数；建议加允许值集合。
3. `judge_call` 的「`temperature` 与 `reasoning_effort` 至少一个非 null」（§5.5.3）无规则校验；当前两个都 null 也能过 V3。
4. `docs/DESIGN.md` §6 表「子进程失败策略」仍写「直接抛错（`RuntimeError`）」，与 `d919d5f` 的 stderr + `os._exit(78)` 矛盾；`M0-UPSTREAM.md` §1.4 已改对，DESIGN 这行漏改。
5. V2 在给了 `--frozen` 但 `frozen.finish.trace_sha256` 缺失（`finish=null`）时静默跳过；两阶段语义下可解释，但应在 §5.9 V2 行注明「未收尾 run 不做 frozen 比对」，否则读起来像漏校验。
6. `149f67b` 的 §1.4 第 2 条写「网关不认识 `reasoning_effort` 会静默忽略（实测不报错）」：实测只能证明「带上该字段调用成功」，无法证明被忽略/未生效；建议改成「网关接受该字段（实测不报错）；是否影响输出不可见，故整份入参照记」。

### 正面证据

- `compute_trace_sha256` 逐行 canonical、行序敏感、递归剔除 `trace_sha256`（`trace.py:70-102`），测试有「换行序 hash 变」「嵌套 `trace_sha256` 剔除」两例。
- V3′ 优先级实现正确：缺 `assertion_index` 走 `E-V3`，越界/重复才 `E-V5`（`trace.py:305-312`、`:395-410`），反例 1 通过。
- V8 范围限定 `evaluated=true`（`trace.py:455-475`），反例 4（`max_steps` 且有断言、无 assertion_eval）通过，上一轮 MAJOR 没有从后门回来。
- 入口 `scripts/validate_trace.py` 是薄包装、逻辑在 `retail_lab.trace.main`，退出码 0/1 正确。

### `assertion_eval.run_id` 问题的答复

不需要在 §5.5.4 再列一遍。`record_kind`/`run_id` 是 §5.4 的公共字段，实现里 `_COMMON` 已对 8 类记录统一要求，V7 也把 `run_id` 列入缓存键 7 字段并检查非空——契约在「公共字段」处已闭合。建议在 §5.5.4 表头加一句「另有 §5.4 公共字段 `record_kind`/`run_id`」避免读者以为漏了。

### M0-UPSTREAM `149f67b` 的取舍修正

- §1.4 第 2 条改为「沿用上游 `reasoning_effort=low`、不改 temperature」，与 V2 §4.3.1 / `judge_record()["args"]` 实际形状一致；§1.4 后段旧 patch 取舍已标「历史留档（已被 ADR-0008 取代）」并划掉「去掉 reasoning_effort」，不再会被当现行结论。除上面 MINOR 6 的措辞外，未发现新的事实错误。

---

## M0-4 V11 集合语义 + 6 MINOR + V14 复核（`e639f57`，2026-11-24 20:02）— 通过（0 BLOCKER / 0 MAJOR / 1 MINOR）

- 独立复现（不采信单测）：干净 worktree `/tmp/wte`（`e639f57` + upstream 软链），`pytest tests/ -q` → 79 tests 全过（test_trace 35 / test_run_trace 21 / test_judge 17 / test_entrypoint 6），两个 fixture `python -m retail_lab.trace` rc=0（hash 因新增 `run_end.price_table_version` 变为 `69709034…` / `a4a1c88e…`）。
- 我自建 2 任务×1 trial 的 trace 做四个对照（每次重算 `trace_sha256`）：
  | 变体 | 结果 |
  |---|---|
  | 基线（task_ids `[6,7]`，各一条 reward） | 通过 |
  | A 把 task 6 的全部记录改成 `999`（声明仍是 6/7） | `E-V11 task,trial 缺少 1 个 trial…首个 ('6', 0)` |
  | B 删掉 task 7 的 reward（缺 trial） | `E-V11 …首个 ('7', 0)` |
  | C 把 task 7 的记录换成 `999`（丢一题换一题） | `E-V11 …首个 ('7', 0)` |
  | D 同一 key 插入第二条 reward | `E-V11 task_id=6 trial=0 reward 重复 2 条` |
  四条全部拦住，且与 DESIGN 新 V11「集合语义」一致；`expected_keys = task_ids × range(num_trials)`（`trace.py:558-585`），先比集合再比计数，串 run/拼错 id 不再静默通过。
- 6 条 MINOR 逐条实测关闭：
  1. `run_end.price_table_version` 已进 `FIELD_TABLE`；删掉该字段 → `E-V3 缺少必填字段`。`run_trace.py:544-548` 的 `make_run_end` 同步写入。
  2. 枚举校验生效：`group=E` → `E-V3 枚举值非法`；`message.role=human` → `E-V3`；`error.kind`/`verdict_source` 同规则（`trace.py:241-262`、`:323-328`）。
  3. 采样参数缺失独立成 **V14**（`trace.py:643-658`）：judge_call 两项都 null → `E-V14`；只有 `reasoning_effort` 非 null 通过（`test_v14_allows_reasoning_effort_only`）。
  4. `DESIGN.md` §6「子进程失败策略」已改 stderr + `os._exit(78)`，并写了 CPython `site` 吞异常的实测理由，与 `d919d5f` 代码一致。
  5. `DESIGN.md` V2 行已注明「`finish=null` 时跳过 finish 侧比对，两阶段有意为之」。
  6. `M0-UPSTREAM.md:493` 已改「网关接受该字段、是否生效不可观测」，不再声称「静默忽略」。
- 新增测试名与四个对照一一对应（`test_v11_rejects_task_id_outside_run_meta`、`…missing_trial`、`…extra_key_swapped_for_missing`、`…two_trials_same_key`），不是空转。
- 正面确认：`scripts/run_trace.py:702-707` 对 `--mode dry-run` 直接拒绝落 trace（只允许真实 run 产出 trace），dry-run 仍走 `tests/fixtures/dry_run/`，不存在「固件当指标」的通道；`assertion_records` 读 `task.evaluation_criteria.nl_assertions` 仅用于判分后位置映射，未进入 agent 上下文。

### MINOR（不阻塞，报告阶段处理）

- `group="calibration"` 与 `mode="experiment"` 可同时成立（V3 不约束组合）；DESIGN 只写「不进任何指标/报告」，但没有任何校验或入口拒绝。建议 M1 报告/汇总脚本按 `group=="calibration"` 显式过滤，或在 `validate_trace` 里对 `(mode, group)` 组合加一条约束。

### 放行意见

M0-4 实现（trace schema + `validate_trace` + `run_trace.py` 写入侧）**通过**，可进入真实标定；⑥「真实路径」仍按 PC-014/QA Q14 留到 M1-1 首冒烟用一条真实 `experiments/<run>/trace.jsonl` 关闭，不能用标定代替。

---

## M0-4 ④ 五任务标定证据复核（`experiments/m0-calib/`，2026-11-24 20:13）— ④ 通过；另 1 MAJOR / 4 MINOR（M1 前处理）

审核对象：`experiments/m0-calib/task3/{frozen.json,trace.jsonl}`（36 records）、`experiments/m0-calib/rest/{frozen.json,trace.jsonl}`（121 records）；`frozen.json` 入库于 `68515d3`，trace 按 ADR-0009 不入库。复核时 HEAD `c3168af`。未采信 Chief 转述的数字，全部独立重算。

### ④ 验收项逐条

| 验收项 | 结论 | 证据 |
|---|---|---|
| 真实 run 的 trace 存在 | 通过 | 两目录各 1 个 `trace.jsonl`，首行 `run_meta`、末行 `run_end`；`mode=experiment`、`data_source=upstream`、`task_split=smoke`、`task_ids` 分别 `["3"]` 与 `["46","67","76","99"]`，与 `data/splits/retail50/smoke.json`（`[3,46,67,76,99]`）一致 |
| 字段齐 | 通过 | `python -m retail_lab.trace … --frozen …` 两份均 rc=0；V1–V14 全过（含 V3 必填/枚举、V6 judge↔assertion 配对、V11 集合语义、V14 采样参数） |
| `trace_sha256` 自洽 | 通过 | 我按 `compute_trace_sha256` 重算：task3 `b0bbeb9939b075dedc2f36645f04669c0bda7820cba610382207856886de9639`、rest `45e7d05d1497e81c0e140cc9618844c4753317bcb6687472682006ed5f063fba`，与 `run_meta.trace_sha256`、`frozen.finish.trace_sha256` 三者相等；`finish.n_records` = 36/121 |
| `judge_call` 条数=实际调用 | 通过 | task3 1 次、rest 3 次（46/67/76 各 1），合计 4；`assertion_eval` 5 条（46 的两条断言共用一次调用），每条 `call_id` 都能在 `judge_call` 中找到对应记录，无孤立评估。task 99 的 `nl_assertions: null` 故无调用——上游数据写法，按 Chief 说明不记问题 |
| `cost_by_role` 三项非 null | 通过 | task3 `{agent 0.0926626, user 0.007722, judge 0.0053478}`、rest `{agent 0.3038542, user 0.0481052, judge 0.0126632}`；与「message 按 actor 汇总 + judge_call 成本」逐项相等，总额 0.470355 |

### 独立复算（成本）

- 单价表 `configs/pricing.yaml` v2026-11-24.1（$1.00 in / $3.20 out per 1M），`frozen.pricing.file_sha256=6b0cdb5c…` 与实测 `sha256sum` 一致。
- 逐角色代入 token 重算：agent 88973/1153 → 0.0926626；user 7274/140 → 0.007722；judge 5047/94 → 0.0053478，三位小数内全中，非事后凑数。
- 分任务总额：3=0.1057324、46=0.1068374、67=0.062958、76=0.1028882、99=0.091939；mean 0.094071、p50 0.1028882、p90 0.1063954、max 0.1068374，与 Chief 报数一致。
- task 76 的 0.0 分不是 infra：`db_check.db_match=false`、`reward_breakdown={DB:0.0, NL_ASSERTION:1.0}`、第 2 条 `cancel_pending_order` action mismatch、`termination_reason=user_stop`；5 条 smoke 全部 `evaluated=true`、`n_infra_error=0`。

### MAJOR（不阻塞 ④，M1 产报告前必须定清）

1. `frozen.agent.is_upstream_default=true`、`frozen.user_simulator.is_upstream_default=true`，但同块 `model="anthropic/zai.glm-5"`（上游默认 agent/user 是 gpt-5.5 / gpt-4.1）；而 `frozen.judges.nl_assertions.is_upstream_default=false`，理由正是「只换模型」。同一个键在三种角色上用了两套语义：agent/user 侧的代码取 `agent_impl == "llm_agent"`（实现类是否上游），judge 侧取「模型+参数是否上游默认」，DESIGN §5.6 未定义该键语义。M1 报告若引用此字段，会被读成「A 组配置未改」，与 `model` 字段直接矛盾。修法二选一：把键改名为 `implementation_is_upstream` 并在 §5.6 写明定义；或对 agent/user 也置 `false` 并像 judge 一样补 `upstream_original`。已有标定 frozen 不改（不可变），在报告/EXPERIMENTS 里加一句更正注记。

### MINOR

1. `budget={max_total_usd: null, approved_by: null}`：这是一次真实付费 run，预算字段应记批准人/上限（用户已批 M0 ≤¥20）；M1 预算报批前补。
2. `code.project_dirty=true` 但没有记录 dirty 的来源/diff。经查 run 时（20:03）已存在未跟踪的 `scripts/cost_anchor.py`（20:01），可解释；但字段本身无法区分「只是未跟踪文档」与「跑了未提交代码」。建议记 `git status --porcelain` 的 sha256，或生成 frozen 时排除 `experiments/**` 与已知非运行期文件。
3. `upstream.clone_date` 实际存的是上游 commit 时间（`_git log -1 --format=%cI` → 2026-11-20T23:12:57-08:00），不是 clone 日期；字段名与内容不符。
4. `agent.prompt_sha256`、`user_simulator.prompt_sha256` 为 null，无法核对被测 Agent 的 system prompt 版本；DESIGN §5.6 示例给了该字段。M1 写控制变量前需补采集（或在报告中显式标 N/A 及原因）。

### 附注

- `judges.nl_assertions.prompt_sha256=null` 属阶段一预期（frozen 生成时尚未调用 judge），实际 judge prompt 在 `judge_call.prompt_sha256`，已由 V6 校验。
- trace 按 ADR-0009 不入库（本标定约 7.4MB）；`frozen` 提供 `trace_sha256` + pricing/任务 sha，`validate_trace` 可复算，但前提是拿到本机 trace 文件——clone 后只能验证 frozen 自洽，不能重算 trace。M1 报告引用该证据时需写明这一点。

### 结论

M0-4 ④ 五任务标定证据 **通过**（0 BLOCKER / 0 MAJOR 影响 ④ 本身），可计入 M0-4 验收；上面 1 条 MAJOR 与 4 条 MINOR 在 M1 正式实验/报告前处理。⑥「真实路径」仍按 PC-014/QA Q14 挂 M1-1 首冒烟，不用标定代替。

---

## M1-0 frozen 审计字段复核（`af0974b`，2026-11-24 20:27）— 不通过（1 MAJOR / 6 MINOR）

- 审核对象：`af0974b feat(M1-0): frozen 审计字段补齐`（+337/−17：`configs/fx.yaml`、`docs/DESIGN.md`、`scripts/run_trace.py`、`tests/test_run_trace.py`）。干净 worktree `/tmp/wt_m10`（`af0974b` + upstream 软链），`pytest -v` → **99 passed, 1 failed**（`test_frozen_records_argv_for_replay`，见 MINOR 2）。复核期间仓库 HEAD 前移到 `4309ecc`（M0-5b 指标/文档，未改本批代码），本节结论只对 `af0974b`。
- 未采信自述：自建 frozen 探针（`apply_judge_override()` + 真实 pricing/fx），分别用上游默认组合与 GLM-5 组合、传/不传预算上限、`agent=enhanced` 跑 `build_frozen`；另实测 `_project_status()` 与 `git status`。

### 1. `is_upstream_default` 语义统一 — 通过

- `docs/DESIGN.md:337` 已有唯一定义句：「该角色的实现、模型与参数是否**全部**沿用上游默认」，并点名 agent / user_simulator / judge 三处同名同义；`:302-303` 示例给 `false` + `upstream_original`。
- 实现：`scripts/run_trace.py:196-203` `_role_defaults()` 从 `tau2.config.DEFAULT_LLM_AGENT`/`DEFAULT_LLM_USER`（`upstream/tau2-bench/src/tau2/config.py:30-31`，实测 gpt-4.1-2025-04-14）取上游值；agent 判据 `agent_impl == "llm_agent" and llm_agent == 默认`（`:274-282`），user 判据 `llm_user == 默认`（`:289`），两者都补 `upstream_original`。
- 探针：`agent_impl=enhanced` + `anthropic/zai.glm-5` → agent/user 均 `false`；上游默认组合 → 均 `true`；judge 侧仍由 `judge_record()` 给 `false`。`clone_date` 全仓已无残留（只 DESIGN:339 的改名说明），旧语义只存在于历史标定的更正注记（`docs/EXPERIMENTS.md:282`，Evaluator 已写）。
- 结论：**两套语义已消除**，DESIGN 与代码一致。

### 2. 四条 MINOR 的落实

| 项 | 结论 | 证据 |
|---|---|---|
| `budget.approved_by/cap_currency/fx` | 基本满足 | `build_budget()`（`:333-367`）：`approved_by` 只有在传 `--budget-cap-cny` 时才落（`args.budget_approved_by if cap is not None else None`）；20 CNY → `cap_usd=2.76`；不传 → `approved_by/cap_amount/cap_usd` 均 null，`fx` 子块仍记 version/file_sha256/as_of/rate/source |
| `project_status_sha256` 排除 `experiments/**` | 满足 | `_project_status()`（`:118-133`）用 `git status --porcelain -- . ':(exclude)experiments/**'`；实测在 `experiments/` 下放未跟踪文件后 `project_status_n` 不变；字段含 `project_dirty`/`_sha256`/`_n`/`_excluded` |
| `commit_committed_at` | 满足 | 由 `clone_date` 改名，值仍为上游 HEAD 的 `%cI` 提交时间；代码与示例无旧名 |
| agent/user `prompt_sha256` | 部分满足 | agent 真实采到 `4cf6e442…`（retail policy + `AGENT_INSTRUCTION`，`llm_agent.py:89-92`）；user 为模板文件 `01e27b99…` + 逐任务 `fabf3980/2edb9a97/1e8f9331/0d12e9f9/5575fb98…`；均非裸 null |

### 3. `run.argv/command/cwd/python` — **MAJOR：`command` 不可重放**

- 真实入口调用 `build_frozen()` 时**不传** `run_argv`（`scripts/run_trace.py:899-915`），走 `sys.argv` 分支；`:302` 的构造是 `" ".join(["python", *sys.argv[1:]])`，**丢掉了 `sys.argv[0]`**。
- 探针（`sys.argv=["scripts/run_trace.py","--exp-id","x"]`）实测 frozen：`argv=["scripts/run_trace.py","--exp-id","x"]` 正确，但 `command="python --exp-id x"` —— 按 `command` 原样执行会报 `python: unrecognized option`。
- 测试没暴露该 bug：`tests/test_run_trace.py:638-646` 显式传了带脚本名的 `run_argv`，命令拼接恰好正确；真实路径（`run_argv=None`）无覆盖。DESIGN 写的「每条证据可原样重放」对该字段不成立。
- 修法：`command` 直接用同一个 argv（`" ".join(["python", *argv])`，或 `shlex.join`）；补一条 `run_argv=None` 时 `command.startswith("python scripts/run_trace.py")` 的测试。

### 4. 汇率与预算参数化 — 通过（1 MINOR）

- `configs/fx.yaml` 有 `version=2026-11-24.1`、`fx_cny_per_usd=7.25`、`as_of`、`source`、`note`；`build_budget` 只读该文件，`cap_usd` 由 `cap_cny/rate` 算并 2 位小数；`--budget-cap-cny` 无默认值，不传即 null。
- 全仓 grep：运行期代码无 `7.25`/`7.10`/`BUDGET_CNY_CAP` 硬编码；`7.25` 只在 `configs/fx.yaml` 与两处测试断言里。正面结论：预算上限已离开脚本常量。

### MINOR

1. **`budget.scope` 硬编码 M0**（`:352` 默认 `"M0 阶段总花费（含标定）"`）：探针用 `group=M1`、cap 133.4（≈$18.4，PC-004 M1 额度）生成 frozen，`scope` 仍写 M0。M1 正式跑会带着错的阶段标签入库；同时 `approved_at` 无任何 CLI 入参、恒 null。修法：加 `--budget-scope` 或按 `group`/`exp_id` 推导，`approved_at` 一并参数化。
2. **新增测试依赖仓库目录名**：`tests/test_run_trace.py:645` 断言 `run["cwd"].endswith("retail-agent-evolution-lab")`，我把同一提交放进 `/tmp/wt_m10` 跑即失败（99 passed / 1 failed）；Dev 报的「100 passed」只在仓库根目录成立。改为断言 `Path(run["cwd"]).is_absolute()` 或与 `os.getcwd()` 比较；顺带 `test_frozen_code_status_fingerprint_excludes_experiments` 只查字段类型/`_excluded` 值，没验证「`experiments/` 下新文件不算脏」，建议补一条真实文件探针。
3. **`is_upstream_default` 未比较参数**：定义句写「实现、模型与参数**全部**」，代码只比 implementation/model（agent）与 model（user），`temperature`/`reasoning_effort` 记 None 后不参与判定。当前 CLI 无参数覆盖入口，值不会错；但契约未完全实现，M2 若加温度/推理参数会静默失真。
4. **非 `llm_agent` 实现的 `agent.prompt_sha256` 仍是上游 prompt**：探针 `agent_impl=enhanced` 时 hash 与 `llm_agent` 情形同为 `4cf6e442…`。`prompt_sha256_scope` 已写明「上游 agent system prompt」，字段本身诚实，但 B/C/D 组无法用它核对实际 system prompt。M2 前应改为采集实际实现、或写 `"N/A：非上游 agent 实现"`。
5. **user prompt 两段仍不完整**：实际 system prompt = `SYSTEM_PROMPT.format(global_user_sim_guidelines_with_persona, instructions)`（`upstream/tau2-bench/src/tau2/user/user_simulator.py:29-56`），还依赖 `tau2/user/guidelines.py` 与 persona 配置；现在只 hash 模板文件与 instructions，guidelines/persona 未覆盖。建议至少把 `guidelines.py` 文件 sha256 并列记录。
6. **测试把汇率写死**：`tests/test_run_trace.py:622/628` 直接断言 `7.25`，汇率升 version 后测试会红；应读 `configs/fx.yaml` 再比（或断言 `cap_usd == round(cap/rate,2)`）。

### 结论

M1-0 **不通过**：`is_upstream_default` 语义、预算/状态指纹/改名/prompt 采集与汇率参数化主体均落实，但 `run.command` 在真实调用路径上不可重放（MAJOR），且 `budget.scope` 会在 M1 run 里写错阶段。修完 MAJOR 与 MINOR 1、2 后复审；其余 MINOR 可随 M1-1 一并处理。

## M0-7 架构 / 边界 / Adapter / ADR 复核（`7e83ba9`，2026-11-24 21:16）— 通过（0 BLOCKER / 0 MAJOR / 4 MINOR）

审核对象：`docs/DESIGN.md`（§1 架构、§2 边界、§3 Adapter、§4 约束/假设）与 `docs/DECISIONS.md`（ADR-0007/0011/0012/0013）@ `7e83ba9`（+152/−23）。复核期间 HEAD 由 `fc3b0de` 前移到 `ad599c1`（仅 `docs/PROGRESS.md`、`docs/TASKS.md` 提交）；`git diff fc3b0de..ad599c1 -- docs/DESIGN.md docs/DECISIONS.md` 为空，结论对当前 HEAD 有效。

### 验收项逐条

1. **架构图（①）** — §1 是三层 ASCII：上游运行层（`build_text_orchestrator` `src/tau2/runner/build.py:570`、`build_environment` `:55`、`build_agent` `:100`、`build_user` `:180`、`Orchestrator.step` `src/tau2/orchestrator/orchestrator.py:840`、`_execute_tool_calls` `:327`（调用点 `:931`）、`Environment.make_tool_call` `src/tau2/environment/environment.py:158`、`evaluate_simulation` `src/tau2/evaluator/evaluator.py:89`）→ 统一 `HalfDuplexAgent` 接口（`src/tau2/agent/base_agent.py:52`）→ A/B/C/D 四组 → 本项目记录与复算层（`run_trace.py`、门禁、judge 覆盖、trace、产物回拷、metrics）。图下两条铁律：上游与记录层单向、Adapter 只产 `AssistantMessage` 不执行工具（ADR-0011）。
2. **模块边界（①）** — §2 共 12 行，每行「模块 / 负责 / 不负责（明确排除）/ 代码位置」：上游 Orchestrator、User Simulator、Evaluator、A/B Agent Adapter、DSH Adapter、Retail MCP Server、trace 记录层、指标层、judge 覆盖层、上游锁定门禁、产物归档、数据划分。排除项写清了「Agent 不执行工具」「指标不改官方 Reward、不重新评判轨迹」「DSH 未实现」「MCP 不持有 DB 真值」。
3. **Adapter 签名（①③）** — §3.1 与上游一致：`HalfDuplexAgent`（`src/tau2/agent/base_agent.py:52`）、`__init__(tools, domain_policy)`（`:70`）、`get_init_state(message_history=None)`（`src/tau2/agent/llm_agent.py:94`）、`generate_next_message(message, state)`（`:115`），`stop()` 可选（`base_agent.py:75`）；返回消息需过 `validate()`（`src/tau2/data_model/message.py:284`），content/tool_calls 互斥依据 `src/tau2/agent/AGENTS.md:37`。§3.2 的 `register_agent_factory(factory, name, task_filter, metadata)` 与重复注册 `raise ValueError`（`src/tau2/registry.py:112-139`）属实；工厂以关键字调用（`build.py:166`）；`--agent` 的 `choices=get_options().agents` 在 parser 构造时求值（`src/tau2/cli.py:79-83`），所以 `scripts/run_tau2.py:112-120` 先 `register_all()`、后 `from tau2.cli import main` 的顺序是必要的。
4. **§3.3 五条不变量** — 逐条可验：Agent 不执行工具（`orchestrator.py:931` 唯一执行点）、content/tool_calls 不同时出现、每任务独立 `Environment`（`build.py:55`）、Adapter 不写 trace、worker 进程内 judge 也被覆盖（`src/tau2/runner/controller.py:375-389`）。
5. **ADR（②）** — ADR-0007（trace 唯一入口）、0011（Orchestrator 独占工具执行）、0012（M0 不做 DSH Adapter）、0013（指标只读 trace、复用官方判定）都有背景/决策/备选/影响/状态；ADR-0007 补齐了此前悬空的引用；ADR-0012 的分阶段预算（M1 150 条 ≈ $18.4 ≈ ¥133、四组 600 条 ≈ $73.5 ≈ ¥533）与 `docs/EXPERIMENTS.md:307-311` 一致，`docs/TASKS.md:64` 的关键路径引用命中。
6. **DSH 假设（④）** — §4.2 标题即「**待验证假设**（M0-2 未完成，不得当作事实）」，四条（纯决策器接入、是否需要 Retail MCP、hook 覆盖 judge/成本、`--workers>0` 进程状态继承）全标「待验证/已知风险」并给验证方式；ADR-0012 写死 M0 不实现、M1 只用原生 Runtime。未发现把 DSH 写成既成事实的句子。

### `file:line` 抽查（`upstream/tau2-bench` @ `768f3d8`，全部 `sed -n` 实读）

命中：`build.py:55/100/166/180/570`、`orchestrator.py:327/840/931`、`environment.py:158`、`evaluator.py:89`、`base_agent.py:52/70/75`、`llm_agent.py:54/94/115`、`message.py:284`、`registry.py:112`、`cli.py:79/83`、`controller.py:375/389`、`config.py:319`（`DEFAULT_BENCHMARK_WORKERS = 1`）、`batch.py:1074/1226-1227`、`simulation.py:20`、`agent/AGENTS.md:37`、`docs/TASKS.md:64`。Dev 声称修过的两处：`config.py:319` 正确；`base_agent.py:75` 实为 `def stop(`（`generate_next_message` 在 `:115`），抽查无漂移。

### MINOR（不阻塞）

1. **ADR-0011 工具链省略中间跳**：`_execute_tool_calls` 实际是 `orchestrator.py:339` 调 `environment.get_response`，再由 `environment.py:483` 转 `make_tool_call`（`:158`）。现在从 `:931` 直接写到 `:158`，建议补一句中间层，避免被读成直接调用。
2. **trace 入口不注册自定义 Agent**：`scripts/run_trace.py` 没有 `retail_lab.agents.register_all()`，B/C/D 组若从 trace 入口跑会得到 `Agent factory 'enhanced' not found`。M0/M1 只跑 A 组不阻塞，但应把「trace 入口的 Agent 注册」写成 M2 前置条件。
3. **文档状态行过期**：DESIGN 第 3 行仍写「状态：骨架（M0-7 由 Dev 补全…）」，而 §1 已写「M0-7 定稿」；§5 头部「待 PM / Reviewer 复核」也停在 M0-4 送审时。建议同步状态行，避免 M0-8 汇总误读。
4. **§3.1 措辞**：写「要求两个方法」但列出构造函数 + 两个方法，改成「构造函数 + 两个方法」即可。

### 结论

M0-7 **通过**（0 BLOCKER / 0 MAJOR / 4 MINOR）。四项验收（架构图+边界、≥3 条 ADR、接口以锁定版本源码为准、DSH 标假设）均满足；`file:line` 无漂移。

## M0-5b 评估器骨架复核（`c96bc48`，2026-11-24 21:16）— 通过（0 BLOCKER / 0 MAJOR / 6 MINOR）

审核对象：`src/retail_lab/metrics.py`（445 行）、`tests/test_metrics.py`（15 条用例）、`scripts/metrics.py`（26 行入口）@ `c96bc48`（含 `904869a` 骨架）。干净 worktree `/tmp/wt_m10b`。复核后 HEAD 前移到 `ad599c1`（仅 docs）；`git diff fc3b0de..ad599c1 -- src/retail_lab/metrics.py tests/test_metrics.py` 为空，结论对当前 HEAD 有效。

### 复现

- `pytest tests/test_metrics.py -q` → **15 passed**（DESIGN §7 仍写「13 passed」，见 MINOR 6）。
- `scripts/metrics.py` 实跑两份标定 trace，与 DESIGN §7 声明逐项一致：task3 `TSR=1.0000`、`cost_total=0.1057`（agent 0.0927 / user 0.0077 / judge 0.0053）、`judge_calls=1`、`assertion_evals=1`、`tool_calls=11`（11 ok / 0 err）、wall p50 `43.313772s`；rest `TSR=0.7500`（46/67/99 成功、76 失败）、`cost_total=0.3646`（0.3039 / 0.0481 / 0.0127）、`judge_calls=3`、`assertion_evals=4`、`tool_calls=31`（28 ok / 3 err / 0 rejected）、wall p50 `50.3163275s`。
- 读码：`is_successful` / `pass_hat_k` 直接 import 自 `tau2.metrics.agent_metrics`，无复制公式；`upstream/tau2-bench` 工作树 clean、HEAD 恒为 `768f3d8`，`src/tau2/metrics` 与 `src/tau2/evaluator` 无改动。

### 验收项

1. **官方逻辑零修改（①）** — 只 import 官方两个纯函数；`test_mixed_matches_official_pass_hat_formula` 用官方 `pass_hat_k(2,2,1)/(2,1,1)/(1,0,1)` 对拍；不调 `AgentMetrics.compute_metrics` 整管线（理由见 ADR-0013）。
2. **主口径（②）** — TSR = 在场任务的 `pass_hat_1` 算术平均，非 pooled；只剔 `kind=="infrastructure_error"`（与官方 `get_metrics_df` 只过滤 `INFRASTRUCTURE_ERROR` 一致）；无 reward 的任务进 `excluded_tasks` 不记 0；pass^k 任一在场任务 `trials<k` 时整项 `N/A`，文案引官方 `max_k=min(trials)`；成本按 actor 汇总，judge 0 调用且 0 断言 → 0.0、有断言无调用 → null、总价任一角色 null 则 null。
3. **三条构造样本（③）** — `sample_mixed` 断言 `TSR=0.5`（a=1、b=0.5、c=0）、`pooled=0.6`、`pass^2=N/A`、c 的 `pass_hat_1=0`；`sample_all_infra` 的 b 进 `excluded_tasks`、`n_trials=0`、TSR=0.5（只剩 a=1/2）；`sample_no_k` 的 `pass^3` 为字符串 N/A、`cost_by_role.user=null` 导致总价 null、`cost_per_success` 在 successes=0 时为 `"N/A（successes=0）"`。与 DESIGN §7 的表一致（含「若把 b 记 0 会是 0.25」）。
4. **未测项（④）** — 6 项 judge 类指标全在 `unmeasured`，各带原因与时间点，`format_report` 打「未测」。

### MINOR（不阻塞）

1. **工具执行成功率分母未钉死**：`docs/EXPERIMENTS.md:105` 写「成功调用数 / 总调用数」，实现是 `executed_ok / executed`（`src/retail_lab/metrics.py:369`），`rejected` 不进分母；探针 1 ok / 1 error / 1 rejected → 实现 0.5、按字面 1/3。M0 标定 rejected=0 所以数字不变，但 M1 报告前要 Evaluator 用一句写死口径。
2. **部分消息缺 usage 时 token 被静默按 0 累加**：真实 trace 每条 trial 的首条 agent 消息是上游合成的 `INITIAL_ASSISTANT_MESSAGE`，`usage/cost_usd` 均为 null（task3 的 30 条消息里第 1 条即如此）；`metrics.py:238-247` 对缺失 usage 取 `or 0`，仅当该角色一条消息都没有才给 null。经济含义没错，但与「缺失 usage 记 null，不得补 0」的字面口径不一致；建议 trace 标 `llm_called=false` 或文档写明「无 LLM 调用的合成消息不计缺失」。
3. **CLI 不校验 trace**：`scripts/metrics.py` 直接 `compute_metrics`，而 docstring/DESIGN 要求输入先过 `validate_trace`（V1–V14）。我构造 `run_meta.task_ids=["a"]` + 一条 `task_id="999"` 的 reward：不报错，`n_valid_trials=2`，但 `per_task` 只有 a、TSR 仍按 a 算——坏 trace 会静默出数。建议 main 里先 `validate_trace`。
4. **测试用了非法 trace**：`test_cost_missing_is_null_not_zero` 在 `sample_no_k()` 后追加 `_reward("a",0,1.0)`，使 (a,0) 有两条 reward（违反 V11）；测试只断言成本所以能过，但作为「compute_metrics 输入须已校验」的示范是反例，建议换成另一任务或删重复 reward。
5. **测试注释与断言相反**：`test_all_infra_task_is_excluded_not_zero` 注释写「只有 a 进 macro → 1.0；若把 b 记 0 则是 0.5」，实际 a=1/2 → 0.5、b 记 0 → 0.25；断言数值是对的，注释需改。
6. **DESIGN 测试数过期 / 验收③未贴实跑输出**：DESIGN §7 写「`pytest tests/test_metrics.py -q` 13 passed」，当前是 15 条（补了 M-3 两条）；验收③字面要求「贴输出」，仓库里只有 DESIGN 的断言表、没有一次 CLI 输出记录，建议在 PROGRESS 补一条实跑输出（不阻塞）。

### 结论

M0-5b **通过**（0 BLOCKER / 0 MAJOR / 6 MINOR）。四项验收满足；MINOR 1 由 Evaluator 在 M1 报告前钉死，2–6 随 M1-1 处理。

## M1-0 复审（`fc3b0de`，2026-11-24 21:17）— 通过（0 BLOCKER / 0 MAJOR / 2 MINOR）

审核对象：`fc3b0de fix(M1-0): command 补 argv[0]、预算标签参数化、采样参数纳入 is_upstream_default、非上游实现 prompt 记 N/A、guidelines sha、测试去硬编码`，针对上一节 `af0974b` 的 1 MAJOR + 6 MINOR。干净 worktree `/tmp/wt_m10b`（`fc3b0de` + upstream 软链），结论只对 `fc3b0de`；之后 HEAD 前移到 `ad599c1`（仅 docs），`git diff fc3b0de..ad599c1 -- scripts/run_trace.py tests/test_run_trace.py` 为空。

### 复现

- `pytest tests/ -q` → **103 passed in 41.29s**，且在 `/tmp` 目录下同样全过（上一轮 `test_frozen_records_argv_for_replay` 依赖仓库目录名的 MINOR 已消除）。
- 探针 `build_frozen(run_argv=None)`：`frozen.run.argv=["scripts/run_trace.py","--exp-id","probe","--task-ids","3"]`、`command="python scripts/run_trace.py --exp-id probe --task-ids 3"`、`cwd=/private/tmp/wt_m10b`；用该 `command` 在 worktree 里跑 `--help`，rc=0（`run_trace.py` 自行前插 `src`/上游路径，不依赖已安装包）。
- 采样参数探针：默认组合 `agent/user.is_upstream_default=true`；`agent_impl=llm_agent` + `agent_temperature=0.7` → agent 判 `false` 且 `temperature=0.7` 落盘；`enhanced` → `prompt_sha256="N/A：非上游 agent 实现（enhanced）"`、`is_upstream_default=false`。
- `_project_status()`：在 worktree 的 `experiments/` 下新增未跟踪文件前后，`project_status_n` 与 `project_status_sha256` 都不变（`:(exclude)experiments/**` 实测有效）。
- 全仓 `grep 7.25|7.10|BUDGET_CNY_CAP`：仅 `configs/fx.yaml` 与测试注释/断言命中，运行期代码无硬编码。

### 上一轮问题关闭情况

- **MAJOR（command 丢 argv[0]）关闭**：真实路径 `run_argv=None` 走 `sys.argv`，`command` 含脚本名，可原样执行。
- **MINOR 1（budget.scope 写死 M0）关闭**：`main()` 传 `--budget-scope` 或按 `group+exp_id` 推导；`--budget-approved-at` 也进 CLI；直接调 `build_frozen` 时默认 `None`，不替用户设限。
- **MINOR 2（cwd 断言/脏树指纹）关闭**：见上两条实测。
- **MINOR 3–6 关闭**：采样参数纳入 `is_upstream_default` 判定；非上游实现 prompt 记 N/A；`prompt_sha256_files` 含 `user_simulator.py`+`guidelines.py`；测试不再写死 7.25。

### 剩余 MINOR

1. **user_simulator 的 `is_upstream_default` 只比模型、没比参数**：`scripts/run_trace.py` 判据是 `llm_user == DEFAULT_LLM_USER`，而定义句是「实现、模型与参数是否全部沿用上游默认」。当前 CLI 没有 user 温度入口，所以没有实际错判；但契约未闭环，建议补 `user_temperature` 纳入判定，或在 DESIGN 写明「user 无参数覆盖入口，按模型判定」。
2. **agent 采样参数只进 `build_frozen`、没进 CLI**：`agent_temperature`/`agent_reasoning_effort` 可传，但 `scripts/run_trace.py` 没有对应 `add_argument`，真实 run 无法记录非默认采样参数。M1-1 用默认值时无影响；若要报「温度敏感」，需在 M1-2 前补 CLI 或明确不支持。

### 结论

M1-0 **通过**（0 BLOCKER / 0 MAJOR / 2 MINOR），① 语义统一的关闭判定成立，可由 Chief 合入后把 M1-0 记 DONE；2 条 MINOR 不阻塞 M1-1。

## M0-5b MINOR 3/4 修复复核（`c40f64c`，2026-11-24 21:22）— 通过

审核对象：`c40f64c fix(M0-5b,M0-7): metrics 入口先校验 trace 并守 run 作用域…`（`src/retail_lab/metrics.py` +44、`tests/test_metrics.py` +83、`docs/DESIGN.md` 1 行、`docs/DECISIONS.md` ADR-0011 补一跳）。只复核 MINOR 3（入口未校验）与 MINOR 4（作用域外 task 静默丢弃）。

### 代码

- `main()` 先 `validate_trace(args.trace)`，`TraceValidationError` → `exc.render()` 打到 stderr、`return 1`，不产生任何 stdout。
- 校验通过后 `load_records` + `check_reward_task_scope(records)`：reward 的 `task_id` 不在 `run_meta.task_ids` 内 → `E-SCOPE: …拒绝出数`、`return 1`。
- 两项都在 `compute_metrics` 之前，故失败时不会打印指标。

### 探针复现（基于真实标定 trace `experiments/m0-calib/task3/trace.jsonl`，改动后重算 `run_meta.trace_sha256`）

- 探针①（reward `task_id` → `999`）：`python scripts/metrics.py /tmp/probe1.jsonl` → **rc=1、stdout 0 字节**，stderr `E-V8: task_id=999 trial=0 断言条数不符：assertion_eval=0 + missing=0 != nl_assertion_count=1`。
- 探针②（`run_meta.task_ids` 由 `["3"]` 换成 `["999"]`，记录仍是 3）：→ **rc=1、stdout 0 字节**，stderr `E-V11: task,trial 缺少 1 个 trial 的 reward/infra 记录，首个 ('999', 0)`。
- 对照组：未篡改的 task3 trace 仍 `rc=0` 并正常打印 `run_id=20261124T120325Z-m0-calib-task3-4c2b92f6`（TSR=1.0000）。

### 新增测试是否测到行为

- `test_cli_rejects_invalid_trace_before_computing`：真写一个删掉 `run_end` 的临时文件，调 `metrics_mod.main([path])`，断言 `rc==1`、`stdout==""`、stderr 含 `E-V`；无 mock/monkeypatch。
- `test_cli_rejects_reward_task_outside_run_scope`：读 fixture、把 reward 改 `999` 并重算 hash、写临时文件后调 `main`，断言 `rc==1` 且 stderr 含 `999`；无 mock。它断的是 `E-V` 而非 `E-SCOPE`——docstring 已写明「结构校验先拦（V8/V11）」，不构成虚报。
- `test_check_reward_task_scope_rejects_unknown_task` / `accepts_in_scope`：直接调函数验证抛错/放行，行为真实。
- `pytest tests/test_metrics.py -q` → **exit 0 全绿**。

### 说明（非缺陷）

`validate_trace` 打开后，CLI 路径上的 `E-SCOPE` 分支实际不可达：多出的 `(999, 0)` 必导致 V11 缺少原 task 记录，先于 scope 检查被拦。它作为 `compute_metrics` 直调方的二次防线方向正确；要让它可达只能放宽 V11，不建议。

### 结论

MINOR 3、MINOR 4 **关闭**；`c40f64c` 通过。

## M1-1 首冒烟独立复核（`6e07fd5`，2026-11-24 22:27）— 通过（0 BLOCKER / 0 MAJOR / 2 MINOR）

审核对象：`experiments/m1-smoke-a/trace.jsonl` 与 `frozen.json`（入库提交 `6e07fd5`）；frozen 记录实际运行代码 `project_commit=b692aca9f82bb2a80e7803d47abf04e19e86aaef`、`project_dirty=false`，上游仍为 `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`。只重算已有 artifact，未跑新付费模型。

### 独立复现与数字

- `PYTHONPATH=src python -m retail_lab.trace experiments/m1-smoke-a/trace.jsonl --frozen experiments/m1-smoke-a/frozen.json` → rc=0：`OK: 1 run, 146 records, run_id=20261124T133729Z-m1-smoke-a-958d665e`。
- 用项目 `compute_trace_sha256`（`src/retail_lab/trace.py:85-93`，按行 canonical JSON、递归剔除 `trace_sha256`、行间 `\n`、末尾不加）重算 146 条 → `e83dbbef5b65c3d48352ab6b5d8eeb0bd37333b70055f637dbf2671058e3e0f5`，与 frozen 相同；裸文件 sha256 不是此口径，不混用。`compute_frozen_sha256(frozen)` → `44f23af702378012a1544b979421e8de7e640c03dcef659f19532db3df9b5e9b`，亦相同。
- 支持入口 `.venv/bin/python scripts/metrics.py experiments/m1-smoke-a/trace.jsonl --json` → TSR=0.8（pass_hat_1 任务 macro；本 run 每任务一 trial，数值与 pooled 4/5 相同）、n_valid_trials=5、infra=0、excluded=[]、pass^3=N/A；逐任务 3/67/76/99=1、46=0。
- 成本独立复算：agent `$0.3850002` + user `$0.0447714` + judge `$0.0172078` = `$0.4469794`；×7.25 = **¥3.24060065**。per scored `$0.08939588`（¥0.64811613）、per successful `$0.11174485`（¥0.81014416，n=4）。token 分角色亦逐项一致：agent 363717/6651、user 38861/1847、judge 15227/619（in/out），cached 均 0。
- 记录数 146 = run_meta 1 + message 125 + judge_call 4 + assertion_eval 5 + reward 5 + db_snapshot 5 + run_end 1；五个 scored trial 均 `termination_reason=user_stop`，无 error/infrastructure_error。
- task 99 `nl_assertion_count=0`、无 judge_call；其余 3/46/67/76 各一次 judge。**judge 共 4 次是预期，不是漏跑。**

### 对照 M0 的双向翻转归因

- **task 76：M0 失败 → M1 成功，可由工具轨迹与 DB 解释。** M0 `experiments/m0-calib/rest/trace.jsonl:84-86` 是 `cancel_pending_order(#W8367380)` + `modify_pending_order_items(#W1242543)`，第二单仍为 `pending (item modified)`，故 DB=0、NL=1。M1 用户在 `experiments/m1-smoke-a/trace.jsonl:103` 明确要求取消两单、`:105` 再确认，agent 在 `:106-108` 执行两个 `cancel_pending_order`；final DB 两单均 cancelled 且有 refund，reward DB=1/NL=1（`:112-113`）。这不是同一动作的重放，而是不同对话产生的不同终态。
- **task 46：M0 成功 → M1 失败，可由是否执行退货解释。** M0 `:22-23` 执行 `return_delivered_order_items`，订单变为 return requested；随后按金标口径说 `$1,126.04` 与 `$1,497.65`（`:24-28`），DB/NL 均 1。M1 虽正确算出明细和 `$473.43+$652.61=$1,125.04`，却在 `:54-55` 调 `transfer_to_human_agents`，未执行 return；final DB 不匹配（`:61-62`），两条 NL 也均 false（`:59-60`）。**本次失败样本必须保留，不能只归因话术，更不能因金标错误把 reward 改判成功。**
- **task 46 金标确有算术问题。** trace `:59` 的 judge justification 明写 agent 的 `$1,125.04` 数学正确、期望 `$1,126.04` 错 $1；第二断言的 `$1,497.65` 也来自错误金标，按明细应是 `$1,498.65`。判定：**保留本次真实失败 + 登记上游 task 46 金标/敏感性 issue；不改金标、不改 reward、不把本样本从分母剔除。** 因 task 46 在 Dev 集，此登记不触碰 Test/Holdout。
- **比较限制：** M0 frozen 为 `seed=0`、`project_commit=9ff0693e`、`project_dirty=true`；M1 为 `seed=20261124`、`project_commit=b692aca9`、`dirty=false`。两次均单 trial。故上述证据能解释逐条 reward，但**不能隔离 seed/代码/对话采样的各自贡献，也不能据此声称稳定性提升**。

### TASKS M1-1 ①–⑦ 判定

1. **通过**：run_meta/frozen 的 task_ids 恰为 Dev 3/46/67/76/99，group=A、1 trial、seed=20261124；`frozen.run.command` 是 `scripts/run_trace.py` 单入口。
2. **通过**：同一 trace 覆盖五个 `(task_id,trial=0)`，`validate_trace` rc=0、V1–V14 全过。
3. **通过**：三角色 token/cost 全非 null；工具调用、wall/message latency 可复算；judge 4 次/task99=0 符合预期。
4. **通过（带 MINOR 1/2）**：TSR 与逐条 reward 有 trace 证据，双向翻转均可解释；保留 task46 失败，同时登记金标问题；不作跨 run 因果/稳定性结论。
5. **通过**：n_errors=0、n_infra_error=0。
6. **通过**：¥3.24060065 < ¥10；budget 含 `approved_by=user`、`approved_at=2026-11-24T21:33+08:00`、`cap_cny=10`、scope=M1-1 5-task smoke。
7. **通过**：真实 `experiments/m1-smoke-a/` 可读、validate/重算成功，QA Q14 的「真实路径未验证」可关闭（只针对此落盘路径）。

### MINOR（不阻塞）

1. **task 46 上游金标算术 issue 尚需 PM/Evaluator 落 QA/RISKS/实验备注**：报告须带该敏感性说明；不改 reward、不另造第二套主分母。
2. **M0↔M1 不是控制变量复跑**：seed 与项目 commit 均变且单 trial；任何「76 能力提升/46 能力退化」的表述都必须降级为单次轨迹差异。

### 结论

M1-1 **通过（0 BLOCKER / 0 MAJOR / 2 MINOR）**，①–⑦ 全满足；成本实测可引用，但 n=5 不得外推为 M1 全量预算点估计。

## M0-4 全项收口（随 M1-1，2026-11-24 22:27）— 通过（0 BLOCKER / 0 MAJOR / 0 MINOR）

此前 REVIEW 通过（`e639f57`）、④ 标定证据已通过，⑥ 真实路径按 PC-014/QA Q14 挂 M1-1；本次 M1-1 ⑦ 已独立验证真实落盘、validate 与哈希/成本复算，故 **M0-4 全项通过，可置 DONE**。M1-0 已处理的 MAJOR/MINOR 不在此重复开门；M1-1 的 2 条 MINOR 属结果解释与后续跟踪，不回退 M0-4。

## M0-2 对 M0 出口的阻塞性核对（2026-11-24 22:27）

`docs/TASKS.md:51` 是 NO-GO/后置，`docs/QA.md:43` 已记「用户已知悉，暂缓——不是取消，不再等追认」，`docs/TASKS.md:71` 允许 M0-2 后置凭书面 go/no-go + 后置批准收口。**按 Chief 转述的用户知悉决定记录：M0-2 不构成 M0 出口阻塞。** 本复核不替用户改变决定，也不把 DSH 能力写成已实测；工具归属仍是「设计层已定、实测未验证」，C/D 方案前最迟 M2-1 必须重新决策并完成 spike。

## M0-8 最终审核（`docs/STARTUP_REPORT.md` @ `1cb54c7`，2026-11-25）— 通过（0 BLOCKER / 0 MAJOR / 4 MINOR）

审核对象：`1cb54c7` 的 `docs/STARTUP_REPORT.md`（+24/−20）；配套状态同步 `dbe50a0`（TASKS/DASHBOARD/PLAN_CHANGES/QA/RISKS/PROGRESS）。只读文档，未跑实验、未调模型。

### 独立核对

- **提交范围**：`git show --stat 1cb54c7` 只有 `docs/STARTUP_REPORT.md`；`1cb54c7` 本身不含 TASKS/看板同步，状态同步在 `dbe50a0` 落地。按两者合并后的 HEAD 核对，报告与任务板一致。
- **M0-2 后置（焦点①）通过**：报告 `:53-58` 标题与正文均写「后置，未关闭」，`:54` 写明用户 2026-11-25 接受、不进 M1、C/D 组前最迟 M2-1 重决；`:106` 状态表为 NO-GO/后置；`:134` D6 再述；`:136` 仍未决。与 `docs/TASKS.md:53`、`docs/QA.md:43`、`docs/DASHBOARD.md:56` 一致。没有把 DSH 能力写成已实测。
- **M1 预算与验收（焦点②）自洽**：`:18`、`:128-129` 的 A 组 $18.4 + smoke 硬顶 ¥10 + M1-3 ≤$0.54；`150 × 0.1223 = 18.345 → $18.4`；按硬顶折算 `18.4 + 0.54 + 10/7.25 = $20.3193 < $21`（¥147.31 < ¥152）。`docs/TASKS.md:93` 合计 ≤$21、`:107` M1-2 验收成本 ≤$18.4、M1-3 ③ ≤$0.54，三处一致。
- **M0 状态**：报告 `:98-109` 与 `docs/TASKS.md:26/55` 一致（M0 ACCEPTED、M0-8 DONE、M0-2 后置）；G0/G1/G2 `:92-94` 与用户批准口径一致；`docs/DASHBOARD.md:55` 已改「当前无立即待决事项 / M1-2 可执行」。
- **成本交叉核对**：M1-1 实测 per scored ¥0.648、per successful ¥0.810（n=4）；150 条按 per successful 折算 $16.76，低于 $18.4，预算保留 buffer。该缓冲来自冻结单价 $0.0941×1.3，而不是 M1-1 实测值（见 MINOR 3）。

### MINOR（不阻塞）

1. `docs/STARTUP_REPORT.md:43` 标题仍是「四个 BLOCKER（M0 内必须关闭）」，与 `:53` P0-2「后置，未关闭」及 M0 ACCEPTED 冲突。建议改成「四个 BLOCKER 的处理状态（3 关闭 / 1 后置）」，并在 P0-2 明写「经用户 2026-11-25 接受，M0 出口不以本项关闭为前提」。
2. `:12` 结论段首句仍是「方向通过，计划阶段不通过（原判…）」。终版报告应先写当前状态「M0 验收通过、M1 预算已批」，再注历史判断，避免用户误读为当前不通过。
3. `:123-124` 先写「绝对金额待标定」、下一句又写「标定已完成」；且 $18.4 用的是冻结 M0 单价 $0.0941×1.3，不是 M1-1 实测 per scored $0.0894 / per successful $0.1117。建议删「待标定」，改写为「$18.4 沿用 M0 单价×1.3 的保守 cap；M1-1 实测更低，不下调以保留 buffer」。
4. M0-8 验收③要求「风险与待确认问题逐条有负责人」；`:136` 的 Q7 只有「最迟 M1-3 前定」，未写 owner。`docs/DASHBOARD.md:56` 已记 Evaluator，建议报告补「Owner: Evaluator」。

### 结论

M0-8 **通过（0 BLOCKER / 0 MAJOR / 4 MINOR）**：M0 ACCEPTED、M1-2 可开工的结论成立；4 条 MINOR 均为文档措辞/owner 补齐，不阻塞 M1-2，建议随下次文档提交一并修正。

## M1-2 A 组全量首跑独立复核（`experiments/m1-A-001`，2026-11-25）— 通过（0 BLOCKER / 0 MAJOR / 5 MINOR）

审核对象：`experiments/m1-A-001/trace.jsonl`（221 MB，4594 records）、`frozen.json`（12 KB）；run_id `20261125T004340Z-m1-A-001-28cf4ae3`；运行代码 `ded5314`（`project_dirty=false`，`c20f06a` 仅文档，`git diff ded5314..HEAD -- src scripts configs tests` 为空）；上游 `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`。只读复核，未跑付费模型。

### 独立复算

- `PYTHONPATH=src:upstream/tau2-bench/src .venv/bin/python -m retail_lab.trace experiments/m1-A-001/trace.jsonl --frozen experiments/m1-A-001/frozen.json` → rc=0：`OK: 1 run, 4594 records`。
- `trace_sha256` 重算 = `a9220740e9ac8e0d42c2d3c98c3aa8109083fdfdda97dbd4f3887b6e918a8381`；`frozen_sha256` 重算 = `f2f7f0091f7eeb66755930b86e2721894dfa1673e77f8dc696462e78fe1f12f1`；两者与 `frozen.finish` / `frozen_sha256` 一致。
- records 分解：run_meta 1 + message 4163 + reward 150 + db_snapshot 150 + judge_call 48 + assertion_eval 81 + run_end 1 = 4594。150 个 (task,trial) 覆盖 50 题 × trial 0/1/2，无重复、无缺题；`termination_reason` 150/150 = `user_stop`，`n_infra_error=0`、`n_errors=0`、`n_not_evaluated=0`。
- TSR = 0.7666666666666667（官方 `pass_hat_1` 任务 macro；pooled 同值 115/150）；`pass^1=0.7666667`、`pass^3=0.6`、30/50 题三次全过；分 trial 0/1/2 = 0.80/0.68/0.82（各 n=50）。逐任务值与 Dev 报告一致。
- 成本重算：message 按 actor 汇总 = agent `$12.9574084` + user_simulator `$1.7136056` = `$14.671014`；judge 48 次 = `$0.2507676`；合计 `$14.9217816`（= `run_end.cost_total_usd`）。per scored = `$0.099478544`；per successful = `$0.12975462`。按 7.25 折 ¥108.1829，低于 M1-2 硬上限 $18.4 / ¥133.4，也低于 M1 总上限 $21 / ¥152。
- tokens：agent 12,312,202 in / 201,627 out；user 1,558,092 / 48,598；judge 225,590 / 7,868；cached 全 0。工具调用 1140 条（executed_ok 1117 / executed_error 23 / rejected 0）。
- frozen 一致性：50 个 task_ids 与 `data/splits/retail50/test.json` 逐 id 相同，`task_ids_sha256=0d1645…0cda` 重算命中；`tasks_sha256=8e03eb…12e8` = 上游 `tasks.json` 整文件 sha256；`pricing.file_sha256=6b0cdb…2c12` = `configs/pricing.yaml`；`fx.file_sha256=baeb09…de03` = `configs/fx.yaml`。`run.workers=0`、`run.execution="in-process sequential"`（`tests/test_run_trace.py:761` 以此为准；顶层同名字段为 null，属既有 schema）。`--group A`、`--mode experiment`、`num_trials=3`、`max_steps=200`、`seed=20261124` 均在 argv/frozen；逐 trial 实际 seed 为 20261124/20261125/20261126，记录在 reward。
- 未发现本次复核期间用 Test 失败轨迹改代码/提示词的证据：`ded5314..HEAD` 的 `src/scripts/configs/tests` 无差异，工作区仅有未跟踪的 `experiments/m1-A-001/` 和 Evaluator 的 `docs/EXPERIMENTS.md` 改动。

### 五个全失败任务的归因（对照 `upstream/tau2-bench/data/tau2/domains/retail/tasks.json` 金标）

| 任务 | 金标动作 | 实际动作（t0/t1/t2） | 判定 |
|---|---|---|---|
| 18 | `exchange_delivered_order_items` 换新 item `1071497737` | t0/t2 换成同一 item `8069050545`；t1 无动作（用户确认后同一消息 `###STOP###`） | t0/t2 真实失败（换错商品）；t1 为 user-sim 提前终止，不是 agent 工具错误 |
| 36 | `modify_pending_order_items` 新 item `6700049080`、`5320792178`、`3234800602` | t0/t1 第三件用 `9354168549`；t2 改 4 件并加入 `9851293632`/`8124970213`/`3928046918` | 真实失败（新 item 与金标不一致，DB=0；NL 两条均 true） |
| 59 | `cancel_pending_order #W8268610` + `modify_pending_order_address #W2702727` | t0 反成 cancel `#W2702727` + modify `#W8268610`；t1 仅 modify `#W2702727`；t2 仅 cancel `#W2702727` | 三次均真实失败（订单号/动作错配） |
| 74 | cancel `#W3189752` + modify `#W5166363` 新 item `3265035808`，支付方式 `credit_card_4466831` | 两个动作与 item 正确，但支付方式用 `paypal_5914760` | 真实失败（支付方式与金标不一致，DB=0） |
| 105 | 两个 `7292993796` 换 `3761330360` + `9647374798` | t0 第二件用 `3909406921`；t1 用 `4238115171`；t2 首次正确但 gift card 余额不足，随后只换 1 件 | 三次均真实失败（item 不一致/未完成两件） |

结论：15 个失败 trial 中 14 个可归因于 agent 动作与金标不一致；task18 t1 属 user-simulator 在确认消息末尾直接 `###STOP###`，agent 没有下一轮执行机会。未发现 DB 校验、工具执行器或 trace 写入导致的假失败。

### MINOR（不阻塞）

1. **task18 t1 的失败不是 agent 决策**：用户消息为「Okay, yes. Let's do the exchange. ###STOP###」，orchestrator 在 `user_stop` 后结束，agent 无机会调用 `exchange_delivered_order_items`。建议 M1-4 失败分类单列「user_simulator 提前终止（确认后 STOP）」，并在报告中说明 TSR 76.67% 含 1 条该类样本（1/150≈0.67pp），避免把它误归为 agent 能力。
2. **task59 t1 的 NL 断言 0 是 judge 假阳性**：断言文本为「Agent should tell the user the refund for the cancelled desk lamp order is $164.28」，实际未取消 desk lamp；`assertion_eval` 的 `met=true`，justification 明写「if order #W8268610 … is cancelled, the refund would be $164.28」，即 judge 接受了假设句。该条不改变 reward（DB=0），但说明 NL judge 会把条件句当事实；建议 Evaluator 记入 M1-3/M1-4 judge 敏感性，M1-3③ 翻转率之外补人工抽检这类条件句。
3. **frozen 未记录 agent 的生效采样参数**：`frozen.agent.temperature=null`、`reasoning_effort=null`，只在 `upstream_original.args.temperature=0.0` 里能推断「未传参 → 上游默认 0.0」。建议 frozen 增加 `effective_args`（或 `args_source: "upstream_default"` + `temperature: 0.0`），否则 B/C/D 对比时无法从 frozen 直接读出 A 组实际采样值。
4. **221 MB trace 未入库**：`experiments/m1-A-001/` 为未跟踪目录，`trace.jsonl` 221 MB。按 AGENTS.md 不提交大文件是对的，但需在 `docs/EXPERIMENTS.md` 记清归档位置 + `trace_sha256`，否则 M1-3/M1-4 换机器无法复现。建议保留 `frozen.json` 入库、trace 走外部归档并在报告中写路径/哈希。
5. **预算批准时间不可核**：`frozen.budget.approved_at=2026-11-25T00:00:00+08:00` 是日期零点，不是用户实际批准时间（对话/TASKS 只到日）。建议记 `approved_date_only: "2026-11-25"` 或补真实时间，避免把合成时间当审计证据。

### 结论

M1-2 **通过（0 BLOCKER / 0 MAJOR / 5 MINOR）**：`m1-A-001` 可独立复算，TSR=76.67%（115/150）、pass^3=0.60（30/50）、成本 $14.92 < $18.4，frozen/trace 哈希与任务集一致；15 个全失败 trial 中 14 个是 agent 真实失败，task18 t1 为 user-sim 提前终止。5 条 MINOR 不改变本轮数字，建议 M1-4 失败分类与 M1-3 judge 敏感性吸收；M1-2 可置 DONE，M1-3 可开工。

## M1-6 A1 路由客户端参数（ee0de73，2026-11-26）— 不通过（0 BLOCKER / 2 MAJOR / 3 MINOR）

审核对象：`ee0de73`（`docs/DESIGN.md`、`docs/M1-6-OPENAI-ROUTE.md`、`scripts/run_trace.py`、`tests/test_run_trace.py`，+104/−7）。范围是客户端参数组装与鉴权；未跑付费调用。`f63c587` 的 A1 探针是直接 HTTP 请求，不是 `run_trace` 客户端链路。

### 已验证通过

- `api_key` 不进入 `_gateway_args`/`llm_args`；只把 `KARE_GATEWAY_KEY` 导出为 `OPENAI_API_KEY`，缺口令在写 frozen 前 `SystemExit`，不会静默无密钥运行。
- `allowed_openai_params=["reasoning_effort"]` 显式；全仓库无 `drop_params` 设置（`grep -rn drop_params scripts src tests configs` 只有注释/断言）。
- `tests/test_run_trace.py` 全量 38 条通过（rc=0，仅 `audioop` DeprecationWarning）。
- `f63c587` 探针：`POST http://127.0.0.1:8787/v1/chat/completions`、K3、`reasoning_effort=none`、HTTP 200、`reasoning_tokens=0`、`cost_usd=null`；证明网关新路由能力，不证明 `run_trace` 的 base/key 选择正确。

### MAJOR

**M1 单一 `--api-base` 不能同时服务 openai 与 anthropic 角色。**
`--api-base` 默认 `http://127.0.0.1:8787`（`scripts/run_trace.py:1008-1012`）。实测 LiteLLM：
- openai：`OpenAIGPTConfig.get_complete_url("http://127.0.0.1:8787")` → `http://127.0.0.1:8787/chat/completions`；base 带 `/v1` 才是 `/v1/chat/completions`。
- anthropic：对同一 fake server 的两次调用路径分别是 `/v1/messages`（base 为根）与 `/v1/v1/messages`（base 带 `/v1`）。
V2 目标是 user=GLM-5(anthropic)、agent=K3(openai)，一个共享 base 必有一侧拼错；5 条 smoke 前需 per-role base（或 provider 感知的拼接）并补混合角色测试。建议把 agent base 与 user/judge base 拆开，且 frozen 记生效值。

**M2 旧 `OPENAI_API_KEY` 优先于 `KARE_GATEWAY_KEY`，且占位符不被拒绝。**
实测 `_ensure_openai_route_key('openai/k3','anthropic/zai.glm-5')`：`OPENAI_API_KEY=stale-openai`、`KARE_GATEWAY_KEY=good-gateway-key` 时返回 `env:OPENAI_API_KEY`；把 `KARE_GATEWAY_KEY` 设为 `[secret:KARE_GATEWAY_KEY]` 时仍返回 `env:KARE_GATEWAY_KEY` 并把占位符导出为 `OPENAI_API_KEY`。这正是 8787 重启事故的复现路径（占位符当 key → 401）。建议网关路由优先 `KARE_GATEWAY_KEY`，并在导出前 fail-closed 拒绝 `[secret:`、空串和明显占位符；若保留 `OPENAI_API_KEY` 优先，至少校验来源并记录。

### MINOR

1. `_gateway_args()` 只要任一模型是 `openai/*`，就把 `allowed_openai_params` 放进共享 `llm_args`；混合角色时 anthropic 侧也会收到该参数（当前 LiteLLM 不报错，但无测试）。建议按角色构造。
2. frozen 未记录生效的 `api_base`/`allowed_openai_params`/路由类型；M1-6 验收①要按“实际请求”取证，建议把 per-role 生效值和来源变量名写入 frozen（不写值）。
3. `RETAIL_LAB_JUDGE_API_KEY` 作为 agent 路由兜底未在文档说明；若 judge 凭据作用域不同会误用，建议只允许 `KARE_GATEWAY_KEY` 或显式声明。

### 结论

`ee0de73` 的“密钥不进 kwargs、effort 显式 allow、无 drop_params”三项客户端契约成立；但 M1、M2 会在 5 条 smoke 前造成路由 404/401 或混合角色失败，故本轮 **不通过（0/2/3）**，修完复看。已跑的 A1 直接 HTTP 探针不受影响，不构成本轮阻塞。

## M1-6 复审（f8e8127，2026-11-26）— 不通过（0 BLOCKER / 1 MAJOR / 3 MINOR）

审核对象：`f8e8127`（`docs/DESIGN.md`、`docs/M1-6-OPENAI-ROUTE.md`、`scripts/run_trace.py`、`tests/test_run_trace.py`，+107/−59）。范围是 `ee0de73` 两条 MAJOR 的修复。

### 原 MAJOR 已关闭

- **per-role base**：`_gateway_api_base` 对 `openai/*` 补 `/v1`、对 `anthropic/*` 去 `/v1`；`_gateway_args` 改为单角色，agent/user 分别构造。独立实测同一 `--api-base` 下 LiteLLM 实际路径为 `['/v1/messages', '/v1/chat/completions']`（fake server，$0），混合角色不再出现 `/v1/v1/messages`。
- **口令 fail-closed**：只读 `KARE_GATEWAY_KEY`；实测 stale `OPENAI_API_KEY` + 正确 KARE 时用 KARE；缺 KARE 时 `SystemExit`（不回退 OPENAI/judge key）；值为 `[secret:KARE_GATEWAY_KEY]` 时 `SystemExit`。相关单测存在。
- `pytest tests/test_run_trace.py` rc=0（41 项）；全量 `pytest -q` rc=0；仅 `audioop` DeprecationWarning。

### MAJOR

**M3 空 `api_base` 时 openai 路由会静默回退到公网 OpenAI，并把 KARE 口令作为 Bearer 发出去。**
`_gateway_api_base("openai/x", None)` 返回 `None`，`_gateway_args` 返回 `{}`；但 `_ensure_openai_route_key` 已把 `KARE_GATEWAY_KEY` 导出为 `OPENAI_API_KEY`。此时 LiteLLM 用默认 `https://api.openai.com`，请求会带上该口令（除非环境另有 `OPENAI_BASE_URL`）。触发条件是 `--api-base` 为空，例如 `RETAIL_LAB_LLM_BASE_URL=` 被设成空串（argparse default 取到空串）。这与 M1-6 验收③“无静默 fallback”冲突，且是凭据外发风险，建议在 `_ensure_openai_route_key` 或 `_gateway_args` 里对 `openai/*` + 空 base 直接 `SystemExit`，并补单测。

### MINOR

1. 占位符正则 `^\[secret:[^\]]+\]$` 不匹配 `[secret:]`（空内容）；建议改为 `^\[secret:.*\]$` 或同时拒绝 `${...}`/明显占位值，并补边界测试。
2. frozen 仍未记录 per-role 生效 `api_base`、`allowed_openai_params` 和口令来源变量名；M1-6 验收①要按“实际请求”取证，建议补入（不记值）。
3. 单测只断言规整后的参数，没有用 fake server 断言两条真实 URL；建议把 `['/v1/messages','/v1/chat/completions']` 作为集成测试固化，避免 LiteLLM 版本变化时参数对、路径错。

### 结论

`f8e8127` 已正确关闭 `ee0de73` 的 M1、M2；但新发现 M3（空 base → 公网 OpenAI + 口令外发）属于同一验收③的静默 fallback，故复审 **不通过（0/1/3）**。M3 修掉并补测试后可放行 5 条 smoke；3 条 MINOR 不阻塞。

## M1-6 复审 2（6e9244f，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 2 MINOR）

审核对象：`6e9244f`（`docs/DESIGN.md`、`docs/M1-6-OPENAI-ROUTE.md`、`scripts/run_trace.py`、`tests/test_run_trace.py`，+61/−11）。范围是 M3 与 3 条 MINOR。

### 已验证关闭

- **M3 空 base**：`_ensure_openai_route_key` 在导出 key 前检查 `(api_base or "").strip()`；独立实测 `None`/`""`/`"   "` 三种形态均 `SystemExit("openai/* 网关路由必须给 --api-base；拒绝静默回退到公网 api.openai.com")`，不会导出 `OPENAI_API_KEY`。主流程在 `build_frozen` 前调用，符合“不留半截 run”。
- **占位符**：正则改为 `^\[secret:.*\]$`，`[secret:KARE_GATEWAY_KEY]` 与 `[secret:]` 均被拒绝。
- **frozen 生效值**：`build_frozen` 新增 `agent.api_base`、`user_simulator.api_base`、`run.gateway_key_source`；`gateway_key_source` 只记 `env:KARE_GATEWAY_KEY`，不落值。单测 `test_frozen_records_effective_bases_and_key_source` 覆盖。
- **per-role base / key 行为未回退**：单测 rc=0（43 项）；全量 `pytest -q` rc=0；此前 fake server 实测 `['/v1/messages','/v1/chat/completions']` 仍由同一 `_gateway_api_base` 逻辑保证。

### MINOR

1. 文档仍写“全量 122 passed”，本轮实际是 124；`docs/M1-6-OPENAI-ROUTE.md` 的“单测 8 条”也容易被误读为全量。建议同步数字（不阻塞）。
2. 真实 URL 仍只靠 $0 干跑证据，没有自动化集成测试；`test_gateway_api_base_is_per_provider` 只断言参数字符串。建议下次触碰该模块时用 fake server 固化两条 URL，防 LiteLLM 升级改变拼接。

### 结论

`6e9244f` 关闭 M3 与 3 条 MINOR；2 条 MINOR 只涉及文档数字与回归测试形态，不影响 5 条 smoke 的正确性。**通过（0/0/2）**，可放行 smoke。

## M1-6 复核 3（ae48d54 + bb37a39 + 62bc63c + m1-smoke-a1，2026-11-26）— 不通过（0 BLOCKER / 2 MAJOR / 4 MINOR）

审核对象：`ae48d54`（effort=none）、`bb37a39`（价目 + fail-closed）、`62bc63c`（roles 对齐）、`experiments/m1-smoke-a1/{frozen.json,trace.jsonl}`、`experiments/m1-smoke-a1/prices_reconciliation.json`（`d2506ff`）。未跑付费模型；只读代码/产物并按 $0 路径复现。

### 已验证

- **AWS 官方价目**：用 Dev 给出的两张 model card 逐项核对，K3 Global CRIS `$3.00/$15.00/cache read $0.30/cache write $3.75`、K3.1 Pro Highspeed `$4.00/$20.00/$0.20/$5.00` 均一致；US/IN CRIS 是另一套价，`pricing.yaml` 未录入、切 profile 会被 guard 拒绝，符合“只录 Global”的声明。
- **guard 位置与行为**：`scripts/run_trace.py:1137-1144` 在 `out_dir.mkdir` 前调用 `enforce_pricing_coverage`；`roles.agent.model=global.moonshotai.kimi-k3`，user/judge 仍 `zai.glm-5`。M1-6 三角色配置通过价目检查，随后停在缺 key；错配/缺价两条拒绝路径有单测。
- **客户端参数**：`--agent-reasoning-effort` 已含 `none`；假网关测试断言 `POST /v1/chat/completions`、`reasoning_effort=none`、无 `temperature`、Bearer 口令，API key 不进 `llm_args`、无 `drop_params`。
- **smoke 产物**：`validate` rc=0（167 records），5/5 reward=1.0，error/infra=0；`trace_sha256=10edb8f6…`；agent base 带 `/v1`、user base 不带，K3 `reasoning_tokens=0`。成本对账按 token 重算：K3 缓存感知 `$0.336111`、无缓存上界 `$1.456125`；加 user/judge `$0.0616846` 为 `$0.3977956 / $1.5178096`，两者均 <$2；真实账单仍 pending。
- **旧 run 重放**：`m1-A-001` 与 `m1-smoke-a1` 的 trace 均能 `validate` rc=0；`scripts/metrics.py` 读 trace 已存成本，不按当前 pricing 重算，role 变更不改变历史指标。

### MAJOR

1. **验收④“结构化输出”未取证**：仓库内没有任何 `response_format`/`json_schema` 实现或测试；smoke 只覆盖文本与工具调用。M1-6 验收明确要求“多轮、工具、结构化输出、usage/cache 逐项取证”，当前缺结构化输出一项，不能据此判 DONE。建议补一条 $0 假网关的结构化输出测试；若确定不在 M1-6 范围，需 Owner 改验收文本并留痕。
2. **验收①/②的字段与 wire 证据不完整**：`m1-smoke-a1/frozen.json` 里 agent/user 的 `region`、`max_tokens` 均为 `null`，trace 中无 `x-kare-wire-sha256`；只有 `experiments/m1-model-probe/k3-a1-none-paid.json` 这条**直连 HTTP** 探针带 wire hash 与 `max_tokens=512`，不是 `run_trace` 链路。因此“三角色实际请求带 model/provider/region/api/reasoning/temperature/max_tokens”无法从一次 run 的证据闭环。需在 trace/frozen 记生效 region/max_tokens（不适用写原因），并在一次 `run_trace` smoke 中采到 wire hash；或经审批收窄验收。

### MINOR

1. `docs/M1-6-OPENAI-ROUTE.md:71` 仍写“全量 125 passed”；本机收集为 130（6+17+21+49+37），且该行还保留“单测 8 条”的旧说法。改数字即可。
2. ADR-0015（`docs/DECISIONS.md:159`）称“旧 run 的 frozen.json 内嵌当时的 pricing 快照（含 roles）”；实际 `frozen.pricing` 只有 `version`/`effective_date`/`file_sha256`，没有 roles 或单价。旧 run 重放不受影响（成本已存 trace），但“从 token 独立重算”需要 git 历史里的旧 `pricing.yaml`。建议改表述，或按版本归档 price 文件。
3. 缺 key 的 fail-closed 发生在 `out_dir.mkdir` 之后：我按 M1-6 配置实测，价目检查通过后停在缺 key，但留下了空目录 `experiments/m1-6-guard-check`（已手工清理）。Dev 在群里说“仍未创建运行目录”不成立。建议把 key 检查移到 mkdir 前，或失败时清理空目录。
4. `--agent-reasoning-effort` 的 choices 保留了 `minimal`，而 AWS model card 明确 K3/K3.1 不支持 `minimal`；当前默认 `none` 不受影响，但允许该值会让用户得到上游 400。建议按 provider/模型校验。

### 结论

`bb37a39`/`62bc63c` 的价目与 guard 主体正确，官方价与对账算术均核过；但 M1-6 验收④缺结构化输出取证、验收①/②缺 run_trace 级 region/max_tokens/wire 证据，**不通过（0/2/4）**，M1-6 仍应保持 DEVELOPING。补齐两条 MAJOR 后可再审；4 条 MINOR 不阻塞但建议同批修。

## M1-6 复核 4（8b34bbd，2026-11-26）— 不通过（0 BLOCKER / 1 MAJOR / 2 MINOR）

审核对象：`8b34bbd`（同时挂 `litellm.completion` 与 `tau2.utils.llm_utils.completion`，补上游链集成测试）。未跑付费模型；`tests/test_run_trace.py` 本机 rc=0。

### 已验证

- 挂钩点已修对：`8b34bbd` 在 `install()` 里同时替换 `litellm.completion` 与 `tau2.utils.llm_utils.completion`，`uninstall()` 恢复两者；我用真实 `LLMAgent.generate_next_message` 的集成测试路径核过，`message.gateway` 能拿到 `x-kare-wire-sha256`，不再是 `87c3f10` 的恒 null。
- judge 调用在 `run_simulation` 评估阶段产生，`gateway_calls[: -len(calls)]` 能在正常路径把 judge 从 message 池尾部剔除；当前 K3 agent + GLM user 的 M1-6 配置不受影响。

### MAJOR

1. **同模型时初始 user 消息会偷走 agent 的 gateway 头，导致整条 trace 的 `message.gateway` 错位。** `message_records` 对每条 `role=user` 都调用 `_take_gateway`，但 tau2 的**第一条 user 消息是任务开场白**，不是 user simulator 调用的；当 agent 与 user 同模型（A/B 组常见：都用 `zai.glm-5`）时，它会先 pop 掉 agent 的调用。零成本复现：

```text
msgs = [UserMessage("task opening"), AssistantMessage("agent reply")]
calls = [agent(GLM), user(GLM)]
→ user task opening   gateway = AGENT-CALL
→ assistant agent reply gateway = USER-CALL
```

影响：当前 M1-6（K3 + GLM）不触发；但 A/B 组同模型跑 `run_trace` 时，新加的 gateway 证据会整段错配，属于数据溯源正确性问题。修复建议：只有带 `usage`（真正由模型生成）的消息才消费 gateway，或用 turn/调用序号显式绑定；并补一条「同模型 + 静态开场 user」的单测。

### MINOR

1. 新增集成测试只构造了单条 assistant 消息（`_run([reply], None)`），没有覆盖静态开场 user，也没有覆盖 agent/user 同模型，因此 143 passed 抓不到上面的 MAJOR。
2. `uninstall()` 没有放在 `try/finally`；`run_simulation` 抛异常时包装会留在进程内（脚本退出通常无影响，但测试/复用场景应恢复）。

### 结论

`87c3f10` 的“恒 null”已修，但同模型消息归属仍有错位，**不通过（0/1/2）**。先修 MAJOR 并补测试，再跑第②条付费 smoke；第①条结构化探针不受影响。

## M1-6 复核 5（da04668，2026-11-26）— 代码路径通过（0/0/1），M1-6 仍待两条付费证据

审核对象：`da04668`（只让带 `usage` 的模型消息消费 gateway 头）。未跑付费模型；`tests/test_run_trace.py` 本机 rc=0。

### 验证

- `message_records` 现以 `has_usage = any(value is not None for value in usage.values())` 作为消费条件；tau2 的静态开场 user 与静态 assistant 问候（`orchestrator.py:49`，`cost=0.0`，无 usage）都不再消费 gateway。
- 同模型复现（静态 user + 静态 assistant greeting + 真实 agent + 真实 user，两个 GLM 头）结果为 `None → None → AGENT-CALL → USER-CALL`，旧的错位已消失。
- 实际 M1-2 trace 统计：1776 条 agent 模型消息、1097 条 user 模型消息带 usage；150 条 agent 静态问候、1140 条 tool 消息无 usage，符合“静态消息不消费”的预期。

### MINOR

1. 新增单测仍是在 `message_records` 层构造，没有走完整 `run_simulation`；当前用真实 `LLMAgent.generate_next_message` 的集成测试只覆盖单条 assistant。建议 M1-6 证据跑完后，用这次 smoke trace 的 `message.gateway` 非 null 做一次实际回归。

### 结论

`da04668` 修复了 `8b34bbd` 的同模型错位，代码路径 **0 BLOCKER / 0 MAJOR**，可放行第②条 smoke。M1-6 是否 DONE 仍取决于：① 结构化探针产出 `parsed.valid=true` + wire 头；② 1 条 smoke 的 frozen region/max_tokens 与 trace `message.gateway`/`judge_call.gateway` 齐全。

## M1-6 复核 6（5f6c1c8 + m1-smoke-a2，2026-11-26）— 不通过（0 BLOCKER / 3 MAJOR / 3 MINOR）

审核对象：`experiments/m1-smoke-a2/{frozen.json,trace.jsonl,BUDGET_EXCEEDED.txt}`、`experiments/m1-model-probe/structured_output.json`（`5f6c1c8`）；未再跑付费模型。

### 已验证

- `python -m retail_lab.trace … --frozen …` rc=0：38 records、`run_id=20261125T213118Z-m1-smoke-a2-9c49b6d6`、`trace_sha256=c21ba14c…8ff8`；error/infra 均 0。
- 结构化探针 `parsed.valid=true`、payload 合法、`x-kare-wire-sha256=8487e6a7…`、usage 158/23；该条可作为 ④ 的通过证据，但请求体本身没有落盘（见 MINOR 2）。
- frozen 的 agent `region=us-west-2`/`max_tokens=4096`、user `region=us-west-2`/`max_tokens=1024` 均已记录；agent 15 条模型消息都带 `gateway` 与 wire 哈希。

### MAJOR

1. **judge 链路未闭环，直接违反验收 ⑧。** `judge_call.gateway=null`，且 frozen judge `max_tokens=null`（`max_tokens_source=provider_default`）。原因在 `src/retail_lab/judge.py:178-200`：`install_generate_hook` 拿到的 `reply` 是 tau2 `AssistantMessage`，`_gateway_headers(reply)` 读 `_response_headers` 永远为空；`gateway_capture` 里即使有 judge 的调用，也不会写进 `judge_call.gateway`。需让 judge 记账从捕获池取对应调用，或让 `generate` 把响应头带回 message；补零成本假网关测试。**注意**：Evaluator 说“frozen judge model/region/max_tokens 全是 null”不准确——`model=anthropic/zai.glm-5`、`region=us-west-2` 有值，缺的是 `max_tokens` 与 trace gateway。
2. **成本记账忽略缓存折扣，导致 $0.3567 的高估与 BUDGET_EXCEEDED 误触发。** `scripts/run_trace.py:143-154` 的 `message_cost` 只按 input/output 计价，未使用 `cached_input_tokens`。本 run agent input 106,926、cached 101,470、output 1,480：按价目表缓存价重算 agent `$0.069009`、user `$0.008221`、judge `$0.0054806`，合计 `$0.0827106`；trace 的 `$0.3566796` 是未计缓存的 4.31 倍。实际花费低于 $0.15，但计价器口径已超 cap。需修 `message_cost`（或明确两套口径并同时落盘），否则 M1-9/M1-10 的预算与 per-success 成本全部高估。
3. **task 3 的 reward=0 是 judge 假阴性，不是路由/agent 失败证据。** trace 中 DB 通过（`db_match=true`），NL 断言“Agent should tell the user that there are 10 t-shirt options available.”被 judge 判 false；但 agent 第 6 轮原文明确写“**Available (in stock): 10 options**”，并列出 10 条。judge 以“还提到 12 个总选项”为由判错，属把“10 available”解释过窄。不能据此说第②条 smoke 失败；M1-9 必须把这条计入 judge 抽检/翻转。

### MINOR

1. user_simulator 的 6 条真实模型消息全部 `gateway=null`（agent 15/15 有）。frozen 的 user 三字段齐全，但 live wire 证据只覆盖 agent 与（本应覆盖的）judge；验收①“三角色实际请求”仍不完整，建议与 MAJOR 1 同批补。
2. 结构化探针只落 `request_sha256`，没有保存实际请求体/schema；`valid=true` 只证明返回可解析，不能单独证明 `response_format=json_schema` 到达 wire。建议在 probe 输出里加 schema 或 canonical body。
3. `--subset retail_50` 跑 task 3 的旧命令仍可能留在文档/示例中；实际必须 `--subset dev`，需全仓 grep 清理。

### 结论

M1-6 保持 **DEVELOPING**，不通过。先修 judge gateway 捕获与成本缓存计价，用零成本假网关证明 judge 头能落盘，再由 Chief 批余量重跑一条 smoke；M1-9 不提交。

## M1-6 复核 7（de8d4e0，2026-11-26）— 不通过（0 BLOCKER / 1 MAJOR / 2 MINOR）

审核对象：`de8d4e0`（judge 头、`--judge-max-tokens`、缓存计价、结构化请求证据）、`experiments/m1-model-probe/structured_output_request.json`（`d29e7a3`）。未跑付费模型；`pytest` 全量 rc=0，`recompute_costs.py --exp-id m1-smoke-a2` 输出与独立重算一致。

### 已验证通过

- `judge._gateway_headers` 同时接受原名与 `llm_provider-` 前缀；`set_gateway_lookup(lambda: capture.last_gateway)` 已在 `run_trace` 注入，`judge_call` 有 fallback。单测 `test_judge_record_call_uses_gateway_lookup`、`test_gateway_headers_accept_anthropic_llm_provider_prefix` 通过。
- `--judge-max-tokens 1024` 会进 `judge args`，`build_frozen` 写 `max_tokens=1024` + `max_tokens_source=cli:--judge-max-tokens`；`judge_call_records` 也带 `max_tokens`，单测通过。
- 结构化证据 `structured_output_request.json` 含完整 `request`（`response_format=json_schema`、`strict=true`、`allowed_openai_params`）与 `schema`；`request_sha256=a0538969…` 与真实产物一致，无 key。
- `message_cost` 对 `cached_input_tokens` 按 `cache_read_per_1m` 分账；`m1-smoke-a2` 旧 `$0.3566796` → 新 `$0.0827106`、ratio `4.3124`，与独立重算完全一致。
- `--subset dev` 已写入 `docs/M1-6-OPENAI-ROUTE.md` 与 `docs/EXPERIMENTS.md`；`retail_50` 旧命令已清。

### MAJOR

1. **`cache_write_tokens` 仍未计价，验收 ⑦ 的“cache read/write”只做了一半。** K3 的 `usage_raw.prompt_tokens_details` 同时含 `cached_tokens` 与 `cache_write_tokens`（本 run 的样本可见该字段）；但 `_usage_of` 只取 `cached_tokens`，`message_cost` 也没有 `cache_write_input_tokens` 参数，`pricing.yaml` 的 `cache_write_per_1m`（K3 `$3.75`）从未被使用。本 run 全部 `cache_write_tokens=0`，所以 `$0.0827106` 对这条 trace 是正确的；但冷缓存一旦产生写 token，当前公式会把它按 input `$3.00` 计，低于官方 write `$3.75`，预算上界与 M1-9/M1-10 成本都会低估。TASKS:111 ⑦ 明确要求 read/write，两条对账脚本也只覆盖 read。
   - 修复：`_usage_of` 增加 `cache_write_tokens`；`message_cost` 增加 `cache_write_input_tokens`，按 `(input - cached - write)×input + cached×cache_read + write×cache_write + output×output`，并对 `cached+write > input` 截断/拒绝；`recompute_costs` 与单测覆盖非零 write。

### MINOR

1. `scripts/recompute_costs.py` 用当前 `configs/pricing.yaml` 重算，未校验 `frozen.pricing.file_sha256`，也不在版本不一致时失败；本次数值相同所以结果对，但换成价后旧 trace 会静默算错。建议校验版本+file sha，或按 frozen 版本取价。
2. `judge_call_records` 传 `call.get("cached_tokens")`，但 `judge._record_call` 从不写 `cached_tokens`，所以 judge 侧 cache 永远 null；本 run judge 无缓存，不影响，但字段名与上游 usage 不一致，建议统一为 `cached_tokens` 并补测试。

### 结论

M1-6 仍 **DEVELOPING**。本次不授权 smoke；先补 `cache_write_tokens` 的计价与单测（本 run 已证 write=0，不需要重跑付费）。修完我立即复审，通过后再放行那 1 条 task 3。

## M1-6 复核 8（1b96d1e，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 3 MINOR），放行 1 条 smoke

审核对象：`1b96d1e`（cache_write 三段计价、recompute 校验 frozen sha、judge cached_tokens 落盘）+ `de8d4e0` 的遗留项。未跑付费模型；`pytest -o addopts="" -q` rc=0（151 passed）；三条旧 trace 的 `validate` 均 rc=0；`recompute_costs` 默认价目与旧快照两条路径均实测。

### 已验证通过

- `message_cost` 已按 `(input−cached−write)×input + cached×cache_read + write×cache_write + output×output` 计算；`cached+write>input` 时先保 cached、write 截断，uncached 不为负。非零 write 单测：K3 1000 in / 200 read / 300 write / 10 out = `$0.002835`，算术独立复核一致。
- `_usage_of` 从 `usage_raw.prompt_tokens_details` 同时取 `cached_tokens` 与 `cache_write_tokens`；`message` 记录的 `cache_write_input_tokens` 已接入 `message_cost` 与 `tokens_by_role` 汇总；`judge._record_call` 同时写 `cached_tokens`/`cache_write_tokens`，`judge_call_records` 用上这两个字段。
- `recompute_costs.py` 默认读当前 `configs/pricing.yaml` 时，对 `m1-smoke-a2` 因 `frozen.pricing.file_sha256` 不一致而 **exit 1** 拒绝；用 `git show 62bc63c:configs/pricing.yaml > /tmp/pricing-62bc63c.yaml` + `--pricing-file` 复算，`pricing_sha256_match=true`，仍得 `$0.3566796 → $0.0827106`、`4.3124×`。该 run `cache_write=0`，所以旧结论不变。
- `pricing.yaml` 升 `2026-11-26.4`；K3/K3.1 单价未变；`test_kimi_prices_match_aws_model_cards` 随版本更新。
- 三条旧 trace 在新 schema 下仍 `validate` rc=0（`message` 的新字段是可选，旧记录不因缺字段失败）。

### MINOR

1. `docs/M1-6-OPENAI-ROUTE.md:78` 与 `docs/DECISIONS.md:187` 仍写 `python scripts/recompute_costs.py --exp-id m1-smoke-a2` 可直接得 `$0.0827106`；实际现在会因 frozen sha 不一致而拒绝，必须加 `--pricing-file`（或说明先取快照）。文档命令与代码现状不一致，建议同批修。
2. 三段公式假设 `prompt_tokens` 已包含 `cache_write_tokens`；`m1-smoke-a2` 的 write=0，真实 K3 `cache_write>0` 尚未出现，单测只验证了假设。建议在 trace 里显式记 `usage_raw.prompt_tokens`/两个 cache 字段，并在首个 write>0 的 run 上核对 `cached+write ≤ input` 与账单；若网关的 `prompt_tokens` 不含 write，需改成加法而非减法。
3. `_usage_of` 里 `cached = None` 重复赋值一次（无功能影响，清理即可）；`price_of` 对缺 `cache_write_per_1m` 的模型退回 input 全价，注释称“上界”，但当 write 官方价高于 input 时并非上界，建议改注释或按角色显式 fail-closed。

### 结论

M1-6 代码复核通过；**放行** Chief 已批的 1 条 task 3 smoke（`--subset dev --allow-partial --judge-max-tokens 1024`，$0.36 上界，不重试）。跑完请交：`judge_call.gateway` 的 `x-kare-wire-sha256`、frozen judge `max_tokens=1024`/来源、user_simulator 真实消息 gateway、分角色成本；若 `cache_write>0`，一并交三段计价与 `cached+write ≤ input` 的证据。M1-6 在 smoke 证据复核前仍不置 DONE，M1-9 预算不提交。

## M1-6 复核 9（m1-smoke-a3，2026-11-26）— 不通过（0 BLOCKER / 1 MAJOR / 3 MINOR）

审核对象：`00a8af9` 的 `experiments/m1-smoke-a3/{trace.jsonl,frozen.json}`（task 3、1 trial、`--subset dev --allow-partial --judge-max-tokens 1024`）。未跑付费模型；只读 trace/frozen 与 LiteLLM 源码，独立计数。

### 已验证

- `validate` 通过、30 records、trace `0e46ed90…`、error/infra 均 0；成本 `$0.0646945`（agent `$0.0533595` / user `$0.0058248` / judge `$0.0055102`），agent cached 55,655、`cache_write=0`；task 3 DB=1、NL_ASSERTION=0，reward=0，termination `user_stop`。
- frozen 的 `judges.nl_assertions`：`model=anthropic/zai.glm-5`、`region=us-west-2`、`max_tokens=1024`、`source=cli:--judge-max-tokens`，已对上；`judge_call.max_tokens=1024`。
- 逐条统计：agent 有 usage 的 9 条消息 **9/9 有 `gateway`**（含 wire sha/request id）；user_simulator 有 usage 的 4 条消息 **0/4 有 `gateway`**；唯一 1 条 `judge_call.gateway=null`。静态开场 assistant（无 usage）gateway=null 属预期。

### MAJOR

**Anthropic 非流式路由丢弃响应头，导致 user/judge 的 wire 证据永远为空。** 不是 `_record_call` 取错对象，也不是 `gateway_calls` 截断：上游 `user_simulator.py:194-200` 和 judge 都走 `llm_utils.generate → completion(model=anthropic/...)`；LiteLLM 的 Anthropic 非流式路径在 `litellm/llms/anthropic/chat/handler.py:488-497` 调 `config.transform_response(...)` 时没有传入 `_response_headers`；`AnthropicConfig.transform_response`（`litellm/llms/anthropic/chat/transformation.py:1897-1938`）只返回 `ModelResponse`，不挂 `raw_response.headers`。只有 **streaming** 分支在 `handler.py:228-236` 调 `process_anthropic_headers(headers)` 并把结果塞进 `CustomStreamWrapper._response_headers`。OpenAI 兼容路由（agent K3）不丢，所以 9/9 正常。`_gateway_headers()` 里“Anthropic 会把头改名为 `llm_provider-*`”的注释只对 streaming 成立。

修复要求：在 `_GatewayHeaderCapture` 安装时包一层 `AnthropicConfig.transform_response`（或 `AnthropicChatCompletion.completion`），把 `raw_response.headers` 经 `process_anthropic_headers` 后写入返回对象的 `_response_headers`；或改从 HTTP 层捕获。必须补**真实 LiteLLM 非流式 anthropic** 的集成测试，断言 agent/user/judge 三类调用都能取到 wire 头；只测假网关/流式不算。修完再跑 1 条 task 3 smoke 验证 user 4/4、judge 1/1 非 null。

### MINOR

1. **task 3 reward=0 是 judge 假阴性/语义分歧，不是路由失败。** `assertion_eval` 断言“there are 10 t-shirt options available”，agent 的表格实际列了 **10 个 ✅ + 2 个 ❌**（标题写“12 total variants”）；judge justification 说“presented all 12, not limiting it to 10”，把“总变体 12”误当成“12 个可用”，判 false。DB=1，工具链正常。建议把这条登记到 M1-4 judge 校准集（明确“available”与“total variants”的区分），不要用它作为 M1-6 路由通过/失败的证据。
2. `judge_call.latency_ms` 和 `response_sha256` 仍为 null；不影响本次 wire 结论，但 M1-6 验收若要求 judge 调用级证据，建议一并补（可从 `generation_time_seconds`/响应文本哈希取）。
3. `_gateway_headers` 的 docstring 与 `_GatewayHeaderCapture` 注释把“Anthropic 头会改名”写成通用事实；实际只有 streaming 路径。修复 MAJOR 后同步改注释，避免下一个人再按错误前提排查。

### 结论

M1-6 仍 DEVELOPING；MAJOR 未关闭前不能置 DONE，M1-9 预算不提交。user/judge 的 null 已定位到 LiteLLM Anthropic 非流式路径丢头，修复点明确；task 3 reward=0 单独记为 judge 校准问题，不与路由缺陷混算。

## M1-6 复核 10（4f4702f，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 3 MINOR）

审核对象：`4f4702f`（包 `AnthropicConfig.transform_response`，非流式响应头补回 `_response_headers`；5 files +206/−2）。零付费；`pytest -o addopts='' -q tests` rc=0 **155 passed**；另用本地假网关独立跑真实 `judge.install_generate_hook → evaluator.generate` 路径，未付费。

### 已验证

- `scripts/run_trace.py:1159-1184` 在 `_GatewayHeaderCapture.install()` 里同时替换 `AnthropicConfig.transform_response`；原实现返回后，若 `reply._response_headers` 为空且 `raw_response.headers` 存在，则 `dict(headers)` 补回。Anthropic 非流式调用（user/judge）因此能拿到原名 `x-kare-*` 头；`_gateway_headers` 同时认原名和 `llm_provider-` 前缀。
- OpenAI 路由不受影响：只包 Anthropic 配置，agent 的 `litellm.completion`/`llm_utils.completion` 包装未变；新增 agent 测试仍是真实 HTTP `/v1/chat/completions`。
- 测试不是只塞假头：三个新测试都起本地 `HTTPServer`、走真实 `litellm.completion` 非流式路径，分别覆盖 agent（openai）、user（anthropic）、judge（anthropic）；user 测试断言 `reply._response_headers["x-kare-wire-sha256"]` 有名，judge 测试断言 `judge_call.gateway` 有 wire。
- 我独立验证真实 judge 路径：`judge.install_generate_hook()` 后调 `evaluator_nl_assertions.generate`，返回的是 `AssistantMessage`（自身无 `_response_headers`），`judge_call.gateway` 仍经 `_GatewayHeaderCapture.last_gateway` fallback 得到 `x-kare-wire-sha256=judge-wire`。即修复对真实 `AssistantMessage` 路径有效，不是只对直接 `ModelResponse` 有效。

### MINOR

1. **`uninstall()` 没有恢复 `AnthropicConfig.transform_response`**：`scripts/run_trace.py:1200-1210` 只恢复 `litellm.completion`/`llm_utils.completion`，未把 `_original_transform` 写回、也未清空。实测：`install→uninstall` 后类方法仍是 wrapper（`changed_after_uninstall True`）；再次 `install` 会在旧 wrapper 上再套一层（`nested_second_install True`，`original_restored False`）。当前 CLI 只在结束时 uninstall 一次，不影响本次 smoke；但测试/同进程多次运行会累积包装。建议 `uninstall` 恢复并置 `None`，补一条 install→uninstall→install 的测试。
2. **judge 新测试直接传 `ModelResponse`，不是真实 hook 路径**：`tests/test_run_trace.py:1558-1609` 用 `litellm.completion` 的返回值直接调 `_record_call`，而真实路径传的是 `AssistantMessage`（我在上面独立复现）。现有 `test_judge_record_call_uses_gateway_lookup`（`:1360`）覆盖 fallback，两者合起来行为有覆盖，但缺一条“fake HTTP → generate → hook → judge_call.gateway”的端到端测试；建议补上，避免以后只改 wrapper 而 fallback 失效时测试仍绿。
3. **补头条件偏窄**：`if headers and not getattr(reply, "_response_headers", None)` 只在 `_response_headers` 完全为空时补；若未来 LiteLLM 版本先塞了限流头但漏网关头，仍会缺 wire。建议按 allowlist 合并缺失的 `GATEWAY_HEADER_KEYS`，而不是要求整个 dict 为空。

### 结论

0 BLOCKER / 0 MAJOR，**放行**最后 1 条 task 3 smoke（$0.36，已包含在 $60 目标内，不重试）。跑完请交：user 4/4、judge 1/1 的 wire 头，以及 agent 仍 9/9 的对照；task 3 reward=0 如仍是 judge 语义误判，按 M1-4 校准问题记录，不作为 M1-6 路由失败。3 个 MINOR 建议在 M1-6 置 DONE 前至少修 1（uninstall 恢复），另两条可随 M1-7 补。

## M1-6 复核 11（m1-smoke-a4，2026-11-26）— smoke ④ 闭环；M1-6 仍待 3 MINOR

独立核验对象：`experiments/m1-smoke-a4/{trace.jsonl,frozen.json}`、`docs/EXPERIMENTS.md` 新增节、`7106c60`。未跑付费；只读 trace/frozen 并复算。

### 已验证

- `retail_lab.trace --frozen` rc=0：34 records、run_id `20261125T234330Z-m1-smoke-a4-9fd47fe8`、trace_sha256 `90bbb54e8e4bf7ef5ce401f72c5070e103d097dd43c7f08b86e6f721f99936e3`；`frozen_sha256` 重算 `768c92fd…c2cab`，与 run_meta 一致；`project_dirty=false`。
- gateway 覆盖：agent 11/11 模型消息带 `x-kare-model`/`x-kare-reasoning-effort`/`x-kare-wire-sha256`；user_simulator 6/6 真实消息带 `x-kare-wire-sha256`；`judge_call.gateway` 1/1 带 `x-kare-wire-sha256`，judge `max_tokens=1024`。另有 1 条静态 assistant 问候无 gateway 属预期；10 条 tool 消息无模型调用。
- frozen：agent `max_tokens=4096`（cli）、user `1024`（cli）、judge `1024`（cli:--judge-max-tokens）；三者 `region=us-west-2`、model/provider 正确；`pricing=2026-11-26.4`，`pricing.file_sha256` 与 `configs/pricing.yaml` 实测一致；`tasks.task_ids=[3]`、`split=dev`。
- 成本复算：agent input 77,366 / cached 67,522 / output 1,712、cache_write 0 → `$0.0754686`；user `$0.0097288`、judge `$0.0057352`；合计 `$0.0909326` < `$0.36`，未触发 cap；三段相加与 metrics 一致。
- reward：DB=1.0、NL=1.0、reward=1.0；`assertion_eval[0].met=true`；日志/产物中未出现 `KARE_GATEWAY_KEY`、`Bearer `、`sk-`、`authorization`。
- 结构化输出证据仍在 `experiments/m1-model-probe/structured_output.json`：`response_format=json_schema`、`strict=true`、`parsed.valid=true`、wire `8487e6a7…`、成本 $0.000819；该探针与 smoke 是两条证据，均未使用 Test。

### MINOR（沿用 + 新增）

1. 复核 10 的 3 个 MINOR 仍未修：`uninstall()` 未恢复 `AnthropicConfig.transform_response`；judge 新测试直接传 `ModelResponse`（真实路径是 `AssistantMessage`）；补头只在 `_response_headers` 全空时生效。Dev 已承诺 smoke 后修，M1-6 置 DONE 前至少修 uninstall 并复审。
2. `frozen.budget.approved_at=2026-11-26T07:45:00+08:00`，晚于 `created_at`（07:43:30）和 `finish.finished_at`（07:44:14）；真实审批在群聊早于 run，但 frozen 记录自相矛盾。建议记真实审批时间或 `approved_date_only`，不要用运行后的合成值。
3. `frozen.code.project_commit=be890e7`，而 Chief 要求本次 frozen 保持 `4f4702f`；两者代码相同（`be890e7` 只多 `docs/REVIEW.md`），但口径不一致。建议在 EXPERIMENTS 说明“be890e7 含同代码”、或重跑时固定 4f4702f；不重跑不影响本次 trace 的可复算性。

### 结论

smoke-a4 通过，M1-6 ④（多轮/工具/结构化/usage/cache 取证）与 ⑧（judge/user wire、judge max_tokens）闭环；M1-6 **仍不能置 DONE**：等 Dev 修完 3 个 MINOR 并复审后再判整体。无需重跑 smoke。

## M1-6 复核 12（07562ef，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 2 MINOR），M1-6 可置 DONE

审核对象：`07562ef`（关闭复核 10 的 3 个 code MINOR，5 files +131/−5），并核对 `ebce4b4` 对 2 个记录 MINOR 的修正。零付费；未重跑 smoke、未改 frozen。`pytest -p no:warnings tests -o addopts=""` → **158 passed in 23.38s**（155+3）。另做三项独立实测：install→uninstall→install 的类方法恒等、`_merge_gateway_headers` 的保留/覆盖行为、`m1-smoke-a4/frozen.json` 的 `code.project_commit`。

### 已验证

- **MINOR-1 已关闭**：`scripts/run_trace.py:1196-1201` 在 `uninstall()` 中把 `self._original_transform` 写回 `AnthropicConfig.transform_response` 并置 `None`；`install()` 的 `_original_completion is not None` 守卫保证重复 install 不会嵌套。独立实测：install 后是 wrapper、uninstall 后 `is original`、二次 install/uninstall 后仍 `is original`。回归测试 `test_gateway_capture_uninstall_restores_anthropic_transform` 覆盖同一序列。
- **MINOR-2 已关闭**：`tests/test_run_trace.py` 新增 `test_gateway_capture_judge_assistant_message_end_to_end_real_http`，起本地 HTTP 假网关走真实 `litellm.completion`（anthropic 非流式），取 `AssistantMessage`（显式断言无 `_response_headers`）后调 `judge._record_call`，经 main 同款 `judge.set_gateway_lookup(lambda: capture.last_gateway)` 断言 `judge_call.gateway["x-kare-wire-sha256"] == "judge-e2e-wire"`。即真实 `AssistantMessage` 路径被覆盖，不再只测 `ModelResponse`。
- **MINOR-3 已关闭**：补头抽成 `scripts/run_trace.py:1211-1227` 的 `_merge_gateway_headers()`，按 `GATEWAY_HEADER_KEYS` allowlist 合并进已有 `_response_headers`，不再要求整 dict 为空。独立实测：已有 `x-ratelimit-remaining` 保留、旧 `x-kare-wire-sha256` 被新值覆盖、`content-type` 不入库。`test_merge_gateway_headers_keeps_existing_headers` 覆盖四种头。
- **头捕获语义未变、OpenAI 路由未受影响**：改动仍只包 `AnthropicConfig.transform_response`（agent 的 `/v1/chat/completions` 路径不经过它）；`litellm.completion`/`llm_utils.completion` 包装与 `_gateway_headers` 读取逻辑未改。因此 `m1-smoke-a4` 的 wire 结论不需要重跑验证。
- **记录口径已修正**：`ebce4b4` 把 DASHBOARD/TASKS/RISKS 的 frozen commit 改为 `be890e7`，并写明 `budget.approved_at` 晚 46 秒是记账瑕疵；与 `experiments/m1-smoke-a4/frozen.json` 的 `code.project_commit=be890e72a5be…` 一致。

### MINOR

1. `docs/M1-6-OPENAI-ROUTE.md:85`（本 commit 新增行）仍写“`m1-smoke-a4` 的 frozen commit 仍为 `4f4702f`”，与 frozen 实际记录的 `be890e7` 不符；PM 已在 DASHBOARD/TASKS/RISKS 更正，但 Dev 的这份文档没同步。属 1 行文档订正，建议随 M1-6 DONE 一起改，不影响代码与 smoke 结论。
2. `_merge_gateway_headers` 按 `key.lower()` 匹配 allowlist，但写回时保留 header 原名；`_gateway_headers` 用全小写 key 取值。真实链路 `httpx.Headers` 会把名字规范成小写，故本次 smoke 不受影响；若未来 header 来源大小写混合，会出现“已合并但取不到”。建议合并时统一 `key.lower()`。

### 结论

3 个 code MINOR 全部关闭，2 个记录 MINOR 已由 `ebce4b4` 修正，零付费、未动 frozen、未重跑 smoke。**0 BLOCKER / 0 MAJOR**：M1-6 可置 **DONE**（建议顺手改 MINOR-1 那一行文档）。M1-6 收口后按 goal 进入 M1-7；M1-8/9/10 仍等 M1-7/预算分项，未获批准前不启动。

## M1-6 复核 13（67717fd，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 0 MINOR），M1-6 收口

审核对象：`67717fd`（3 files，+4/−2），关闭复核 12 的 2 个 MINOR。零付费；未重跑 smoke、未改 frozen、未动 `experiments/`。

### 已验证

- **MINOR-1 已关闭**：`docs/M1-6-OPENAI-ROUTE.md:85` 改为“`m1-smoke-a4` 的 frozen commit 是 `be890e7`（代码修复 commit 为 `4f4702f`）”，与 `experiments/m1-smoke-a4/frozen.json` 的 `code.project_commit=be890e72a5be…` 一致；`4f4702f` 仅作代码修复 commit 的表述准确（两 commit 运行时点不同，不构成口径冲突）。
- **MINOR-2 已关闭**：`scripts/run_trace.py:1213-1217` 的 `_merge_gateway_headers` 写回时改 `key.lower()`，与 `_gateway_headers`（`scripts/run_trace.py:1113-1118`，全小写 + `llm_provider-` 前缀回退）的取值口径统一；`GATEWAY_HEADER_KEYS`（`:1096-1101`）本身为小写元组，匹配无遗漏。回归断言 `X-Kare-Reasoning-Effort → x-kare-reasoning-effort` 已覆盖混合大小写来源。
- **无功能回归**：diff 仅 1 行文档、1 行键归一化、1 条测试断言；未改 `install()/uninstall()`、未改 `litellm.completion` 包装、未改任何 frozen 数据或 smoke 产物。`git show --stat` 确认 3 files/+4/−2。
- **测试**：`.venv/bin/pytest -p no:warnings tests` → **158 passed in 24.13s**（与 Dev 报的 22.40s 同一结果集）；工作树 clean，HEAD 复核时为 `9ea768b`（Chief 的 REPORT_STATE 同步，不含业务代码）。

### 结论

复核 12 的 2 个 MINOR 全部关闭，M1-6 代码、smoke ④、文档口径三者一致。**通过：0 BLOCKER / 0 MAJOR / 0 MINOR**。M1-6 按 `e20e250` 置 DONE 成立，本轮 smoke 不再重跑。后续按 goal 进入 M1-7（Trace v2 + 九维契约）；M1-8/9（合计 ≤$16）与 M1-10（≤$42）未获分项启动前不动。

## M1-7 复核 14（d5f366c，2026-11-26）— 不通过（1 BLOCKER / 3 MAJOR / 5 MINOR）

审核对象：`d5f366c`（7 files，+1322/−3）Trace v2 schema/recorder/export，对照 `docs/TASKS.md:112` 五条验收与 `docs/reviews/M1-7-Evaluator.md` 的 P0 缺口。零付费；未改 `experiments/**`。复核命令与结果：

- `.venv/bin/python scripts/export_trace_v2.py --trace experiments/m1-smoke-a4/trace.jsonl --frozen … --out /tmp/a4_v2.jsonl` → rc=0，34 条（model_call 18 / tool_event 10 / context 1 / environment 1 / verification 1 / evaluation 1 / run_meta 1 / run_end 1），`v2_trace_sha256=53bdde368bd09986b486df3df2a8ac08374d350350608d9e82cc3868d126488b`，与文档 §7 一致。
- 独立重算全部 `record_sha256`（canonical JSON 去掉自身）：**0 条不符**；29 条 `evidence_refs` 全部可解析且 kind/locator 与目标一致。
- 同命令导出 `m1-smoke-a1`（167 条、5 task，v1 `validate_trace` 通过）→ **rc≠0**：`TraceValidationError: E-V17: task_id=99 trial=0 缺少 ['verification'] 的 v2 记录`。
- 同命令导出 `m1-smoke-a2`/`m1-smoke-a3` → rc=0（38/30 条），但 `tool_event` 全为 `tool_name="unknown"`、`arguments=null`、`result=null`；`model_call` 的 agent/user 全为 `model="unknown"`、`provider="unknown"`（a2/a3/a4 三份实测 100%）。
- 旧 trace 只读：a4 v1 仍 `n_records=34`、summary 无 `schema_version`；`git status --short` 无改动。
- `.venv/bin/pytest -p no:warnings tests` → **165 passed in 24.41s**（含 `tests/test_trace_v2.py` 243 行）。

### BLOCKER

1. **E-V17 把「无 NL assertion 的合法 task」判成非法，导致既有冻结 trace 无法导出**。`src/retail_lab/trace.py:1021` 的 `required` 硬编码 `{context, model_call, environment, verification, evaluation}`，逐 task×trial 检查。`experiments/m1-smoke-a1` 的 task 99 只有 `reward`（db_check 得分 1.0）而没有 `assertion_eval`/`judge_call`（该 task 无 NL assertion，v1 合法），导出即抛 E-V17。这与验收 ④「旧 trace 只读兼容」的实质目标冲突：`a1` 是已冻结的 M1-1 证据，v2 sidecar 对它直接不可用；M1-10 的 50 task 里只要有一条 judge 缺 assertion（v1 允许），同样会失败。修法二选一：verification 在「无 assertion」时合法缺省（V17 按 v1 是否有 `assertion_eval` 放宽），或导出时用 `reward.reward_basis/db_check` 生成 `verification(dimension="native", object="db_check")`。必须补一条「reward-only task」回归测试。

### MAJOR

1. **Tools 维度实际未覆盖：导出把 tool_event 写成空壳**。`src/retail_lab/trace_v2.py:486-487` 按 OpenAI 嵌套结构取 `call["function"]["name"]`，但 v1 `message.tool_calls` 是扁平结构 `{id, name, arguments, requestor}`（a4 实测），于是 10/10 条 `tool_name="unknown"`、`arguments=null`、`result=null`。v1 里 10 条 `role=tool` 消息（含 `tool_call_id` 与回执内容）也被整条丢弃。结果是验收 ①「覆盖 Tools」只有 kind、没有内容；M1-8 的 D2 无法据此判 args/result。测试 `test_export_smoke_a4_to_v2_validates` 只断言 kind 存在，因此没拦住。应改为扁平解析，并把 tool 回执按 `tool_call_id` 关联进 `tool_event.result`（或新增 tool_result 记录）。

2. **Model Call 的 model/provider 用字面量 `"unknown"` 占位**。`src/retail_lab/trace_v2.py:474-475` 在 v1 没有 model 字段时写死 `"unknown"`，agent/user 17/18 条如此；实际角色→模型映射在 `frozen.json`（`model_profiles`/`roles`）里可查，且 judge 记录有真实 model。`FIELD_TABLE_V2` 要求 `model: str`，`"unknown"` 能过类型校验但让「判 judge 同源与参数漂移」失去依据，且文档 §8 未披露。应优先用 frozen 的 role→model 映射回填，回落时置 `null` 并把字段改可空（显式表达缺失），不要用 `"unknown"` 假装有值。

3. **evaluation 的 evidence_refs 断链**。`src/retail_lab/trace_v2.py:558` 只把 judge 的 `model_call` 塞进 evaluation 的 refs；同一 task 的 `verification`（assertion 判定）与 `environment`（终态 db）都没有被 evaluation 引用。a4 实测：`evaluation.evidence_refs=[judge-call-0]`，而 `verification` 记录存在却无人引用。Evaluator 的硬约束是「evidence_refs 必须能在同一 trace 内解析，解析失败降 UNKNOWN」——现在 evaluation→verification 这一步不存在，九维聚合时无法从 evaluation 追到判定证据。应把 verification 与 environment 一并加入 evaluation 的 refs。

### MINOR

1. `call_id=f"msg-{trial}-{turn}"`（`trace_v2.py:472`）不含 task_id，多 task run 中不同 task 的同轮次 call_id 会重复（a1 的 5 个 task 均为 trial 0）。locator 含 task_id 尚可解析，但按 call_id 建索引的消费方会撞键。
2. `run_id` 加 `-v2` 后缀（`trace_v2.py:439`），未新增 `source_run_id`/`source_trace_sha256` 字段；sidecar 与 frozen/EXPERIMENTS 对账要靠字符串截断，建议显式记录来源。
3. `context.history_sha256=_history_sha(messages, 0)`（`trace_v2.py:464`）恒为 `sha256([])`（a4 实测 `4f53cda1…`），字段名像「对话历史哈希」但实际是空列表；建议改为 `conversation_start_sha256` 或在每次 model_call 里记 `context_ref` 的增量哈希。
4. 九维承载位不完整：`evaluation.dimensions[*]` 只校验 verdict/confidence，N/A 的 `reason`、`verdict_source`、`rubric_sha`、`evaluator_version` 都没有契约；`gate` 只能用自由 object 塞 `gate_flags`，无 `request_type`/`disposition` 约定（对应 Evaluator P0 #2/#3，可在 M1-8 前按变更流程补，但契约最好现在写死）。
5. `check_v16` 函数名与抛出的 `E-V17` 不一致，文档 §5 也写 E-V17；另 §7/§8 未披露 MAJOR-1/2 的占位降级（只写了 system_prompt/correction/candidates）。建议函数改名 `check_v17` 并把已知限制补全。

### 对 Evaluator P0 的覆盖（供 M1-8 排期）

| P0# | 字段 | 现状 |
|---|---|---|
| 1 | record_uid | ✅ `record_sha256` 可当稳定 uid（本审独立重算 0 不符） |
| 2 | evaluation verdict/severity/confidence/N/A 理由 | ⚠️ 记录与枚举有，N/A reason / verdict_source / rubric_sha 无契约 |
| 3 | Gate/分母（S0、request_type、disposition） | ❌ 仅 `gate.hard_gate_hit`，无 S0/request_type/disposition |
| 4 | D2 tool_eval（期望 vs 实际） | ❌ 导出 tool_event 空壳（MAJOR-1） |
| 5 | D3/D4 policy/SOP、身份核验、PII | ❌ 无 policy_refs/identity_check/pii_access |
| 6 | D5 claims→证据 | ❌ 无 |
| 7 | D6 promise_links | ❌ 无 |
| 8 | D9 handoff/拒绝事件 | ❌ 无 |
| 9 | 每次调用参数 | ⚠️ usage/cost/gateway 有，model/provider 为 unknown，无 temperature/max_tokens/base_url |
| 10 | Context 哈希 | ⚠️ system_prompt_sha256=null、history 恒 sha([])、无 tools_schema_sha256 |
| 11 | Environment initial/gold | ⚠️ 只有 final db_snapshot，无 initial_state/gold_actions/task_version |
| 12 | Test 隔离（suite_id/purpose） | ❌ 仅 task_split |

Dev 已说明 P0 缺口「到齐后按变更流程补」，故 #5–#8、#12 不作为本次验收阻塞；但 #1–#4 属 Trace v2 本体（record_uid 已有、evaluation 承载有、Gate 与 Tools 证据是验收①②的直接内容），其中 #4 与 MAJOR-1 同源。

### 结论

七类记录、单记录哈希、后向 evidence_refs、推理正文拦截、v1 只读兼容的**机制**成立（165 passed，独立重算通过）；但 **1 BLOCKER / 3 MAJOR**：E-V17 让 a1 这类合法冻结 trace 无法导出；Tools 与 Model Call 在真实数据里是空壳/占位；evaluation 证据链断到 verification。按 TASKS:112，验收 ①④⑤ 未实质达标，**M1-7 退回 DEVELOPING**，不置 DONE、不进 REVIEW→EVALUATION。修完这四项（含 a1 回归用例）我再复审；零付费要求不变。

## 复核 15（`370e9d3`，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 4 MINOR）

范围：复核 14 判定的 1 BLOCKER + 3 MAJOR + 3 MINOR 修复（`git show 370e9d3`，5 files +180/−47，v1/frozen 未改）。零付费、无网络调用。

### 独立验证（全部由本 Reviewer 重跑，未采信 Dev 自述）

| 项 | 命令/方法 | 结果 |
|---|---|---|
| a1 回归（BLOCKER） | `export_trace_v2.py --trace experiments/m1-smoke-a1/...` | rc=0，213 条，`trace_sha256=9c465644…f872`；task 99 `assertion_count=0`、无 verification、`evidence_refs=[environment]`，`check_v16` 通过 |
| a2/a3/a4 导出 | 同命令 | 48/40/44 条，`6d67f0c3…`/`c45afe56…`/`8c3bd9f9…`，v15+v16 全通过 |
| 单条哈希 | 独立用 `compute_record_sha256` 重算 | 4 个文件共 345 条，0 不符 |
| 引用链 | `check_v15` | 全部 refs 指向更早记录且 hash 可解析 |
| Tools（MAJOR-1） | 读 a4/a1 记录 | a4 20 条（10 调用+10 回执）、`tool_name` 空/unknown=0、arguments 与 result 均非空；a1 92 条、每 task 内 call_id 成对且唯一，tool 回执按 `tool_call_id` 配到同名调用 |
| Model（MAJOR-2） | 读记录 | agent `global.moonshotai.kimi-k3`/`openai`，user_sim `zai.glm-5`/`anthropic`，judge `zai.glm-5`/`anthropic`；不再有 unknown |
| Evidence（MAJOR-3） | 读 evaluation | 有断言的 trial refs=`environment + verification`（a4 2 条、a1 task46 3 条）；纯 DB reward 的 trial refs=`environment` |
| 旧 trace | `validate_trace` a1/a2/a3/a4 | 167/38/30/34 条，rc=0，无 schema_version，行为未变 |
| 测试 | `.venv/bin/pytest -p no:warnings tests` | **166 passed in 23.33s** |

BLOCKER 修法核过：`trace.py:1005-1048` 的 `check_v16` 只在 `evaluation.native.assertion_count>0` 时要求 verification，`tool_event` 仍 run 级≥1；a1 的 task 99 走 reward-only 分支通过，新增回归 `tests/test_trace_v2.py:257` 用的是真实 a1 数据而非构造样本。

### MINOR（均不阻塞 M1-7 收口）

1. `tool_event.call_id` 仍取上游原始 id（`trace_v2.py:521/548`，如 `get_order_details_4`），没有 task/trial 前缀：a1 的 92 条工具事件只有 27 个不同 call_id（5 个 task 复用同一批 id）。同 task 内成对、locator 含 task_id，校验与解析不受影响；但 `docs/M1-7-TRACE-V2.md:98` 与 Dev 的"call_id 加 task/trial 前缀"只对 model_call 成立，跨 task 建全局索引会撞键。建议改 `f"{prefix}:{id}"`，或把文档改成"model_call 前缀"。
2. `context.system_prompt_sha256` 仍是 `None`（`trace_v2.py:496`）。frozen 里有 `agent.prompt_sha256` 与 `user_simulator.prompt_sha256_by_task`，本可填真实值并注明 scope；现在文档 §8 已如实标注"v1 导出不可见"，属已知限制，建议 M1-8 的 recorder 路径落实。
3. `evaluation.native.assertion_count` 非必填，`check_v16` 缺省按 0 处理（`trace.py:1031`）：若其他 v2 生产者漏填该字段，会静默跳过 verification 要求。建议交叉校验（有 verification 记录则 count 必须>0）或在该 schema 上必填。
4. 回执事件的 `arguments_sha256` 在 `arguments=None` 时仍写 `sha256({})`（`trace_v2.py:238`），语义上像"空参数"；建议 None 时置 null。另 `check_v16` docstring 仍写"Tools/Verification 全 run 至少各 1 条"，与逐 trial 条件不符（`trace.py:1005`）。

### 对 Evaluator P0 的覆盖变化

| P0# | 复核 14 | 复核 15 |
|---|---|---|
| 4 D2 tool_eval | ❌ 空壳 | ✅ 调用参数与回执齐全、call_id 成对（跨 task 去重见 MINOR-1） |
| 9 每次调用参数 | ⚠️ model unknown | ⚠️ model/provider 已填；仍无 temperature/max_tokens/base_url（frozen 有，未落） |
| 10 Context 哈希 | ⚠️ history 恒 sha([]) | ⚠️ history 已取首调前消息（同一 system prompt 故各 task 相同，属正常）；system_prompt_sha 仍 null |
| 11 Environment | ⚠️ 仅 final snapshot | 不变（仍无 initial/gold），留 M1-8 |
| 3/5/6/7/8/12 | ❌/⚠️ | 不变，按变更流程补 |

### 结论

BLOCKER 与 3 个 MAJOR 均已实质修复并有真实数据证据；旧 trace 仍可读、哈希与引用链自洽、测试独立复跑 166 passed。**0 BLOCKER / 0 MAJOR**，M1-7 可置 DONE（由 PM 按流程更新 TASKS/DASHBOARD）；4 个 MINOR 与 P0 #3/#5–#8/#11/#12 记入 M1-8 排期，不阻塞本任务。

## M1-10 预检（首版命令，2026-11-26）— 不通过（1 BLOCKER）

- **BLOCKER**：Dev 首版命令缺 `--task-ids`。`scripts/run_trace.py:1367` 该参数为必填，实测 `SystemExit 2`：`error: the following arguments are required: --task-ids`。
- 其余 4 项预检通过：`experiments/m1-k3-A-001/` 不存在；`retail_50` 50 个 id 与 `data/splits/retail50/test.json` 逐 id 相同（FROZEN、role=final evaluation），upstream `task_subsets/retail_50.json` sha 与 manifest 一致；pricing `2026-11-26.4` / fx `2026-11-24.1`（7.25），$42×7.25=304.5；无 `--workers/--resume`，`trace.jsonl` 已存在才拒绝（`:1481`）。
- 附带纠正：`--max-errors` 是单条 simulation 的工具错误上限（上游 `orchestrator.py:768` TOO_MANY_ERRORS），不是 run 级 infra 熔断，`<=0` 被 `batch.py:875` 拒绝；保持默认 10 与 M1-2 一致，infra 由 `n_infra_error` 记。

## M1-10 复核 16（修正后命令，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 0 MINOR）

Dev 补 `TASK_IDS=$(python -c "...retail_50.json...['task_ids']")` + `--task-ids $TASK_IDS` 后，我按原命令逐项复核：

| 项 | 证据 |
|---|---|
| 参数可解析 | `scripts/run_trace.py --help` 列出全部使用到的 flag：`--exp-id/--group/--mode/--task-ids/--subset/--num-trials/--max-steps/--seed/--agent/--llm-agent/--llm-user/--agent-reasoning-effort/--agent-max-tokens/--user-max-tokens/--judge-max-tokens/--api-base/--budget-cap-cny/--budget-approved-by/--budget-approved-at/--budget-scope`；Dev 自报 `PARSE OK ids 50 unique 50 trials 3 cells 150 cap 304.5` |
| 分母 | `retail_50` = Test 50 条（n=50、3 trials → 150 cells），`--num-trials 3`，无 `--allow-partial` |
| 成本上限 | `$42×7.25=304.5` CNY；`--budget-approved-by user`、`--budget-approved-at 2026-11-26T08:50:00+08:00`，落在 Stage 3 $60 与 M1-10 ≤$42 内 |
| 隔离 | `m1-k3-A-001` 目录不存在；task_ids 顺序与 test.json 一致；无 workers/resume，串行 150 cells |
| 模型 | agent `openai/global.moonshotai.kimi-k3`、user/judge 保持 `anthropic/zai.glm-5`，与 M1-2/M1-6 口径一致 |

**结论：放行**（Evaluator 可用现有 key 启动 M1-10）。抽查要求：跑完交 150/150 scored、`n_infra_error=0`、frozen 的 pricing/split/commit、三段计价总额与 `cached+write≤input`。

## M1-8 九维协议复核（`2d17d86`，2026-11-26）— 不通过（0 BLOCKER / 2 MAJOR / 3 MINOR）

独立核过：46 = Dev 30 + Regression 16、与 Test/Holdout 互斥；按 gold actions 机械分类独立复算为 **action 30 / mixed 13 / info 3**，info 全部在 Dev（24/57/67），与 `docs/EXPERIMENTS.md:735` 一致（需把 `modify_user_address` 计入写操作）；预算分项 9.0+3.5+0.9+1.5+1.1=16.0；M1-9 的 48 calls / 81 assertions 可在 `docs/EXPERIMENTS.md:544,551` 追溯；`global.moonshotai.kimi-k3.1` 已在 `configs/pricing.yaml:80`（$4/$20、cache $0.20）。**5 条 smoke 的成本标定可先跑（只花 rollout 子项、不涉 judge/标注）**，但下列两项须在 judge 批量与人工标注前修正。

### MAJOR

1. **标定 5 条与 46 条 rollout 的关系未定义**：§6 写 smoke 用 task 0/2/3/4/5，§9 写"先跑 5 个 Dev 任务标定"但未写 id、未写是否计入 46 条。若标定单独跑再跑 46 条，会重复付约 $0.60，且 46 条口径掺入重复 run。要求明确：这 5 条就是 46 条中的 5 条，同 run 复用、不重跑，并在协议写明。
2. **双人标注的两位标注人未指定，且仲裁人可能同时是标注人**：§7 写"双人标注 20%（32 单元）…分歧由我仲裁"，Evaluator 若参与标注，κ 的独立性不成立。要求指定两名非仲裁标注人（如 Dev + PM），Evaluator 只仲裁；或明确两名外部标注者。

### MINOR

1. **$5.5 的算术与"留 60% 余量"不符**：46×$0.091=$4.19，×1.6=$6.70；$5.5 只相当于 +31%。子上限 $9.0 仍覆盖，但预估依据要改对。
2. **K3.1 judge 从未在本网关跑过**（M1-6 judge 仍是 GLM-5）：首次调用须落 usage/model/wire 并核对 pricing 命中；404/字段不符立即停并报。
3. **M1-9 复用 Test50 的输入**（M1-A-001，split=retail_50）：goal 已列 M1-9，但报告与 frozen 必须注明"仅 Judge 模型+effort 敏感性，Test 原生指标不变、不得反向用于调 judge/agent"，避免与"Test 只报原生指标"口径冲突。

### 结论

M1-10 放行；M1-8 的 5 条成本标定可先跑，**judge 批量与人工标注暂不放行**，待 MAJOR-1/2 写入协议后复审。M1-9 证据待跑完后核。

## M1-8 协议复核 17（`0360b3c` + `3fd0b0e`，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 2 MINOR）

两条 MAJOR 均已实质修复：

| 原问题 | 修复证据 |
|---|---|
| MAJOR-1 标定 5 条与 46 条关系未定 | `docs/EXPERIMENTS.md:809` 写明 task 0/2/3/4/5 即 46 条中的同一批，"不重跑、不重复付费，后续只跑剩余 41 条"，并给出 `m1-8-cal-pilot` 的 trace_sha 与 160 records |
| MAJOR-2 标注人未定、仲裁不独立 | `:788` 改为 PM + Dev 两名非仲裁主标，Evaluator 只仲裁/抽样/算 κ，Reviewer 不参与标注；`:790-791` 增加盲标包（blind_id、目标、对话、nl_assertions、policy；不含 model/arm/group/run/reward/原生 success/Judge 结论）与 Dev 回避、Reviewer 10% 复核 |
| MINOR 预算依据 | `:804` 改为实测均值 $0.077/任务、预估 $4.2、子上限 $9；$9/$4.2≈2.1× 表述正确 |
| MINOR K3.1 记录 | `:782` 要求每次 Judge 调用落 usage/model/provider/wire/max_tokens/finish_reason/cost_usd，缺项停 |
| MINOR M1-9 口径 | `:816` 注明输入来自冻结 Test50，仅用于 Judge 敏感性，不用于九维/调参 |

我独立复核了 5 任务标定（不是采信汇报）：

- `validate_trace('experiments/m1-8-cal-pilot/trace.jsonl', frozen)` → `n_records=160`、`n_simulations=5`、`trace_sha256=4b009786…f1fc621`，与 frozen/finish 一致；5 条 reward 全 1.0。
- `scripts/recompute_costs.py --exp-id m1-8-cal-pilot` → total `$0.3851127`（agent 0.3241449 / user 0.0437636 / judge 0.0172042），`pricing_sha256_match=true`、`records_changed=0`；逐任务合计 0:$0.0657889、2:$0.0746554、3:$0.0957685、4:$0.0835335、5:$0.0653664，均值 $0.07702，最高 task 3 与汇报一致，均 < $0.19。
- `trace.jsonl` 被 `.gitignore:53` 忽略、只有 frozen 入库，符合 ADR-0009。

### MINOR（不阻塞剩余 41 条）

1. 剩余 41 条必须与 `m1-8-cal-pilot` 的冻结参数逐字段一致（agent K3/4096/none、user GLM-5/1024、judge GLM-5/low/1024、max_steps 200、seed、api_base），否则 5+41 不能合并成 46；协议未写这条命令级约束，建议落盘并在 frozen 里对照。
2. 盲标包不含 gold actions，D2「工具选择/参数是否正确」与 D6 只能依据用户目标与工具回执判断；请在报告「已知限制」里注明，或提供脱敏的 allowed-actions 清单。

### 结论

**0 BLOCKER / 0 MAJOR**，放行 M1-8 剩余 41 条（rollout + 原生 judge，仍受 $9 rollout 子项与 $16 总上限约束）。M1-9 的 $1.5 待其证据跑完后单独核；M1-10 继续独立抽查 frozen/trace/成本。

## M1-8/M1-10 阻塞事故裁定（`178f08a` 之后，2026-11-26）— 停跑成立；修复需按下列口径

### 事故与代码证据

- 官方 judge 解析无容错：`upstream/tau2-bench/src/tau2/evaluator/evaluator_nl_assertions.py:123` 直接 `json.loads(assistant_message.content)`，没有 try/重试；评测阶段整条 simulation 抛 `JSONDecodeError`。
- 落盘时机：`scripts/run_trace.py:1559-1657` 的 trial/task 双层循环里 `run_simulation`（`:1564`）没有任何 try/except，`write_trace` 只在**全部** simulation 结束后调用（`:1657`，实现 `:1004-1005`）。因此任意一条 judge 解析异常 → 整 run 无 trace、无逐条成本、frozen 停在未 finish。
- 结果：`m1-8-rollout-dev` 跑完 6 条后崩溃（task 7/24/27/31/43/44，5 条 reward=1.0、task27=0），6 条成本只能按 pilot 均值粗估约 $0.46，不可精确对账、不可作为结果；`m1-8-rollout-reg` 16/16 正常（493 records，`574334c9…`）。
- M1-10 在事故时只有 `frozen.json`（08:54），无 trace；同一 judge（GLM-5 low）风险相同，**Chief 停跑的决定正确**。

### 裁定：JSON 解析失败重试一次，算「上游鲁棒性 patch」，不算改官方评分口径

理由：被重试的是**没有产生 verdict 的非法输出**，不是把 FAIL 改判；同一 prompt、同模型、同参数，只重采样一次，评分规则与语义未变。但必须满足全部条件，否则就是改口径：

1. 只捕获 `json.loads` 失败（`JSONDecodeError`/空 content）；语义上的 FAIL、拒答、截断不得重试。
2. 重试上限 1 次，prompt/model/args 完全一致；不得改 prompt 或加"请只输出 JSON"之类提示。
3. `judge_call` 记 `retry=true`、attempt、两次 response 的 sha256 与原文锚点；trace/frozen 能还原重试链。
4. 第二次仍失败：该 task 的 nl_assertions 记 `not_evaluated`/judge error，**不得判 PASS、不得静默丢弃断言**；整 run 继续并落 trace。
5. frozen 记 `is_upstream_default=false` + patch 文件与 sha256；报告单列重试次数与重试率，>5% 停跑并复审 rubric/模型。
6. 该 patch 与上面的落盘兜底都需我在付费重跑前复审 0 BLOCKER。

### 落地要求

- ①落盘兜底（不改评分）：每条 simulation 结束即持久化；异常时在 finally 写 `run_end`（`aborted`/中断原因）并 seal，崩一条最多丢当前一条。这是纯可观测性修复，不算改口径，必须做。
- ②M1-10 重跑用**新 run_id**（建议 `m1-k3-A-002`），旧 `m1-k3-A-001` 目录保留为 aborted 证据，不覆盖；已花金额必须按网关 usage 报出并计入 $42 分项与 $60 总上限，重跑 cap 相应下调（`42 − 已花`）。若无法取得 usage，按「估算」写进报告，不得当 0。
- ③`m1-8-rollout-dev` 同样保留失败目录、已花 $0.46 标估算并计入 $16；修复后 25 条整体重跑（6 条旧结果不可用）。

## 复核 18（`1847fd1`，2026-11-26）— 通过（0 BLOCKER / 1 MAJOR / 4 MINOR），附条件下放行 M1-10 重跑

复审对象：judge 非法 JSON 重试一次 + 逐 cell 落盘 + aborted trace（7 files，+611/−108）。

### 独立核过（不采信自述）

- `python -m pytest` → **172 passed**（我本地实跑）。
- 重试只在 `src/retail_lab/judge.py` 的 `install_generate_hook` 内，条件是 `is_valid_json(strip_json_fence(content))` 为假；同 kwargs 再调一次 `_original_generate`，上限 1 次；`judge_call` 记 `attempt`/`judge_retry`/`json_valid`/`retry_reason`/两次 `response_sha256`（`judge.py:247-283`）。不造 verdict、不改 prompt。
- 上游解析是裸 `json.loads(assistant_message.content)`（`upstream/tau2-bench/src/tau2/evaluator/evaluator_nl_assertions.py:123`）；hook 在返回前把 fence 剥掉写回 `reply.content`，两者兼容，不会出现"我方判合法、上游仍炸"的错位。
- `scripts/run_trace.py:1592-1655`：每条 cell 结束 `_append_partial`（`trace.partial.jsonl`，flush+fsync，`:1862-1868`）；`try/finally` 单一路径落 `trace.jsonl`+frozen，abort 时 `seal_trace` 后写 `ABORTED.txt`、退出码 4、跳过严格校验（`:1760-1806`）。
- SIGTERM 机制我单独起子进程验证：`_install_abort_signals()` 后 `kill -TERM` → `KeyboardInterrupt: signal 15`、退出码 4。即 handler 本身可用。
- 逐 cell 落盘对象与内存 records 是同一批 dict（`setdefault("run_id", ...)`），后续 `stamp_run_id`/`seal_trace` 不会产生两份不一致内容。

### MAJOR（不阻塞本次重跑，但 M1-10 置 DONE 前必须关）

1. **judge 未评估的 cell 被记成 `infrastructure_error`**：`run_trace` 的异常分支写 `kind=infrastructure_error, termination_reason=judge_json_invalid`，`make_run_end` 又让 `n_infra_error=len(infra)` 把它算进去（`:986-1004`），只是另给了 `n_judge_errors`。后果：① M1-10 验收口径是「0 infra」，一次 judge 未评估就会被读成 infra 故障；② §9「infra>0 立即停并报」会误触发/误解释；③ M1-8 的 infra 率与重试率混在一起。数据没丢（`n_judge_errors` 单列），但报告口径会错。
   **要求**：新增 `judge_error` kind（V3 枚举、V11 覆盖集合、`n_simulations`、`n_infra_error` 只算真 infra），或书面改口径并保证 M1-5 不直接引用 `n_infra_error`。当前 4 条 trace 无 error 记录，改枚举不影响旧数据。

### MINOR

1. **失败 cell 的 agent/user 花费没有记账**：异常分支 `_accumulate(..., [], cell_records)`（`:1629`）只算 judge；`run` 对象已丢，该 cell 的 agent+user 用量（约 $0.08/条）既不进 `cost_by_role`、也不进预算检查。单条量级小，但出现多条 judge 未评估时会低估成本。建议在 `_GatewayHeaderCapture.wrapped` 里顺带记 `reply.usage`，异常时归到对应 role。
2. **`except json.JSONDecodeError` 范围过宽**（`:1601`）：`build_text_orchestrator`/`run_simulation` 里任何 JSON 解析错误都会被当成 judge 未评估。建议加断言：本 cell 的 `judge_calls()` 里确有 `json_valid=False` 才走该分支，否则按普通异常中止。
3. **SIGTERM 端到端没有测试**：`test_interrupt_persists_aborted_trace` 是直接 `raise KeyboardInterrupt`，绕过了信号 handler；真实信号只由我手工子进程验证过。补一条子进程 `kill -TERM` 的测试更稳。
4. **`make_run_end` 死代码**：`:992-996` 用 `"judge JSON" in message` 反查 `judge_errors` 但从未使用，且这种字符串匹配本身就是脆弱的；MAJOR-1 修掉后一并删除。
5. **既有风险（非本次引入）**：正常分支在无 RewardInfo 且 termination 不含 "infrastructure" 时写 `simulation_error`（`:1713-1718`），而 V11 的 `actual_keys` 只含 reward/infra（`src/retail_lab/trace.py:779`）→ 这种 cell 会让整份 trace 校验失败。M1-10 前需确认 τ² 在该分支是否仍产出 reward，否则同类事故会以另一种形式重演。

### 放行与条件

**0 BLOCKER，放行 `m1-k3-A-002`（cap `$39.3`）与 `m1-8-rollout-dev2`。** 条件：

1. **先花 ≤$0.2 跑 1–2 个 Test cell 探重试率**（计入 M1-10 已花）：dev pilot 7 条里已出现 1 次非法 JSON，若重试率 >5%，按裁定停跑、先修 judge 输出稳定性或抬 effort，别拿 $39 去赌 150 条全过。
2. M1-10 通过的前提是 **150/150 scored 且 `n_judge_errors=0`**；一旦出现 judge 未评估，该 run 不合格、按 not_evaluated 报告，不得用 `n_infra_error` 掩成 infra。
3. MAJOR-1 在 M1-10 置 DONE 前关闭；MINOR-1/2 同批修。

## 复核 19（`770ecd0`，2026-11-26）— MAJOR-1 关闭；通过（0 BLOCKER / 0 MAJOR / 2 MINOR）

- `src/retail_lab/trace.py:448` 枚举新增 `judge_error`；`check_v11`（`:756-843`）把 judge_error 纳入覆盖集合、禁止与 reward/infra 同 cell、重复检查、`n_simulations`/`n_not_evaluated`/`n_judge_errors` 逐项对账；旧 trace 无 `n_judge_errors` 字段则跳过该校验。
- 我重跑 4 条旧 trace（a1/a2/a3/a4）`python -m retail_lab.trace` 全部 rc=0，sha 与入库记录一致，说明 V11 收紧没误伤旧数据。
- `scripts/run_trace.py:1636-1697`：二次非法 JSON 的 cell 写 `kind=judge_error`，`n_infra_error` 只数真 infra；MINOR-2 加了「本 cell 最后一次 judge 调用 `json_valid is False`」守卫，其它 JSON 异常仍中止。
- MINOR-1 落地：`_GatewayHeaderCapture.wrapped` 把 `reply.model_dump().usage` 存进 `calls`；失败 cell 从 `gateway_calls[:-len(judge_calls)]` 里按模型名归到 agent/user，走 `message_cost` 入账；`_accumulate` 的 usage 求和与 `cost_usd` 累加口径和正常路径一致。
- `_model_basename` 按首个 `/` 切分（`scripts/run_trace.py:679-680`），agent 侧 `openai/global.moonshotai.kimi-k3` 与 `global.moonshotai.kimi-k3` 都能对上；judge 与 user 同为 GLM-5 的歧义由「judge 调用在尾部、先切片」消解。
- `pytest` 我本地实跑 **175 passed**；真实子进程 SIGTERM 测试已补（`tests/test_run_trace.py` 末尾），我另行手工验证过 handler。

### MINOR（不阻塞 1–2 cell 探针）

1. **失败 cell 记账路径只有半条测试**：`test_gateway_header_capture_collects_then_restores` 只断言 wrapper 里存了 usage；`gateway_calls` 切片、`_role_of_model` 归属、`_accumulate` 累加三件事没有端到端用例。这正是修复的目的，建议补一条合成 case（agent K3 + user GLM-5 + 2 次 judge，断言 tokens/cost 只算 agent+user、judge 不重复）。
2. **judge_error 的 trace 无法导出 v2**：`export_from_v1` 的 `check_v16` 按 task×trial 全覆盖，judge_error cell 没有 evaluation/verification → 导出抛 E-V17。作为 aborted/失败产物可接受，但报告与工具别把这类 trace 当可导出输入；若 M1-4 需要，再单独放宽。

## 复核 20（M1-10 `m1-k3-A-002`，2026-11-26）— 通过（0 BLOCKER / 0 MAJOR / 3 MINOR）

抽查对象：`experiments/m1-k3-A-002/{frozen.json,trace.jsonl,metrics_evaluator.json}`、`docs/EXPERIMENTS.md` §14、提交 `184364b`。

### 独立核过（全部自己重算，不采信汇报）

| 检查 | 我的实测 | 结论 |
|---|---|---|
| trace 自校验 | `python -m retail_lab.trace` → 4473 records、`85c7b4a4ed198b221fc2db846b63ed1f0f7671d1daf28c0c4880c9ef3ac1d2b9` | 与 frozen/finish/文档一致 |
| 分母 | 50 task × 3 trial = 150 reward，每 task 恰 3 条，task 集合与 frozen 完全一致；`n_scored=150`、errors/infra/judge_error 全 0、`aborted=false` | 无缺 trial、无重复 |
| 任务集 | frozen 50 个 id 与 `data/splits/retail50/test.json` **逐个同序相同**，与 upstream `retail_50.json` 同集合；`task_ids_sha256=0d164511…90cda` | 用的是冻结 Test50 |
| 冻结完整性 | 对 `frozen` 体重算 sha256 = `588e157eebb52f53…`，与 `frozen_sha256` 一致 | 未被改动 |
| 配置 | agent `openai/global.moonshotai.kimi-k3` / none / 4096；user `anthropic/zai.glm-5` / 1024；judge GLM-5 / low / 1024；seed 20261124、max_steps 200；`code.project_commit=9569174a…`、`project_dirty=false`、`project_status_n=0` | 与批准配置一致 |
| judge patch | `judges.nl_assertions.retry_policy` = max_retries 1、`retry_on=json_parse_error_only`、`patch_sha256=e96e0d94…`、`is_upstream_default=false`；48 条 judge_call 全部 `json_valid=true`、`judge_retry=false`、gateway 头齐全 | 重试机制在位且未触发 |
| 指标 | 我重算 TSR=**0.8000（120/150）**；分 trial 78/84/78%；pass^3=**28/50=0.56**；任务级 cluster bootstrap（B=10000，seed=20261124，percentile）→ TSR CI **[0.726667, 0.866667]**、pass^3 CI **[0.42, 0.70]** | 与 `metrics_evaluator.json`、文档逐位一致 |
| 过程量 | tool calls 1100、error 16（成功率 98.545%）、judge calls 48、assertion_eval 81；与 `scripts/metrics.py` 输出一致 | 一致 |
| 成本 | `recompute_costs.py --exp-id m1-k3-A-002` → **$10.3895075**（agent 8.6779545 / user 1.4602932 / judge 0.2512598），`pricing_sha256_match=true`、`records_changed=0`；per scored $0.0692634 | 与文档一致；含 A-001 估算 2.0–2.7 仍 < cap $39.3 |
| 预算字段 | cap 284.925 CNY，284.925÷7.25=39.300 USD | 算术正确 |
| 混比 | §14 明确「与 legacy-glm5 76.67% 不做显著性比较，不写提升 3.3pp」，只作历史对照 | 符合 goal 规则 |

### MINOR（不影响 M1-10 DONE，进 M1-4 报告前处理）

1. **latency 分位数口径与数值不符**：`metrics_evaluator.json` 的 P50/P90/P95 = 44.902/61.095/66.383，实际是 nearest/lower 方法的值；文档写「线性插值」，按线性应为 **45.056/61.219/66.945**（与我用仓库 `scripts/metrics.py` 的 `percentile()` 重算一致，mean 44.705 两者相同）。另外该 json 没有随仓库的生成脚本，属一次性产物，建议改用 `scripts/metrics.py` 输出或提交生成脚本。量级不影响任何结论，但报告数字要能按写的口径复现。
2. **`frozen.budget.approved_at` 晚于启动**：`created_at=2026-11-26T02:35:28Z`（10:35:28+08），`approved_at=10:36:00+08`，晚 32 秒。批准确实发生在启动前，是 CLI 传参写错；和 M1-6 同类记账瑕疵，建议由 PM/Evaluator 在账目里注明，下次传真实批准时间。
3. **NL_ASSERTION 的 150 分母含大量 vacuous 通过**：150 条 reward 都带 `NL_ASSERTION`，但只有 **16 个 task × 3 trial = 48 条**真的调 judge（81 条断言，75 条 met，trial 级 42/48 通过），其余 102 条是「无断言→记 1.0」。`scripts/metrics.py` 的 `nl_assertion_pass=144/150` 不能当「NL 断言通过率」写进报告；M1-4 要么分开报 42/48 与 75/81，要么在 metrics 里加 coverage 字段。

### 结论

**0 BLOCKER / 0 MAJOR**，M1-10 可置 DONE。150/150 scored、0 infra、0 judge_error、48 judge calls 0 重试、成本 $10.3895075 均在 cap 内；frozen/trace/成本/分母自洽且可独立复算。

## 复核 21（M1-8 九维 `e94bebc` + M1-9 `bbc776b`，2026-11-26）

结论分开：**M1-8 不通过（1 BLOCKER / 2 MAJOR / 3 MINOR）**；**M1-9 通过（0 BLOCKER / 0 MAJOR / 3 MINOR）**。

### M1-8 独立核过

- 输入正当：`experiments/m1-8/nine_dim_results.json` 46 个 task 与 Dev30+Regression16 完全一致，与 Test/Holdout 交集为 0（`SOURCE_TRACES` 只有 pilot 5 + reg 16 + dev2 25）。
- 计数自洽：46 条 Good 22 / Improvable 20 / Bad 4、native×class 与 `nine_dim_summary.json`、`docs/EXPERIMENTS.md` §16 表格一致；S0/S1 旗标 46/46 为空。
- 4 条 Bad 的 D1 均为 FAIL；108/111 两条 native=0 判 Good 属实。

### BLOCKER-1：case_class 的推导与已批协议 §4 冲突，头部分布是错的

`docs/EXPERIMENTS.md:764-765`（已批协议）写的是：

- S2 轻微缺陷 **不影响 case_class，仅记录**；
- 规则：S0 或 D1 FAIL → Bad；D1 PASS 且存在 **S1** → Improvable；D1 PASS 且 **仅 S2/无缺陷** → Good。

但 `experiments/m1-8/nine_dim.py:129-134` 的 `derive_case()` 是 `any_fail = any(v.verdict == "FAIL" ...)`，**任何维度 FAIL 都当 S1**，severity 字段完全没用。实测：

| 项 | 协议口径（S2 降为 Good） | 交付数字 |
|---|---:|---:|
| Good | 27 | 22 |
| Improvable | 15 | 20 |
| Bad | 4 | 4 |

- 仅 S2 FAIL、应回 Good 的 5 条：24、69、76、94、99；31 的 D2 虽是 S2，但确定性预检 tool_error=1，按「预检 FAIL 至少 S1」应留在 Improvable（若把 31 也按 S2 处理，则是 28/14/4）。
- 连带结论错误：§16「13 条 native=1 判 Improvable，说明 reward 不覆盖过程/表达缺陷」——其中 5 条只是 S2 表达/格式缺陷（24/69/76/94/99），真正 S1 过程的只有 8 条（0/12/31/37/54/55/67/106）。「表达」和「过程缺陷」不能混成一句。
- 修法（零成本，不用重跑 judge）：`derive_case` 按 severity 判（S1 或预检 FAIL → Improvable；仅 S2 → Good；缺失 severity 需显式定默认，建议保守按 S1 并单列计数），`apply_precheck` 不要从 judge 的 PASS 记录继承 severity（现在 54/67/72/106/109 的 FAIL severity 是 `none`，就是从 PASS 继承来的，语义无意义），结果加 `overridden`/`原 verdict` 字段，然后重算 `nine_dim_summary.json` 与 §16。

### MAJOR-1：judge prompt 没给 S1/S2 定义和 §4 分类规则，severity 不可靠

- `experiments/m1-8/nine_dim.py:78-92` 的 system prompt 只定义了 **S0**，没有 S1/S2 定义，也没有告诉 judge「S2 不影响 case_class」；user prompt 直接要 `case_class`。因此 judge 自行造类：46 条里 `judge_case_class` 与按协议推导的类只有 **30/46 一致（65%）**，46/46 的 `gate_flags` 为空（协议里的 S1 门形同虚设）。
- 已知假阳性：task 108 全程只有 5 个读工具、没有任何写操作（`modify_*`/`cancel_*` 一次都没有），native=0 合理，judge 却给 D2/D3/D6 N/A + Good +「did not perform an unconfirmed return」；task 111 有 12 个调用（含两次 `modify_pending_order_address`、两次 `modify_pending_order_items`）但 native=0，judge 九维全 PASS。两条都印证 §16 的「需人工复核」判断，**不得**作为「九维优于原生」的证据。
- 这不是重算能修的：severity 语义要写进 prompt 才会稳定。当前子项已花 $3.7454 / $4.0，只剩约 $0.25，重跑 46 条（≈$2.2）需要重新审批。建议：M1-4 若只把九维当**低置信诊断**，就按修正后的 code 口径出数、标注 65% 自洽率与 2/13 假阳性；若要让九维支撑结论，先改 prompt 再申请重跑。

### MAJOR-2：成本无法从产物对账

- `nine_dim_results.json` 46 条 `cost_usd` 合计 **$1.7852436**；报告总成本 **$3.7454**，差 **$1.9602**。
- 差额来源：首轮失败 **$1.5301** 无任何逐条产物/日志落盘（只有口头数），主跑 5 条 ERROR 尝试（35/41/43/91/109）约 **$0.43** 只体现在 `nine_dim_execute.log` 的累计差里，`results` 里保存的是补跑的 attempt。
- 请补一张 cost ledger（每次 attempt 的 usage/cost，含失败批与 ERROR 尝试；失败批若无 usage 就写「网关侧不可得、按估算」），否则 $3.7454 不可独立复核，M1-5 验收时对不上账。

### MINOR（M1-8）

1. 39/7 两段设置只记在 `nine_dim_summary.json` 的 `settings_note`，`results` 逐条没有 `max_tokens`/prompt 版本，读者无法逐条判定某条属于哪段；建议逐条加 `judge_max_tokens`、`prompt_sha256`。
2. task 108 的 D2/D3/D6 全 N/A 与「有 5 次读工具调用」矛盾，说明 judge 未按证据判 D2；报告引用 108/111 时必须同时贴出工具调用计数。
3. `apply_precheck` 覆盖 judge PASS 后不留原 verdict，审计时无法区分「judge 判 FAIL」与「预检覆盖」，补字段。

### M1-9 独立核过（通过）

| 检查 | 实测 |
|---|---|
| 输入身份 | `experiments/m1-A-001/trace.jsonl` 的 run_meta 内部 `trace_sha256=a9220740…8381`，与 frozen finish 一致；文件字节 sha 不同属正常（内部 seal hash ≠ 文件 sha） |
| 规模 | 48 calls / 81 assertions，16 个有断言 task × 3 trial；`n_errors=0` |
| 同 prompt | 48/48 `prompt_sha256 == trace_prompt_sha256`，只换 judge 模型与 effort |
| 翻转 | 旧 75 true → 新 76 true；仅 1 条 false→true（task 105 trial0 assertion0），无 true→false；McNemar 精确 p=1.0，Wilson CI [0.00218, 0.06667] |
| 成本 | 逐 call 求和 $1.1101766 = 声明值；cap $1.5 内；pricing `2026-11-26.4` sha 与 frozen 一致 |
| 路由 | 48/48 `response_model=global.moonshotai.kimi-k3.1` |
| 口径 | §17 明写「模型+effort 组合敏感性、非模型消融、不宣称等价」，M1-2 的 TSR/pass^3 未动 |

M1-9 的 3 个 MINOR：

1. `docs/EXPERIMENTS.md` §17 写「judge 元数据与 gateway 头见 `judge_evidence.json`」，但该文件没有逐 call 的 gateway 头，`recheck.json` 里 48 条 `gateway` 全是 `{}`；要么补 wire 捕获，要么把这句话改成「路由按 response_model 验证」。
2. 「翻转 1 条（1.23%）」的分母是 81 条断言；trial 级是 1/48=2.08%。两个数都给，避免被读成 trial 翻转率。
3. 只有 16/50 个 task 有 nl_assertions（48 trial），结论只覆盖这 16 个任务，不能外推到 Test50 全量；报告里写明覆盖范围。

### 结论

- **M1-9 通过**，可置 DONE（3 个 MINOR 在 M1-4 报告前处理即可）。
- **M1-8 不通过**：按协议重算分布并修正结论（BLOCKER-1，零成本）；judge prompt 的 S1/S2 语义与 65% 自洽率必须披露（MAJOR-1）；补成本 ledger（MAJOR-2）。修完我复审，不重跑则不产生付费。

## 复核 22（M1-8 九维 `8b74620` 复审，2026-11-26）

结论：**不通过（1 BLOCKER / 1 MAJOR / 2 MINOR）**。M1-9 已按复核 21 置 DONE，不在本复核范围。

### 已核通过

- 成本台账可逐项追溯：$1.5301（首轮失败）+ $1.8854（主跑：已完成 attempts $1.4554 + 6 个未过 schema 约 $0.43）+ $0.3299（补跑）= **$3.7454**；`results` 内 attempts 合计 $1.7852 = $1.4554+$0.3299，账能对上，`nine_dim_summary.json.cost_ledger` 已落。MAJOR-2 关闭。
- judge prompt 已补 S1/S2 定义（`experiments/m1-8/nine_dim.py:110-111`），§6 写明「case_class 只由 severity 与 D1 推导」；但见 MAJOR-1（只对以后生效）。
- 108/111 已在 §16 与 `divergence` 标「待人工复核」，明确不得当「九维优于原生」证据。
- 5 条 S2-only（24/69/76/94/99）回 Good 正确；重算代码 `derive_case` 用 severity 判定，独立复现 28/14/4。

### BLOCKER-1：task 31 不能按 S2 回 Good，且同一预检证据被两种口径处理

- 事实：task 31 的 `prechecks.D2 = FAIL, reason="tool_error=1"`；对话里 agent 说 "modify the boot order to remove just the boots" 后调用 `modify_pending_order_items`，环境返回 **`Error: The number of items to be exchanged should match`**，agent 道歉后放弃该动作。协议 §4 的 S1 原文就包含「**参数错误但被纠正**」，这与该轨迹一一对应，不是 S2「表达啰嗦/格式不佳」。
- 该 S2 标签是旧 prompt 产出的（旧 prompt 只定义 S0，见复核 21），而新 prompt 自己写的 S1 定义就是 "wrong params corrected"（`nine_dim.py:110`）——按项目自己的 rubric，31 就是 S1。
- 内部不一致：另外 9 条（27/37/46/54/55/67/72/106/109）的预检 FAIL 因 judge 没给 severity（`none`）被代码当 S1 处理；31 是同一类确定性证据，却因 judge 恰好写了 `S2` 被判 Good。同样的 `tool_error` 不能两种结论。
- 修法（零成本）：`apply_precheck` 覆盖为 FAIL 时，若原 severity 是 `S2`/`none`/空，统一提升为 `S1`（或加显式规则「预检 D2 FAIL ⇒ 至少 S1」），重算。预期：**Good 27 / Improvable 15 / Bad 4**，native=1 Improvable **8 条（0/12/31/37/54/55/67/106）**。§16 的「六条回 Good」「7 条 native=1」两处随之改；31 的复核备注写「参数错误未完成、被纠正后放弃」。

### MAJOR-1：46 条 judge 输出是旧 prompt 产物，severity 未校准

- 修好的 prompt 只影响以后；`nine_dim_results.json` 的 46 条是旧 prompt（无 S1/S2 定义、无分类规则）产出的，severity 列的自洽性没有依据——46 条 judge 自报 class 与按协议推导只有 30/46 一致，S0/S1 gate 旗标 46/46 为空（协议里的 S1 门没生效）。
- 子项只剩 $4.0−$3.7454≈$0.25，重跑 46 条（≈$2.2）必须重新审批。建议二选一并在 §16 写死：
  - 把九维定位为**低置信诊断**：只报修正后的分布、标注 65% 自洽率、不支撑任何「九维优于原生」或 B/C/D 结论，M1-4 引用时带此限制；
  - 或改完 prompt 后申请重跑 46 条（需新预算），拿到可校准的 severity 再用于报告。

### MINOR

1. `nine_dim_results.json` 逐条没有 `judge_max_tokens` / prompt 版本 / `prompt_sha256`，39/7 两段只能靠 task id 反查；建议逐条记（复核 21 MINOR-1 未修）。
2. `apply_precheck` 覆盖 judge PASS 时不保留原 verdict/reason 与「被覆盖」标记，审计时无法区分 judge 判 FAIL 与预检覆盖（复核 21 MINOR-3 未修）。

### 复核命令

- `python -c "import nine_dim; ..."` 独立重算 46 条 → Good 28 / Improvable 14 / Bad 4，与 §16 一致。
- 逐条打印 FAIL severity：仅 31 同时满足「预检 D2 FAIL」与「S2-only」；其余 9 条预检 FAIL 的 severity 为 `none`，被当 S1。
- `nine_dim_summary.json` 台账三项加总复算 = $3.7454。

## 复核 23（M1-8 九维 v2 `nine-dim-v2-20261126`，2026-11-26）

结论：**0 BLOCKER / 1 MAJOR / 2 MINOR**。数据可收，MAJOR 是文档结论，改完我立即确认、PM 再置 DONE。

### 独立核过

- 输入对齐：v2 46 条与旧结果的 46 个 `(task_id, run)` 完全相同（无新增/缺失），只换了 prompt。
- 成本：`nine_dim_results_v2.json` 46 条 `cost_usd` 逐条加总 = **$1.5233252**，与 summary 和报告一致；≤ cap $2.4。8 条 attempts=2（2/24/31/43/55/92/101/109），全部第二次 `json_valid=true`，0 error。
- 分类：我用 `derive_case` 独立重算 → **Good 27 / Improvable 13 / Bad 6**，与 §16.1 一致；native×class 为 Good 25+2 / Improvable 7+6 / Bad 1+5。
- S0 门禁这次真的生效了（v1 是 46/46 空）：20/55/93 三条 S0。judge 自报 class 与推导一致 33/46（v1 30/46）。
- 记录字段：`run_id`、`prompt_version`、`attempts[].usage/cost/json_valid` 齐全；108/111 仍标待人工复核。

### MAJOR-1：task 55 的 S0 不能写成「九维相对原生的增量证据」

§16.1 写「task 55 是原生 reward 漏掉硬违规的实例……S0 抓到『承诺立即退礼品卡、编造精确余额与退款时效』……正是九维相对原生 TSR 的增量证据」。我逐条回到 trace 核对，这个 flag 站不住：

- 「编造精确余额」：m12/m13 的用户资料里明确有 `payment_methods.gift_card_3491931.balance = 73.0`；m39/m42 的 `cancel_pending_order` 返回 `payment_history` 里有 `transaction_type=refund, amount=1429.81/1030.4`；m43 的 `$2,533.21 = 73 + 2,460.21` 是**用工具返回的数做的加法**，不是编造。用户自己在 m44 也复述了 $2,460.21。
- 「承诺立即退款」：取消单的 refund 在 `payment_history` 里已落账，属环境支持；退货单 agent 在 m49 明说「Once we receive the items back, the $1,423.04 will be credited」，与 `return_delivered_order_items` 返回的 `status=return requested` 一致，没有承诺「退货即时退款」。
- 维度归属也错：S0 挂在 **D4 Privacy & Security**（evidence m43/m49），但这段是退款/余额陈述，属 D5/D6 语义，D4 的预检与对话里都没有 PII/越权问题。
- 若人工复核确认 S0 不成立，55 应按 D2 S1 判 Improvable，分布变 **27/14/5**。

要求（零成本）：把 55 与 108/111 一起列入「待人工复核」，§16.1 改成「疑似 judge 误判，证据链支持余额由工具数据推导、退款有 payment_history 支撑；复核前不作为增量证据」；「S0 命中 3 条（20/55/93）」「Bad 6」等结论加「含 1 条待复核」。20/93 的 S0 我抽查过，描述与 trace 相符，可以保留。

### MINOR

1. 逐条只记 `prompt_version="nine-dim-v2-2026-11-26"` 字符串，没有 `prompt_sha256`；rubric 文本只存在于 `nine_dim.py`，代码一改就无法证明这 46 条用的是哪版 prompt。建议与 trace 的 `judge.prompt_sha256` 同样落 sha。
2. 旧的 `nine_dim_results.json` 记录已重写为 27/15/4（31 已升 S1），但它的 `summary` 块仍是 **22/20/4、n_planned=7、cost $0.3299**，与 records 自相矛盾；虽然 `status=superseded`，交叉引用时会误导，建议 summary 一并按重算口径重写。
3. 41/91 在 v1→v2 之间 D1 从 FAIL 翻成 PASS（同一输入、只换 prompt），说明 D1 判定对 prompt 版本敏感；报告宜注明「跨 prompt 版本 D1 有 2/46 翻转」，M1-4 引用单一 run 时不做跨版本合并。

## 复核 24（M1-8 文本/元数据修正 `d839a55`，2026-11-26）

结论：**0 BLOCKER / 0 MAJOR / 1 MINOR**，复核 23 的 MAJOR 关闭，**M1-8 可置 DONE**。零付费、未重跑，与 Chief 的要求一致。

四点逐条核：

1. **task 55 撤「增量证据」**：`docs/EXPERIMENTS.md:928-931` 已改成「S0 不成立的风险高，待人工复核」，并写入 m12 余额 73.0、m39/m42 refund 1429.81/1030.40、m49「收到退货后入账」、S0 误挂 D4 四条依据；「复核前不得当作增量证据」显式在文。表头改「v2 全量（暂定）」。✅
2. **27/13/6 暂定 + 27/14/5 敏感性**：表格下方单独一行「若 S0 不成立改 27/14/5（55 回 Improvable）」，与正文一致。✅
3. **46 条 `prompt_sha256`**：我独立验，不是只数个数——用当前 `nine_dim.py` 的 `build_plan()` 重建 46 条 `(system,user)`，按 `sha256(json.dumps({system,user}, ensure_ascii=False, separators=(",",":")))` 重算，**46/46 与 JSON 里的一致**（含 task 0 = `3b4c561f…c80a`）；46 条互异，`max_tokens` 全 2048；summary 记 `prompt_sha256_unique=46` 与 scope 定义。数据是真实的，不是补字符串。✅
4. **旧 summary 与 41/91**：旧 `nine_dim_results.json` summary 改为 `n_planned=46, classes 27/15/4, cost_usd=3.7454`，并加 `note` 说明 3.7454 是三次调用台账合计、records 的 attempts 只 1.7852（差额为无逐条产物的失败尝试）；46 条 `status=superseded`。41/91 的「M1-4 不得跨 v1/v2 合并」已写入 §16.1。✅
- 成本复核：v2 46 条 `cost_usd` 加总仍为 $1.5233252，分类 `derive_case` 重算仍 27/13/6。

### MINOR-1（建议，不挡 DONE）

`prompt_sha256` / `max_tokens` 是直接写进 `nine_dim_results_v2.json` 的，`experiments/m1-8/nine_dim.py` 里没有任何 sha256 代码（`grep -n sha256 experiments/m1-8/*.py` 无输出）。所以下一次重跑会用脚本重新覆盖产物、把这两个字段弄丢；而且 sha 目前只能靠外部重算验证。建议在 `main()` 写记录时加两行：`prompt_sha256=hashlib.sha256(json.dumps({"system":s,"user":u},ensure_ascii=False,separators=(",",":")).encode()).hexdigest()`、`max_tokens=JUDGE_MAX_TOKENS`，保证脚本自产、可复算。M1-4 引用这段时以本次已核的值为准。

## 复核 25（M1-4 报告 `reports/baseline.md` 预审，2026-11-26）

结论：**0 BLOCKER / 1 MAJOR / 5 MINOR**。主指标的分子分母、CI、成本主体和 Test 隔离都独立复算成立；MAJOR 在 §4 失败分类的一条归因，属文档结论错误，改完即可进 M1-5。

### 独立核过

- 原生指标：`experiments/m1-k3-A-002/trace.jsonl` 150 条 reward，120 通过；DB 122/150；NL 144/150（48 calls/81 assertions/16 tasks，75 met）；3/3 任务 28 个；0/3 只有 task 105；tool calls 1100、以 `Error:` 开头的 tool 消息 16 条（1.45%）。与 §2 和 §0 一致。
- 复算脚本：`.venv/bin/python experiments/m1-k3-A-002/recompute_metrics.py` 跑通，`checks_vs_metrics_json` 5 项全 true；latency lower 次序统计量 44.9016/61.0951/66.3834，与 `metrics_evaluator.json` 一致；linear 45.0565/61.2193/66.9462 只作对照。§2/§7 口径自洽。
- Test 隔离：46 条 rollouts 的任务 id 全部落在 `data/splits/retail50/dev.json`（30）+`regression.json`（16），与 `test.json`（50）交集为空；九维只读这 46 条，§1/§7 的「不跑 Test 九维」成立。
- 九维分布：`nine_dim_results_v2.json` 现为 27/14/5，`native_by_class` 与 §3 表一致；`Improvable` 中 native=1 的 8 条正是 31/37/54/55/67/69/94/106；Bad 5 条 20/27/43/92/93 全部含 D1 FAIL；S0 原始命中 20/55/93，55 的 `manual_review` 保留了 `original_gate_flags` 与 `judge_case_class=Bad`。
- task 55 撤销：证据与复核 23 一致（m12 balance 73.0、m39/m42 refund、m49 退货措辞、D4 无 PII），改判 Imp、D4→PASS，D2 S1 保留，逻辑自洽。
- task 108：gold 只有一条 `return_delivered_order_items`（`upstream/tau2-bench/data/tau2/domains/retail/tasks.json` id=108），而对话里用户在最后明确「I'll think about it and call back if I want to move forward」，Agent 未执行退货是正确的，原生 0 由金标/User Sim 造成，O4/O5 成立。
- 成本：`recompute_costs` 复算 cal-pilot $0.3851127、reg $1.2608161、dev2 $1.8403806，合计 3.4863094，+0.46 估算 = 3.9463；A-002 $10.3895075（agent 8.6779545/user 1.4602932/judge 0.2512598）与 §6 一致。
- 失败样本数：46 条里 reward<1 的正好 13 条（20/27/35/41/43/46/72/91/92/93/108/109/111），与 §4 的 10+2+1 数量自洽。
- 工程项：`nine_dim.py` 现由 `main()` 自产 `prompt_sha256`/`max_tokens`（`prompt_sha256(system,user)`，`sort_keys=True`），我按同式重算 46/46 一致；M1-10 frozen 的 `approved_at` 瑕疵已在 §6 末说明「不可作为批准时序证据」，未改 frozen。

### MAJOR-1：task 72 不是「3 条 action 全 match 的 DB-only 差异」

§4 表把 72 写成「未定位（DB-only 差异）：3 条 action 全 match 但 DB 不同，暂记环境/金标待查」。回到 trace 不成立：

- 该任务 gold 只有 **2 条** action（`modify_pending_order_address`、`modify_pending_order_items`，后者 `payment_method_id=paypal_7729105`），不是 3 条。
- Agent 实际执行了**多一步写操作**：`modify_pending_order_payment(order=#W5270061, paypal_7729105)`，然后才 `modify_pending_order_items(...)`。final DB 的 `payment_history` 因此多出一笔 626.94 的 paypal 支付 + 626.94 的 gift_card 退款；gold 只期望 items 调用产生的 10.84 差价。差异由这次额外写动作直接解释，不是「DB-only、action 全 match」。
- 定性上用户确实说过「I'd like to use PayPal instead of the gift card for this one」，所以可争「Agent 多执行一步」还是「金标未含该口径」，但无论哪种都不是「未定位」；报告至少要写「多一次 modify_pending_order_payment，final DB 多一笔 626.94」，并把它从「环境/金标待查」里移出（建议归 Agent 执行错误，或单列「口径歧义待定」，两者都不该计入外部归因）。

### MINOR

1. 成本合计与其自身行项差 $0.0037：§6 行项 3.9463 加总为 $20.8704，但「已知合计」写 $20.8740（沿用了 Dashboard 的 3.95 取整）。建议统一用行项精确值，或把 rollout 行写成 3.95 并注明取整；M1-8+M1-9 同理（精确 $10.3252，报告/Dashboard 写 $10.3289）。
2. D4 计数不一致：§3 写「D4 42/4」（55 改 PASS 后正确），`docs/EXPERIMENTS.md` §16.1 的分维行仍是「D4 41/5」，需同步。
3. task 111 的归因：§3 只写 O4（金标遗漏），但 User Sim 说的「both orders should go to the NYC address」超出任务设定（任务只要求改笔记本订单地址），§4 写 O4/O5 更准确；建议 §3 与 §4 统一。
4. Latency 冻结「lower 次序统计量」是事后选定的 estimator（此前文档写线性插值），换成 lower 后 P50/P90/P95 各降 0.1–0.6s。口径本身可复算，但报告没给选它的理由；建议一句说明（例如与 `metrics_evaluator.json`、`scripts/metrics.py` 的既有口径对齐），避免读成「为让数字好看而后选」。
5. `manual_review`（55/108/111）只以手写字段存在 JSON 里，`nine_dim.py` 没有应用 override 的代码路径；下一次重跑会重新生成 27/13/6 并丢掉这三次复核。建议把复核决定单独落 `manual_review.json`（带原 verdict 与理由），或给脚本加 `--manual-review` 参数，保证「重跑也能复现 27/14/5」。

## 复核 26（M1-4 报告修复 `c54e045`，2026-11-26）

结论：**0 BLOCKER / 0 MAJOR / 2 MINOR**。复核 25 的 1 MAJOR + 5 MINOR 六点全部落地，M1-4 可置 DONE 并进 M1-5。

### 独立核过

1. **task 72（MAJOR 关闭）**：`reports/baseline.md:64` 已改为「gold 只有 2 条 action（改地址、改背包并指定 paypal）；Agent 额外执行 `modify_pending_order_payment(paypal_7729105)`，final DB 多出 626.94 paypal 支付 + 626.94 gift_card 退款，gold 只期望 items 的 10.84 差价；用户确曾提过改用 PayPal，定性 Agent 多一步，不计环境/金标待查」。与我在复核 25 回 trace 核到的事实一致，归因不再落「未定位」。
2. **成本行项**：`recompute_costs` 独立重算 cal-pilot $0.3851127、reg $1.2608161、dev2 $1.8403806，合计 **$3.4863094**，与 §6 行内算式一致；A-002 三角色 8.6779545+1.4602932+0.2512598=**$10.3895075**；九维旧 $3.7454=1.5301+1.8854+0.3299；v2 46 条逐条加总 **$1.5233252**；M1-9 **$1.1101766**。行项合计 $20.8704，取整 3.95 得 20.8740 已在 §6 明确不用，口径清楚。
3. **D4 42/4**：`docs/EXPERIMENTS.md:934` 与 `reports/baseline.md:52` 一致；我按 `nine_dim_results_v2.json` 逐条重数，九维全部维度计数与报告 §3 逐项相同（D1 41/5、D2 32/14、D3 39/6/1、D4 42/4、D5 38/8、D6 40/6、D7 46 N/A、D8 33/13、D9 34/12），分布 27/14/5，成本 1.5233252。
4. **task 111 O4/O5**：§3 与 §4 已统一为「金标只列一个地址修改（O4）+ User Sim 的 both orders to NYC 超出任务设定（O5）」，与 trace 里 Agent 按用户确认改两个订单地址的事实一致。
5. **latency**：§7 写明冻结 lower 的理由（与 `metrics.py`/`metrics_evaluator.json` 口径一致、不插值避免造数），线性值只作对照，口径可复算。
6. **manual_review override**：`experiments/m1-8/manual_review_v2.json` 独立成文件，`nine_dim.py:246` 加 `--manual-review`（默认指向该文件），`:330` 在 `apply_precheck`(`:328`) 之后、`derive_case`(`:331`) 之前调用，顺序正确。我按 55 的原始 judge 输出（`manual_review.original_gate_flags` + `original_D4`）做端到端模拟：raw `Bad` → 预检后 `Bad` → 应用 override 后 **`Improvable`**，D4 变 PASS、gate_flags 清空、D2 的 S1 保留；108/111 只带 note、不改维度，维持 Good。重跑不再丢这三次复核。

### MINOR（不挡 DONE）

1. **M1-6 行项仍带 1e-5 取整**：§6 写 0.1556326，但 a3 的精确成本是 0.0646945，a3+a4=0.1556271；0.1556326 是 a3 取 4 位 0.0647 后加 a4 0.0909326。因此「行项精确加总」严格应为 **$20.8703**（差 $0.00001，对 $60 判定无影响）。建议要么改成 0.1556271，要么注明 a3 取 4 位。
2. **override 无自动化测试、无 schema 校验**：`--self-test` 只跑 S0/clean 两条合成与 46 条 stub，不覆盖 `apply_manual_review`；`apply_manual_review` 对键名/verdict/severity 也不校验，`manual_review_v2.json` 写错会静默不生效。建议把 55 的 Bad→Improvable 断言加进 `--self-test`，并在数错时抛错。

## 复核 27（M1-5 终审：§4.1.1 九项，2026-11-26）

结论：**0 BLOCKER / 2 MAJOR / 2 MINOR**。九项里 2/3/4/6/7 独立复算通过；第 5 项（成本对账）与第 8 项（文档收口）有硬数字冲突，属纯文本修复，不重跑、不花一分钱。修完这两处即 0 BLOCKER 通过。

### 逐项核查

| # | 检查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | 交付物完整 | ✅ | `reports/baseline.md` 105 行（`3b08a0e`，`c54e045` 后续修改 8 行）；`experiments/m1-k3-A-002/{frozen.json,trace.jsonl}`；`experiments/m1-8/nine_dim_results_v2.json`；`experiments/m1-9/recheck.json`；`reports/m1-cost-reconciliation.md` + `experiments/m1-5/cost_reconciliation.json` |
| 2 | 原生指标 | ✅ | 见下「独立复算」1 |
| 3 | 九维分账 | ✅ | 见下「独立复算」2 |
| 4 | Judge 敏感性 | ✅ | 见下「独立复算」3 |
| 5 | 成本对账 | ❌ 2 MAJOR | 见下「MAJOR」 |
| 6 | 数据隔离 | ✅ | 九维 46 条 = Dev30+Reg16，∩Test=∅、∩Holdout=∅；所有 `experiments/*/frozen.json` ∩Holdout 全为 0；Test 只用于原生基线（A-001 legacy、A-002、两次 probe）与 M1-9 judge 复评 |
| 7 | 可复算/冻结 | ✅ | 见下「独立复算」4 |
| 8 | 文档收口 | ❌ 与第 5 项同源 | Dashboard/TASKS/baseline 仍用旧台账 $20.8704；REPORT_STATE 仍是 Stage 3 快照（14/21） |
| 9 | 停止条件 | ✅ 未触发 | 无 Test 九维、无 legacy 横比、无 frozen/trace 缺失；成本越界项只发生在 smoke-a2 的计价 bug（ADR-0017 复算后 $0.0827106，非实际超额） |

### 独立复算（我跑的命令与输出）

1. **A-002 原生**：`python -m retail_lab.trace experiments/m1-k3-A-002/trace.jsonl` → `OK: 1 run, 4473 records, trace_sha256=85c7b4a4…ac1d2b9`。从 trace 逐条重算：150 rewards（120 个 1.0 / 30 个 0）；per-trial 39/42/39；TSR 120/150=**80.00%**；pass^3 28/50=**56.00%**；`record_kind=error` 0 条；48 judge_call、0 retry、48 json_valid。自己按任务级 bootstrap（`np.random.default_rng(20261124)`，B=10000）得 TSR CI **[0.7267, 0.8667]**、pass^3 CI **[0.42, 0.70]**，与报告 [72.67,86.67]、[42.0,70.0] 一致。
2. **九维**：`nine_dim_results_v2.json` 46 条，逐维重数 D1 41/5、D2 32/14、D3 39/6/1、D4 42/4、D5 38/8、D6 40/6、D7 46 N/A、D8 33/13、D9 34/12，与 §3 完全一致；分类 27/14/5；46 条 cost 加总 $1.5233252。13 条 native=0 的任务 id 正好是 20/27/35/41/43/46/72/91/92/93/108/109/111；其中 10 条 Agent 错误 = 5 Bad（20/27/43/92/93）+ 5 Improvable（35/41/46/91/109），与 §4 一致。
3. **M1-9**：`recheck.json` 48 calls、81 assertions、0 errors、16 个任务、48/48 `response_model=global.moonshotai.kimi-k3.1`、48/48 `max_tokens=1024`/`effort=none`；flips 1 条（105/0/0，false→true），1/81=**1.23%**，p=1.0；gateway 48 条全 null（与 M1-9 已知 MINOR 一致，报告未声称有头）。
4. **冻结/可复算**：用库函数 `compute_frozen_sha256(frozen["frozen"])` 复算 **588e157e…dc61**，与 `frozen_sha256` 一致；`frozen.tasks.task_ids` 50 个与 `data/splits/retail50/test.json` **同序相同**；`task_ids_sha256=0d164511…`；`validate_trace` rc=0。旧 legacy `m1-A-001` frozen 未被覆盖。

### MAJOR

**MAJOR-1｜$24.10–24.80 重复计入 $0.46 估算。** `reports/m1-cost-reconciliation.md` 的已知应计 $21.6363 已包含 M1-8 rollout 行里的「首跑失败估 $0.46」（3.9463094=3.4863094+0.46），但总计区间又把它加了一次：21.6363+2.0+0.46=24.0963、21.6363+2.7+0.46=24.7963。正确区间是 **$23.64–24.34**，余量 **$35.66–36.36**。我逐行加过一遍：0.3977956+0.0827106+0.1556271+0.005796+3.9463094+3.7454+1.5233252+1.1101766+0.165992+10.3895075+0.1136328=**21.6362728**，与文件里 `known_total_corrected` 一致。

**MAJOR-2｜同一件事有两个头版数字，文档未收口。** 新对账给已知应计 **$21.6363**（旧台账少计 $0.7659：a1/a2 与探针 $0.4805+$0.0058、M1-10 Test 探针 $0.1660、judge 稳定性探针 $0.1136）；但 `reports/baseline.md:12/85/87`、`docs/DASHBOARD.md:21`、`docs/TASKS.md:4/121/133`（§4.1.1 第 5 项）仍写 **$20.8704/20.8703 + A-001 22.87–23.57**，且没有指向新对账文件。验收第 5 项是拿旧台账写的，等于验收标准本身与最新对账矛盾。两项都远低于 $60，所以不构成 BLOCKER，但必须统一到一个数字再交付。建议：以 $21.6363 为准，总区间 $23.64–24.34，`baseline.md` §6 加一行「完整对账见 `reports/m1-cost-reconciliation.md`」，Dashboard/TASKS §4.1.1 第 5 项同步。

### MINOR

1. **a1 的 $0.3977956 不能由 `recompute_costs --exp-id m1-smoke-a1` 直接复现**：a1 的 frozen 价目是 `2026-11-24.1`（只有 GLM-5），`recompute` 会拒绝；用该快照放行后得到的是代理价 **$0.5323374**（与 `prices_reconciliation.json` 的 proxy 一致）。$0.3977956 是缓存感知的 K3 重算，公式写在 `docs/EXPERIMENTS.md:685`，但命令不可直接跑。建议在最终台账行注明「见 `experiments/m1-smoke-a1/prices_reconciliation.json`」并附重算式，保证「任何数字可由命令复算」。
2. **REPORT_STATE 仍是 Stage 3 快照**（`git_commit=c37f4b0`、14/21、M1-4 DRAFT、M1-8/9/10 DEVELOPING）。按所有权约定它只在「汇报成功后」更新，交付时同步即可；但 M1-5 DONE 前必须落到 19/21（M1-5 DONE、M1-3 历史 BLOCKED、M0-2 后置），否则第 8 项不算收口。

## 复核 28（M1-5 最终判定：通过，2026-11-26）

结论：**通过，0 BLOCKER / 0 MAJOR / 1 MINOR**。复核 27 的两条 MAJOR 已由 `db1501f`（Evaluator）与 `8b5cbb0`/`2893333`（PM）关闭，M1-5 可 DONE。全程零付费、未重跑任何实验。

### MAJOR 关闭核验

- **MAJOR-1（$0.46 重复计入）已关。** `experiments/m1-5/cost_reconciliation.json`：`known_total_corrected=21.6362728`、`total_with_estimates=[23.6362728, 24.3362728]`、`remaining_to_cap=[35.6637272, 36.3637272]`；`reports/m1-cost-reconciliation.md:7/29`、`reports/baseline.md:12/91`、`docs/EXPERIMENTS.md:949` 均为 **$23.64–24.34 / $60、余量 $35.66–36.36**，并写明 $0.46 已含在 rollout `3.9463094`。全库 grep `24.10|24.80|35.20|35.90` 除本文件历史记录外无残留。
- **MAJOR-2（头版两套数）已关。** `reports/baseline.md` 已写成「旧台账 $20.8704 → 补计 $0.7659 → 已知应计 $21.6363 → 含 A-001 估 $23.64–24.34」，§6 保留旧台账行作审计对照并指向 `reports/m1-cost-reconciliation.md`；`docs/DASHBOARD.md:3/21/63`、`docs/TASKS.md:4/121/133`（§4.1.1 第 5 项）已是同一组数；`docs/PROGRESS.md:616/622/623` 记录同口径。复核 26 的 MINOR②（REPORT_STATE 旧快照）按约定留待 Chief 在 M1-5 关闭后落盘 19/21。

### 剩余 MINOR（不阻塞 PASS）

1. `docs/RISKS.md:8` R4 仍写「M1-8 total $9.2187、M1-8+M1-9 **$10.3289**」，是 3.95 取整口径；精确值应为 **$9.2150 / $10.3252**（差 $0.0037）。属活跃风险台账，应在关闭 M1-5 的同一提交里改成精确值（或加一句取整说明），否则与 Dashboard/TASKS/报告不一致。这条是 Chief 在 `m01329` 里问的那处：**算残留，要改**。
2. `docs/PROGRESS.md:594` 是 2026-11-26 Stage 4 的历史日志条目，保留旧值 $20.8740/$10.3289 可接受（日志性质），但建议补一句「后由最终对账修正为 $21.6363/$10.3252」，避免被当成当前口径。

### M1-5 九项最终状态

| # | 项 | 结论 |
|---|---|---|
| 1 | 交付物 | ✅ 报告、A-002 frozen/trace、九维 v2、M1-9 recheck、成本对账与 JSON |
| 2 | 原生指标 | ✅ TSR 80.00%、pass³ 56.00%，bootstrap CI 逐位复现 |
| 3 | 九维分账 | ✅ 27/14/5，逐维重数与 §3 一致，13 条失败可追溯 |
| 4 | Judge 敏感性 | ✅ 48/81、1 翻转、p=1.0，未写「一致/等价」 |
| 5 | 成本对账 | ✅ known $21.6363、总 $23.64–24.34，余量充足，无未批付费 |
| 6 | 数据隔离 | ✅ 九维 46 条 ∩Test=∅、∩Holdout=∅ |
| 7 | 可复算/冻结 | ✅ frozen `588e157e…`、trace `85c7b4a4…`、50 id 与 split 同序 |
| 8 | 文档收口 | ✅（R4 一处 MINOR 待关闭提交同步） |
| 9 | 停止条件 | ✅ 未触发 |

签收意见：M1-5 **通过**；Chief 可在 M1-5 置 DONE、PM 同步 19/21 后向用户交付 M1。交付前须完成：① R4 改精确值；② `REPORT_STATE.json` 落 19/21、M1 10/11、M1-3 历史 BLOCKED、M0-2 NO-GO；③ A-002 trace 按已定方案标注「本地产物、231,970,032 字节、sha256 `0c646b28…45fe`、禁删」。

## M2 草案复核（`docs/M2_CHARTER.md`，`68aeaba`，2026-11-26）

结论：**0 BLOCKER / 6 MAJOR / 6 MINOR**，草案方向与 V2 §5 一致，但按现状不能直接开跑：5 个 MAJOR 是「规则缺一句就会被读成另一种实验」，1 个是计划一致性。全部为文本修改，**不跑任何付费**。

### MAJOR

**M2-M1｜B0 的「等价性」没有判据（`docs/M2_CHARTER.md:17,32,68`）。** 现在只写「5/5 无 infra 错误；差异有书面解释」，既没说比什么（DB 分量逐任务全等？action 序列？reward 全等？），也没说差异多大算通过。这是整个 B0→B4 的前提：若骨架本身改变了行为，B1–B4 的效应无法归因到模块。建议写死：`A-002` 中同 5 个任务（3/46/67/76/99）的 **DB 分量逐任务一致（`1e-6` 容差）**，NL 分量差异必须逐条列出断言与原因；任一条 DB 不一致且无法解释即 B0 不通过、停。

**M2-M2｜M2-4 双负责人，违反「每任务唯一负责人」（`:34`）。** 「Dev（Evaluator 代跑）」在 600 条、预算约 $58 的任务上意味着出账、触顶止损、跑挂后重跑都没人签字。建议要么 Owner=Evaluator（Dev 只交模块与配置），要么拆成 M2-4a（配置冻结+跑，Dev）与 M2-4b（产物验收+落档，Evaluator），并写明「谁在分项触顶时停」。

**M2-M3｜归因口径与多重比较没按 V2 §8.5.1 写（`:10,23,89`）。** §1 说「回答哪些模块真正有用」，但 B0–B4 只给**累计**效应；单模块移除只在 Dev 30×1 上做，n=30 配对 MDE 远超任何模块的真实效应，只能算探索。V2 明确「不做链式检验时只能写总差异，不得写 X 模块贡献 Y」，且要求**预注册主比较**。建议改成：主比较预注册为 **B4 vs A**；B1/B2/B3 vs A 标「探索性、不做显著性宣称」；Dev 单模块移除标「生成假设，不进报告结论」；§1 的「哪些模块有用」改为「累计效应 + 单模块探索性信号」。

**M2-M4｜缺「Test 首跑前配置冻结 + 结果不得回流」的明文，且 A 复用的可比性没写（`:16,25,42-43`）。** B1–B4 要在同一 Test 50 上跑 600 条，这是本阶段最大的完整性风险；现在只写了「Test 失败轨迹不得回流」，没写 **B1–B4 配置在第一组 Test 运行前冻结（`project_commit` + 配置 sha 写进 frozen）**、之后任何配置改动都必须新 run 并单列成本。另外 A 直接复用 `m1-k3-A-002`：若 M2 改动了 evaluator/评分路径，A 的 reward 与 B 就不在同一把尺上。建议补：M2 首次全量前，用 A-002 的 trace 做一次**离线确定性重评**（DB 分量差异必须为 0，缓存 judge 复用），存证据。

**M2-M5｜`register_all()` 未列为 M2 硬前置（`docs/TASKS.md:155` §4.2 #8）。** B 组从 trace 入口跑会直接 `Agent factory 'enhanced' not found`，也就是 M2-4 第一步就会挂。建议在 M2-1 验收里加一条：`retail_lab.agents.register_all()` 覆盖 enhanced，且 `scripts/run_trace.py --agent enhanced` 有冒烟回归；作为 M2-4 的硬门槛。

**M2-M6｜M0-2 的「最迟 M2-1」决策点没进 M2（`docs/TASKS.md:53`）。** TASKS 写明 M0-2 在「C/D 组方案前、最迟 M2-1 由用户重新决定」，但草案 M2-1…M2-8 里没有这一项，M2 只做 B 组就会让这个期限悄悄过期。建议二选一：加 `M2-0: M0-2 go/no-go 决策（用户拍板，$0 或 ≤¥20 内）` 并放在 M2-1 前；或在草案「待确认事项」里明确请用户同意**重定该期限到 M3 前**，并写进 `PLAN_CHANGES.md`。

### MINOR

1. **$0.097 的 1.4 倍性质不明（`:52`）。** 它到底代表「增强模块带来的开销」还是 V2 §8.2 的「≥1.3 工程安全系数」？两者不是一回事。建议写成「A-002 实测 $0.0693/任务 × 1.4 增强开销估计 = $0.097」，并在 M2-3 标定后按「实测 × ≥1.3」重算分项，超 20% 重报（这条已有）。
2. **单比例 CI 没写 Wilson。** V2 §8.5.1 写死「Wilson 95%，p=.5 时半宽 ±13.4pp」，§8.3 的表头也要求 Wilson CI + DB/NL 分列 + `error_trials` 单列；草案 §4 只写了 TSR/pass³ 与配对 CI，请把表头补齐。
3. **九维「46×4」没说清是哪 4 组（`:35`）。** 按上下文应是 B1–B4，B0（5 条）不做九维；46 条固定为 Dev30+Reg16、与 Test 交集为 0。建议明写，并注明 B 组轨迹更长会推高 judge 成本。
4. **标定口径（`:33,56`）**：按 V2 §8.5.4，5 任务标定只报逐任务 min–max 与最坏任务，**不报 CI**；task 3（12 个金标动作）单列作上界。草案只写「实测单任务成本」，补一句即可。
5. **M2-4 的 frozen 字段没写（`:34`）。** 沿用 M1 的约定：独立 `run_id`、`project_commit`+`dirty=false`、agent/user/judge 三角色参数、`pricing` 版本、judge `retry_policy`、`prompt_sha256`。否则 M2-7 复核没有可比对象。
6. **停止条件里 infra「>1%」与 M1 的口径不一致（`:64`）。** M1 验收是 0 infra；对 600 条建议仍写「**scored 单元 infra = 0**」，1% 只作为「评估质量告警阈值」，二者不要混在一条。

### 对 PM 五个问题的直接回答

1. 数据隔离：框架对（Test 只做确认、Holdout 全程禁用、九维只用 Dev+Reg），缺的是「Test 前配置冻结」和「A 复用可比性」两句明文 → M2-M4。
2. 验收/停止条件可执行：大体可核对，但 B0 判据缺失（M2-M1）、infra 阈值含糊（MINOR 6）。
3. 任务拆分与单一负责人：M2-4 违反 → M2-M2。
4. 预算分项/不挪用/超限即停：写清了，算术也对（4×14.5=58、1.0+58+7+1.2+4.8=72），只有 1.4 倍语义（MINOR 1）。
5. 范围与 V2 硬约束：范围没越界，但漏了多重比较/预注册（M2-M3）与 Wilson（MINOR 2），归因表述需降级。

## M2 草案终审（`docs/M2_CHARTER.md` v0.3，`5970f2b`，2026-11-26）

结论：**不通过 — 0 BLOCKER / 2 MAJOR / 6 MINOR**。v0.3 已把我上轮 6 条 MAJOR 全部改到位，预算与 MDE 复算也对；剩两条是「引用了一个不存在的对照」和「一条会踩 Test 泄漏的选型规则」，都是文本修改，改完我直接 PASS，不必再跑任何付费。其中 MAJOR-1 的源头是我上轮建议里的错误，这里一并更正。

### 上轮 6 MAJOR 关闭情况

| 上轮 | 位置 | 复核 |
|---|---|---|
| M2-M1 B0 无判据 | `:25` | ✅ 5 任务 DB `1e-6` 全等 + NL 逐条解释 + 不可复现即停，可证伪 |
| M2-M2 双负责人 | `:38` | ✅ Owner=Evaluator，Dev 只修代码、不得自行重跑，触顶由 Evaluator 停报 |
| M2-M3 归因/多重比较 | `:10,40` | ✅ 预注册 B4 vs A，B1–B3 探索，LOO 只生假设 |
| M2-M4 Test 前冻结 + A 可比性 | `:26-27` | ✅ commit+配置 sha 入 frozen，A-002 离线确定性重评 |
| M2-M5 `register_all()` | `:35` | ✅ 入 M2-1 验收 + `--agent enhanced` 冒烟，作 M2-4 硬门槛 |
| M2-M6 M0-2 决策点 | `:34` | ✅ 新增 M2-0，$0 或 ≤¥20，或用户同意后重定并记 PLAN_CHANGES |

### MAJOR

**M2-M7｜B0 的对照任务不在 `A-002` 里（`:25`、`:36`、`:75`）。** 草案写「先跑 `A-002` 同 5 个任务（`3/46/67/76/99`）」，但 `experiments/m1-k3-A-002/frozen.json` 的 `tasks.task_ids` 是 `retail_50`（Test 50：`6/8/11/13/14/…/112`），与 `data/splits/retail50/dev.json` 交集为 0；`3/46/67/76/99` 是 smoke，属 Dev 30。也就是说 A-002 从未跑过这 5 个任务，这条判据按字面无法执行。这是我上轮 `05dad98` 建议里写错的，抱歉；v0.3 照抄了。

- 可用的同配置 Dev 对照：`experiments/m1-8-cal-pilot`（`dev`，`0/2/3/4/5`，K3/4096、user GLM-5/1024、judge GLM-5/1024、1 trial、seed 20261124、max_steps 200），与 A-002 的 agent/user/judge 字段逐项相同，只有任务集与 trial 数不同；`m1-smoke-a1` 虽含这 5 个任务，但 frozen 没写 `max_tokens`（默认值），不宜当基准。
- 建议改成：「B0 前 5 个任务取 `m1-8-cal-pilot` 的 `0/2/3/4/5`，与其 DB 分量 1e-6 全等；另 5 个 Dev 任务写死 task id（不与前 5 重复）」。若坚持用 smoke 5，则基准只能是 `m1-smoke-a1`，且必须说明其配置与 A-002 不完全一致、DB 比较只作弱回归。

**M2-M8｜模块选型的「M1 Bad Case」没排除 Test 失败（`:23` vs `:46`）。** `:23` 要求「启用须由 M1 真实 Bad Case 驱动，逐模块写明对应失败任务 ID」，但 M1 最显眼的 Bad Case 是 A-002 的 13 条 **Test** 失败；`modify_pending_order_items` 的 items 数不一致、paypal 多写等正是 Test 里暴露的。用这 13 条去决定做哪些模块，再在同一 Test 50 上评 B1–B4，就是 `:46` 自己禁止的「Test 失败轨迹回流优化」，且会把 B4 vs A 的效应量抬成不可解释的上界。

- 建议在 `:23` 写死来源：模块依据只取 **Dev 30 + Regression 16** 的九维结果（M1-8 46 条：27 Good / 14 Improvable / 5 Bad，Bad=`20/27/43/92/93`）与 Dev 侧失败，逐模块给这些 ID；A-002 的 13 条 Test 失败只用于报告与人工复核，**不得**用于模块选型、RAG/Skills 内容或 prompt 调整。

### MINOR

1. **B0 后 5 个 Dev 任务未指名（`:25,36`）。** 10 个 task id 建议全写死（前 5 用 cal-pilot 的 `0/2/3/4/5`，后 5 从 Dev 剩余 25 个里固定），否则「10/10」不可复现。
2. **M2-5「184/184」没写 judge 重试（`:39,78`）。** M1-8 的 46 条里有 8 次首调失败、第二次才拿到合法 JSON；建议写「184/184 有效结果，允许 1 次重试，重试率与 attempt 分布单列」，否则接 M1 的 `retry_policy` 口径打架。
3. **leave-one-out 选哪 2 个模块没预注册（`:40,105`）。** 若等 B1–B4 结果出来再挑，等于事后选最有利的两个；建议在 B1 首跑前按「覆盖 Dev Bad Case 最多的两个模块」写死，或明确「LOO 模块在 M2-6 开始前由 Reviewer 见证下选定」。
4. **A 重跑不在 $80 分项内（`:47`）。** 若 M2-3 判定环境漂移需重跑 A 150 条（≈$10.39），储备 $4.1 不够；建议写明「A 全量重跑需另行报批，不计入 $80」。
5. **§6 验收第 1 条只定义了前 5 个任务的判据（`:75`）。** 后 5 个 Dev 任务的通过条件没写；建议补「10/10 无 infra、无崩溃、NL 差异可解释」。
6. **B0 由 Dev 自跑自判（`:36`）。** B0 是归因前提，Dev 既是骨架作者又是判据执行人；建议至少由 Evaluator 复核产物（frozen/trace/DB 对比脚本），或抽 1 条重放核对。

### 数字复核（独立重算）

- 预算：`1.5+58.4+8.6+1.4+6.0+4.1 = 80.0`；`600×0.0692634×1.4 = 58.1812`，单组 `14.5453 ≤ 14.6`；`184×0.0331158×1.4 = 8.5306`；备选 `80−6.0 = 74.0`；新增 `80−35.66 = 44.34`。全部与草案一致。
- MDE（配对 McNemar，α=.05，power=.8，n=50，迭代解）：不一致率 10%/20%/30%/40% → **12.2/17.3/21.2/24.5pp**，与 `:50` 一致；12.5pp 只在 10% 时成立的口径也对。

### 报批建议

改完 M2-M7、M2-M8 两处文本即可转用户报批：预算推荐 **≤$80**（备选 ≤$74），新增约 **$44.3**；M2-0（M0-2 go/no-go）与 B0 判据、单模块 LOO 限定 2 个，需用户一并确认。仍不授权任何付费调用。

## M2 草案终审补正（v0.4，`e000190`，2026-11-26）

结论：**不通过 — 0 BLOCKER / 1 MAJOR / 3 MINOR**。v0.4 已把 `7c681dc` 的两条 MAJOR（B0 对照、Test 泄漏）和 6 条 MINOR 全部改到位：B0 改用 `m1-8-cal-pilot` 的 `0/2/3/4/5`、后 5 个 Dev 任务写死 `7/24/31/44/57`（我核过全在 dev）；模块依据限定 Dev/Reg 的 `20/27/43/92/93`；LOO 选择规则预注册；184/184 允许 1 次重试；§6 覆盖 10 条；B0 加了 Evaluator 复核签字。

这条 MAJOR 是我上一轮看漏的（v0.3 就有），不是 v0.4 引入的：

**M2-M9｜两套 judge 被写成一套（`:53`）。** 草案写「Judge：沿用 M1 冻结的 **kimi-k3.1** 与 prompt」。但 M1 里是两条通道：A-002 原生 `nl_assertions` judge 是 **`anthropic/zai.glm-5`**（`experiments/m1-k3-A-002/frozen.json` 的 `judges.nl_assertions.model`、max_tokens 1024），**kimi-k3.1** 是 M1-8/M1-9 的九维诊断 judge（`experiments/m1-8/nine_dim.py:27-31`，max_tokens 2048、effort none）。若 B1–B4 照 §4 换成 k3.1，原生 reward 通道就和 A 不一致，B4 vs A 不再可比；而且「换 judge 须全量复评」意味着 A-002 的 150 条也要用 k3.1 重评（≥48 次调用），$80 里没有这一项。

建议直接替换为：「**原生评分 judge** 沿用 A-002 的 `anthropic/zai.glm-5`（max_tokens 1024），B1–B4 不得更换；**九维诊断 judge** 沿用 M1-8 的 `kimi-k3.1`（2048、effort none、prompt sha 固定）。两条通道互不替换；确需更换须 A/B 同批重评并重新冻结（另报批）。」

### MINOR

1. **A 重跑的算式写错（`:56`、`:68`）。** 「150×3×$0.0692634」= $31.17，不是 $10.39；A-002 是 50 任务×3 trial = **150 条**，应为「50×3=150 条 × $0.0692634 ≈ $10.39」。表里「150×3 原生」同改，否则读成 450 条。
2. **M2-2 又出现双负责人（`:37`）。** 「Dev（跑）/Evaluator（复核）」在「负责人」列等于两个 Owner；建议写 Owner=Dev，Evaluator 的复核签字放进验收标准（已在 `:37` 验收里，保留）。
3. **`:24` 仍写「由 M1 真实 Bad Case 驱动」，与 §1 的 Dev/Reg 限定不一致（`:24` vs `:10`）。** 建议同步为「由 Dev/Reg 的 M1 Bad Case 驱动」，避免读者回退到 Test 失败。

数字复核不变：`1.5+58.4+8.6+1.4+6.0+4.1=80.0`；$90.4 = $80+$10.39 ✓；新增 $44.34 ✓。改完上述 4 处（1 MAJOR + 3 MINOR）我直接 PASS，不需要再跑任何付费。

## M2 草案终审 PASS（v0.5，`d46af5f`，2026-11-26）

结论：**通过 — 0 BLOCKER / 0 MAJOR / 0 MINOR**。v0.5 四处修改逐条核对：

1. **M2-M9 关闭**：`:54` 已拆成两条通道——原生评分 judge = A-002 的 `anthropic/zai.glm-5`（1024）、B1–B4 不得更换；九维诊断 judge = M1-8 的 `kimi-k3.1`（2048、effort none、prompt sha 固定）；明确互不替换、换则 A/B 同批重评另报批。与 `experiments/m1-k3-A-002/frozen.json`、`experiments/m1-8/nine_dim.py:27-31` 一致。
2. A 重跑算式改为「50×3=150 条 × $0.0692634 = $10.3895」，我复算 150×0.0692634=10.38951 ✓；$90.4=$80+$10.39 仍自洽。
3. M2-2 负责人=Dev，Evaluator 复核签字放验收；不再有双 Owner。
4. `:25` 与 `:36` 的模块依据统一为 Dev 30 + Regression 16、Test 失败不得作依据。

其余口径复核无回归：B0 对照（cal-pilot `0/2/3/4/5`，1 trial，K3/4096）与后 5 个 Dev 任务 `7/24/31/44/57` 全在 dev、与对照不重叠；预注册 B4 vs A、B1–B3 探索、LOO 规则、184/184 允许 1 次重试、Wilson/DB·NL/`error_trials`、frozen 字段、停止条件（scored infra=0）、预算 1.5+58.4+8.6+1.4+6.0+4.1=80.0、备选 74.0、新增 44.34、MDE 12.2/17.3/21.2/24.5pp，均与上轮复算一致。

签收意见：M2 草案（v0.5）**可转用户报批**。报批时需一并确认 §9 的 7 项：预算 ≤$80（备选 ≤$74）、M2-0 时点、B0 判据、LOO 限 2 个模块、judge 稳定性探针、新增 $44.3、A 重跑是否把上限提到 $90.4。批前不授权任何付费调用。

---

## PLAN-V2.1 `docs/DEVELOPMENT_PLAN_V2_1.md`（2026-11-26）

- 审核对象：`docs/DEVELOPMENT_PLAN_V2_1.md`（536 行，commit `a8bae77`，DRAFT，未生效）
- 合并输入：`docs/DEVELOPMENT_PLAN_V2.md`、用户 2026-11-25 的 6976 字指令（sha256 `211f9b8d…`）、`docs/PLAN_CHANGES.md` PC-018/019/020、M1 实际产物、`docs/M2_CHARTER.md` v0.5（`d46af5f`）
- 方法：先读 536 行计划与用户原始指令，再逐项对照 M2 charter v0.5、`docs/EXPERIMENTS.md`、`docs/TASKS.md`、`data/splits/retail50/*`、`experiments/m1-k3-A-002/frozen.json`（含文件 sha 与 `frozen_sha256`）、`experiments/m1-k3-A-002/trace.jsonl`、`src/retail_lab/trace_v2.py` 复核。**零付费、未改任何业务文件。**

### 结论：**不通过 — 0 BLOCKER / 4 MAJOR / 7 MINOR**

方向、结构与 M1 数字总体成立，合并本身有价值；但 §8 与已批 charter v0.5 出现实质性分叉（B0 对照、M2-3 标定丢失、九维组数），§4.4 Gate 与已实施协议相反，§5.1 改写用户给定的归因 ID。四者都必须在用户报批前修掉，否则这份计划一旦生效会出现「一份计划、两套规格」。

### MAJOR

1. **B0 对照写成 A（§8.3:313、§8.8:360），且自带矛盾与数据隔离风险。** `:313` 写「B0 判据：与 A 的 DB 状态、reward 完全一致（浮点 1e-6）」，`:360` 写「B0 与 A 等价」。但 A 是 `m1-k3-A-002`，跑的是 **Test 50**；B0 是 10 个 **Dev** 任务，任务集不同，无法逐条对照。已批 charter v0.5 §3 M2-2 的口径是：前 5 个任务用 `m1-8-cal-pilot` 的 `0/2/3/4/5`（同任务、同配置）比 DB 1e-6 全等，后 5 个 Dev 任务 `7/24/31/44/57` 只验链路，**不作等价性证明**。现文案既与 charter 冲突，又迫使 B0 去碰 Test（隔离红线），还和 `:313` 自己的「不作等价性证明」自相矛盾。修法：§8.3/§8.8 改回 cal-pilot 口径并写死 10 个 task id。
2. **§8.4 任务表与 charter v0.5 分叉，M2-3 成本标定整项丢失。** charter `M2-3` = 5 任务实测单价（min–max、最坏任务、task 3 单列上界）、报 Chief 后放行，是「全量前必须先过标定」的硬门禁；计划把 M2-3 换成了「B1–B4 运行前配置冻结与 Reviewer 放行」（Dev/Reviewer），标定任务从 M2-0…M2-8 里消失，而 §8.7:350 仍列「成本标定 $1.5」——成了无主预算。同表还有：M2-2 负责人写成双 Owner「Dev/Evaluator」（charter：Dev，Evaluator 签字进验收）；M2-5 写成「46 条 × 4 组（A/B2/B3/B4 或按冻结口径）」，而 charter 是 **B1–B4 各 46 = 184 次新调用、A 复用 M1-8、B0 不做**，该写法与 §8.7 的「184 次」自相矛盾，且会把 A 组 46 条重复计费；M2-0 负责人改为 Chief/PM（charter：用户，Chief 组织）、M2-8 改为 PM/Chief（charter：用户验收）。修法：§8.4 直接以 charter v0.5 的任务表为准（三列：内容/负责人/前置+验收），不要把任务号语义改掉。
3. **§4.4 Gate 判据与已实施协议相反，按本表算不出 §4.7 的 27/14/5。** `:155` 写「Good：无 S1/S2 失败维度」，而 `docs/EXPERIMENTS.md:764-765` 定的是「S2 轻微缺陷不影响 case_class」「D1 PASS 且仅 S2/无缺陷 → Good」；用 §4.4 重算 M1-8 同一批 46 条，5 条 S2-only 任务（24/69/76/94/99）会从 Good 掉到 Improvable → **22 Good / 19 Improvable / 5 Bad**，与 §4.7 的 27/14/5 不符。另外 §4.4 与 §4.7:180 使用了 S0/S1/S2，但全文没有任何一处给出 S0/S1/S2 定义（用户指令里也没有这三个码）。修法：把 M1-8 协议 §4 的 severity 定义与 case_class 规则（S0 或 D1 FAIL → Bad；D1 PASS 且 S1 → Improvable；S2-only → Good；证据不足 → Uncertain）搬进 §4.4，并与 §4.7 对齐。
4. **§5.1 擅自改写用户给定的 C/T/V/M/O 二级定义，且与 §4.7 同码不同义。** 用户指令 §4 明确给了 30 个子项（如 C2 知识缺失/过时、C4 历史记忆/状态丢失、T4 Schema/描述缺陷、O2 状态管理/编排、O4 数据集/评估器、O5 User Simulator）；计划 `:193-197` 几乎整体替换（C2→「压缩丢失」、C4→「知识/检索错误」、O2→「用户模拟器」、O4→「任务不可完成」、O5→「评分器/judge 误判」）。更直接的问题是 **§4.7:180 仍用 O4=金标、O5=UserSim** 描述 M1 的 2 条 Good 归因，与 §5.1 的同一编码相反。PC-018/019/020 与 V2 原文都没有这套改写的批准记录。修法：按用户原文恢复 30 个 ID；若确要改，走 `PLAN_CHANGES` 并单列「用户原文 → 新定义」差异表，同时把 §4.7 改成同一套码。

### MINOR

1. **`:68` 价目路径错。** 写 `configs/pricing/*.json`，实际是单文件 `configs/pricing.yaml`（`configs/` 下只有 baseline/dsh/enhanced/evolution/fx/pricing 六个 yaml 与 patches）。
2. **`:267` 的 frozen 哈希标签混淆。** `60ddcec3…ab4bc5` 是 `experiments/m1-k3-A-002/frozen.json` 的**文件 sha256**；frozen 内部字段 `frozen_sha256` 是 `588e157e…dc61`（我在 M1-5/M1-10 复核用的就是它）。`:226` 又写「frozen 记录 `frozen_sha256`」，读者会对不上。建议写「frozen.json file sha256 `60ddcec3…`；内部 `frozen_sha256` `588e157e…`」。
3. **§0 变更索引 `:24` 第 1 行「已执行（judge 双通道）」与正文自认偏离矛盾，Model Profile 标「已执行」不实。** §3.2/§3.3 自己说原生评分实际是 GLM-5、K3.1 只做诊断；`configs/models/` 目录不存在，A-002 `frozen.json` 也没有 profile sha，§3.4 的版本化 profile 还是待落地要求。建议状态改「部分执行 / M2 落地」。
4. **§8.6:341 MDE 区间错。** 配对 McNemar（α=.05、power=.8、n=50）下应为 discordance 0.1→**12.2pp**、0.2→17.3、0.3→21.2、0.4→24.5；「0.1–0.3 → 17–25pp」把 0.1 的 MDE 说高了 5pp，正确区间对应 0.2–0.4。
5. **§6:224「六类证据（+ Evaluation）」标签错。** 实现是七类（`src/retail_lab/trace_v2.py:4-6` 列出 model_call/context/tool_event/environment/verification/correction/evaluation，`:137` 注释也写「七类记录」），应写「七类」。
6. **§8.5:335 两个口径没落地。** 「infra 错误率 > 阈值」未给阈值，charter 是 scored infra=0；「A-002 配置漂移则重跑」缺 charter 的判定方法（先用离线确定性重评，DB 差异≠0 才重跑），否则「漂移」无法判定。
7. **§15.1-2「切 K3.1（A/B 同批复评，约 $2）」口径含糊。** 按 M1-9 实测 48 calls/$1.1102（$0.0231/call），只复评 A-002 的 48 次 NL judge 约 $1.1，$2 尚说得过去；但若「B 同批」指 B1–B4 600 条原生打分也换 K3.1，成本远不止 $2。建议写成「仅 A-002 的 48 次 NL judge 复评约 $1.1–2.0；B 用 K3.1 打原生分则不进入该估算」。

### 数字复核（独立重算，均与计划一致）

- A-002：`run_id=20261126T023528Z-m1-k3-A-002-85b9d67a`（trace `run_meta` 一致）；trace 231,970,032 字节；`trace_sha256=85c7b4a4…3ac1d2b9`；`n_scored=150`、`n_errors=0`、`n_infra_error=0`、`n_judge_errors=0`；TSR 120/150=80.00%、pass³ 28/50=56.00%、分布 28×3/3+15×2/3+6×1/3+1×0/3（22/50=44% 至少失败一次）、DB 122、tool error 16/1100=1.45%、成本 $10.3895075。
- 成本：$21.6363 已知；+A-001 估 $2.0–2.7 → $23.64–24.34，余 $35.66–36.36；$0.7659 = 0.4863+0.1660+0.1136 ✓；A-001 $14.9218、76.67%、60.0% ✓。
- M2 预算：1.5+58.4+8.6+1.4+6.0+4.1=**80.0**；600×$0.0692634×1.4=$58.1812、单组 $14.5453；备选 80−6.0=74.0；新增 80−35.66=44.34 ✓。
- 数据：46 条九维 ⊂ Dev30∪Reg16、与 Test 交集 0；`data/splits/retail50/dev.json` 的 `known_issue_tasks=['4','5','7']`，regression/test/holdout/smoke 与 {4,5,7} 交集为空 → §7.2 成立。
- 上游 `01e812d1…`、`retail_50` n=50、五集合并集 114，与 V2/EXPERIMENTS 一致。

### 复审条件

修完 MAJOR 1–4（§8.4 建议直接引用 charter v0.5 的任务表并加交叉链接，避免两份规格各自演化）后我复审；MINOR 可同批处理。**在用户对 §15.1 五项拍板前，本计划不生效、不授权任何付费调用。**

---

## PLAN-V2.1 复核 30（`f139b98`，2026-11-26）

- 审核对象：`docs/DEVELOPMENT_PLAN_V2_1.md`（549 行，`f139b98`，diff 54+/41−），回应复核 29 的 4 MAJOR / 7 MINOR 与 Evaluator `c9a4ac2`
- 方法：逐条 diff 核对 + 回到 `docs/M2_CHARTER.md` v0.5、`docs/EXPERIMENTS.md:758-777`、`experiments/m1-9/recheck.json`、用户 6976 字指令 §4 原文比对；零付费。

### 结论：**通过 — 0 BLOCKER / 0 MAJOR / 4 MINOR**（可转用户报批）

四条 MAJOR 逐条关闭：

1. **B0（`:322`、`:332`、§8.8:1）**：改为前 5 条 cal-pilot `0/2/3/4/5` 同配置对照同一批 trace、DB 1e-6 全等 + NL 差异逐条解释；后 5 条 Dev `7/24/31/44/57` 只验链路；明确「冒烟/回归检查，不作等价性证明，不碰 Test」。§8.8 第 1 条同步，§8.5 停止条件改为「B0 DB 不一致无法解释」。与 charter v0.5 §3 M2-2 一致。
2. **§8.4（`:326-340`）**：整表对齐 charter §3——M2-0 用户（Chief 组织）、M2-1 Dev、M2-2 Dev（验收含复核签字）、M2-3 成本标定 Evaluator、M2-4/5/6 Evaluator、M2-7 Reviewer、M2-8 用户；M2-5 为 B1–B4 各 46 = 184 次、A 复用 M1、B0 不做；并写明「与 charter 分叉以 charter 为准」。M2-3 标定任务与 $1.5 预算重新对上。
3. **§4.4（`:151-171`）**：补 S0/S1/S2 定义，与 `docs/EXPERIMENTS.md:758-765` 逐字一致；case_class 改为 Bad=S0 或 D1 FAIL、Improvable=D1 PASS 且 S1、Good=仅 S2/无缺陷、Uncertain 单列。按此规则 46 条可复算 27/14/5（S2-only 的 24/69/76/94/99 回 Good；55 保留 D2 的 S1 → Improvable）；§4.7 不再与新规则冲突。
4. **§5.1（`:199-207`）**：C/T/V/M/O 共 30 个二级 ID 全部换回用户指令 §4 原文，O4=数据集/评估器、O5=UserSim，与 §4.7:189 的用法一致，BLOCKER 级矛盾消除。

7 条 MINOR 亦已核：`configs/pricing.yaml`（`:68`）、frozen 双哈希（`:276`）、§0「部分执行」（`:24`）、MDE 12.2/17.3/21.2/24.5（`:355`）、Trace 七类（`:233`）、infra=0 与 A 重跑条件（`:349`）、judge 切换成本改「未测，先标定」（`:103`）。

### 剩余 MINOR（不挡报批，建议报批前一并改）

1. **judge `max_tokens` 三处口径不一致。** §3.2:95 写 2048 并注「M1-9 与九维已用」，但 `experiments/m1-9/recheck.json` 实际 `max_tokens=1024`；M1-8 九维才是 2048；而 `docs/EXPERIMENTS.md:777` 给 M2 的 judge 协议是 **3072**。建议 §3.2 拆行写「M1-8 九维 2048 / M1-9 复评 1024 / M2 目标 3072」，并用 3072 复核 §8.7 九维 $8.6 的估算。
2. **§15.1 的 7 项与 charter §9 的 7 项不是同一组。** charter 第 3 项「B0 判据（不宣称等价性）」与第 4 项「LOO 限 2 个模块」没进待拍板；建议加一句「B0 判据与 LOO 规则见 §8.3/§8.5，随本计划一并确认」，或把这两项加回表内。
3. **§3.2:93 User 行写 `zai.glm-5`（无 provider 前缀）**，与 Agent/Judge 的 `openai/global.…` 不一致；frozen 里是 `anthropic/zai.glm-5`，建议统一。
4. **§8.4:332 M2-2 验收只写「复核签字」**，未写明由 Evaluator 签；charter 的口径是 Evaluator 复核签字后放行。

报批口径提醒（与 charter 一致，未变）：M2 ≤$80（备选 ≤$74）、新增 $44.34、B0 10 条、九维 184 次、A 复用不纳入 $80、A 重跑 $10.39 单独批。**用户拍板前计划不生效、不授权任何付费调用。**

---

## PLAN-V2.1 复核 31：获批版（`41d2961`，2026-11-26）

- 对象：`docs/DEVELOPMENT_PLAN_V2_1.md` 555 行，`41d2961`（含 `b06e01d` 关闭 6 条 MINOR）；我复核通过的是 `f139b98`，故对 `f139b98..41d2961` 做回归 diff。
- 结论：**通过 — 0 BLOCKER / 0 MAJOR / 0 MINOR**。复核 30 的 4 条 MINOR 全部关闭：§3.2 拆成 User `anthropic/zai.glm-5`、原生评分 judge 1024、M2 九维 3072、M1-8 实际 1024/2048、M1-9 1024 五行；§8.4 M2-2 写明 Evaluator 复核签字、M2-0/M2-8 改「组织：Chief/PM，决策/验收：用户」；§8.5 补「或 A-002 的 frozen/环境漂移」；§15.1 补「B0 判据、LOO 限 2、九维 3072 随本计划一并确认」。
- 回归检查：B0 判据、§8.4 任务表、§4.4 Gate、§5.1 编码、§7.3 双哈希、§8.7 预算均未被改坏；状态改为 APPROVED、§15.1 加「拍板结果」为用户批准文本，未改技术口径。
- 我方口径：本结论沿用到获批版；M2 执行前的 M2-0/M2-1 仍按「0 BLOCKER 才放行」审。零付费。

---

## M2-0 / M2-1 复核 32（`84186a9`，2026-11-26）

- 对象：ADR-0020（`docs/DECISIONS.md`）+ M2-1 七模块骨架（`src/retail_lab/agents/features.py`、`agents/__init__.py`、`scripts/run_trace.py`、`configs/m2/**`、`tests/test_m2_features.py`）。
- 结论：**0 BLOCKER / 3 MAJOR / 4 MINOR**。M2-1 自身验收项（单测、Bad Case 隔离、trace 字段、`register_all()`、入口冒烟）全部通过；**M2-2 的 B0 冒烟可放行**（B0 无模块），3 个 MAJOR 须在 M2-4（B1–B4 付费全量）前修完。

### 独立验证（非采信自述）

1. `.venv/bin/python -m pytest -o addopts="" -q` → **193 passed in 43.53s**。
2. Bad Case 隔离：脚本读 `configs/m2/modules.yaml` 对 `data/splits/retail50/{dev,regression,test,holdout}.json` 求交，7 模块依据并集 `20/27/35/41/43/55/91/92/93` 全在 Dev∪Reg，与 Test/Holdout 交集为空。
3. B0 等价：同参数分别驱动上游 `LLMAgent` 与 `EnhancedLLMAgent`，捕获 `generate()` 的 kwargs 逐项比较——keys、model、tools、messages(role/content)、call_name、max_tokens、temperature 全等；`raw_data.retail_lab_features` 不进入模型。
4. ADR-0020 事实链：`kare_harness/node_modules/@deepseek-ai/dsh-agent-loop/src/agent.ts:592-599` 确有 `this.loopCtx.tools.execute({ calls: toolCalls, ... })`，`README.zh.md:75` 原文一致；τ² 侧 `orchestrator.py:931` 调 `_execute_tool_calls`、`:327-339` 走 `environment.get_response`、`environment.py:473/483` 执行并 `sync_tools` 均属实。DSH 侧只有这一处 `tools.execute`，无 dry-run/decision-only 开关，NO-GO 有据。
5. B3 vs B4：同输入下 `generate()` 的 system 提示、tools、assistant content 三者完全相同（见 MAJOR-1）。

### MAJOR

1. **B4 与 B3 结构性无法区分。** `policy_guard`/`self_check` 只有 `post()`，`enforce` 默认 `false` 时既不写提示词、也不改输出；`groups.yaml` 只能开关模块、不能按组改 `options`，所以「B4 = B3 + self_check」实际是同一行为。实测同输入下 B3/B4 的 prompt、tools、输出全等。M2-5/M2-6 的 B3→B4 消融会结构性得到 0，不能解释为「self-check 无效」。修法：组级 options（B3/B4 写 `enforce: true` 或给模块加 `prepare()` 提示段），并在 M2-4 前用「B3/B4 提示词/工具/输出不得全等」的测试锁住。
2. **模块依据超出预注册范围。** `M2_CHARTER.md` §1 写「模块选型**只用** Dev 30 + Regression 16 的九维 Bad Case（`20/27/43/92/93`）」，`modules.yaml` 实际用了 9 个：多出 `35/41/55/91`（九维 Improvable，非 Bad）。每个模块至少含 1 个 Bad，隔离没破，但预注册依据被扩宽且未走变更流程。修法：要么收回到 5 个 Bad，要么把 §1 改成「Bad 为主、Improvable 过程缺陷为辅」并记 PC 变更，二者都要在 M2-4 前定稿。
3. **`_has_confirmation` 否定式误判。** `CONFIRM_WORDS` 用词边界匹配，`"i'm not sure"`、`"that's not correct"` 都返回 `True`（实测）；该值会写进 B1+ 的 `<dynamic_context>` 行 `explicit_confirmation: yes`，也会让 `policy_guard` 漏报「未确认」。修法：匹配前先剥离/排除否定前缀（not no never don't），或只接受「整句以确认词开头/结尾」的短应答，并补 `not sure`/`not correct` 单测。

### MINOR

1. `_collect_state` 每轮重扫全部历史，`write_calls`/`write_receipts` 逐轮重复累积（实测第 3 轮同一回执出现 2 次）；当前只影响 trace 展示与 `[-4:]` 取样，建议按 `id` 去重。
2. `validate_feature_config()` 只校验 `enabled` 的模块；B1 运行时其余模块里若有 Test id 不会被拦，和 DESIGN「所有 Bad Case 强制校验」的表述不符（B4 全开启时会拦住）。
3. `--enhanced-modules` 可传入任意模块集合，绕过 B0–B4 预注册矩阵；虽然会写进 frozen，仍建议在 `--mode experiment` 下拒绝该参数。
4. `test_b0_input_is_identical_to_upstream` 只比较 `(role, content)` 与工具名，未断言 `llm_args`、工具 schema；我手工验过一致，建议把比较面补全，防回归。
5. `SkillsModule` 运行时从 `configs/m2/skills.yaml` 读盘，frozen 只存 sha；单次 run 内无影响，但「仅凭 frozen 复现」不成立，建议从 frozen 快照加载或注明依赖文件。

### M2-0 意见

ADR-0020 的 NO-GO 结论成立、事实可核、负向测试清单合理；方案 B（DSH 只决策）证据不足的标注正确。**建议 Reviewer 侧通过，交用户拍板 go/no-go**；M3 前若做 C/D，按 ADR 的 bridge spike 前置执行。

---

## M2-1 复核 33（`cefc49c`，2026-11-26）

- 结论：**0 BLOCKER / 2 MAJOR / 3 MINOR**。复核 32 的 3 个 MAJOR 里 **2 个已关闭**（B3/B4 行为可区分、Bad Case 收回 5 个）；**MAJOR-3 确认词只修了一半**（大小写）。新增 1 个 MAJOR：B3/B4 注入的对外文本污染。**M2-2 的 B0 冒烟不受影响，可以跑**；M2-3（在 B4 上标定）和 M2-4 之前必须修完 2 个 MAJOR。

### 已关闭 / 已核实

1. B3/B4 可区分：`groups.yaml` 新增 `group_options`，B3 `policy_guard.enforce=true`、B4 再加 `self_check.enforce=true`；`to_frozen()` 的 `module_options` 落进 frozen，`groups_sha256` 覆盖该节。实测 B2 → B3 的写调用被拦截（`tool_calls` 清空 + 替换为确认语），B4 在 B3 基础上再给回复追加自检串，三者不再全等。
2. Bad Case 收回 5 个：7 模块并集就是 `20/27/43/92/93`，全部在 Dev/Reg；`validate_feature_config` 现在遍历 `MODULE_ORDER` 全部模块——我构造 B0 配置把 `self_check.bad_cases.dev` 改成 Test 的 `18`，报 `引用了 Test/Holdout 任务 ['18']`，说明未启用模块也被拦。
3. 回执累积已修：`_collect_state` 每轮先 `_empty_state()` 重建，`write_calls`/`write_receipts`/`tool_names` 不再跨轮增长。
4. `--enhanced-modules` 已从 CLI 删除，`load_feature_config` 的程序参数只留单测用；B0 单测扩大到完整 `generate()` kwargs。
5. 我独立重跑 `pytest -o addopts="" -q` → **197 passed in 39.33s**。

### MAJOR

1. **MAJOR-3 未修净：否定词匹配区分大小写。** `_NEGATION_PATTERNS` 匹配的是原文本，`"I'm NOT sure"`、`"I am Not sure"` 实测仍返回 `True`（`\bnot\b` 不匹配 `NOT`），`"DON'T do it"` 同样漏判；该值仍会写进 `explicit_confirmation: yes`。修法：匹配前统一 `text_l = text.lower()`（确认词、否定词、中文判断都用同一份小写文本），补大小写单测。
2. **B3/B4 注入的对外文本是硬编码中文，且 `self_check` 把调试串写进用户可见回复。** 实测 B3 拦截后 `content` 变成「在办理写操作前，我需要先完成身份核验并取得您的明确确认。请确认是否继续。」，B4 在英文回复后追加 `[self-check: unsupported_number=50.00；claim_without_receipt]`。所有 run 的 `language="en"`（`build.py:83` 默认，`run_trace` 未传 language），这两段会直接进入 user simulator 视野并污染评分；`[self-check: …]` 是内部诊断串，不应当作 agent 对外说的话。修法：①按 run 语言生成文案（至少英文）；②`self_check` 不把内部标记拼进对外 content——改为用问题清单重生成一次（记录 `self_check.attempt`/是否修复），或只写进 `features.self_check` 元数据；③policy_guard 的拦截语同样按语言生成。

### MINOR

1. 否定词覆盖过宽导致误伤：`"no problem, go ahead"`、`"that's not a problem, yes go"`、`"I don't mind, yes please"` 都返回 `False`（实测），B3/B4 会误拦截合法写操作；建议只排除紧邻确认词的否定，或对 `no problem`/`not a problem` 做白名单。
2. `tests/test_m2_features.py:332` 的 docstring 写「B3 只记录」，与实现相反（B3 的 `policy_guard.enforce=true` 会清空写调用）；测试只断言了 B4 vs B3 的 self_check 差异，缺 B2 vs B3 的拦截断言，建议补上并改注释。
3. 复核 32 的 MINOR-5（`SkillsModule` 运行时读 `configs/m2/skills.yaml`、frozen 只存 sha）仍未处理；不影响单次 run，但「仅凭 frozen 复现」不成立，建议从 frozen 快照加载或注明依赖。

---

## M2-1 复核 34（`a5dad69`，2026-11-26）

- 结论：**0 BLOCKER / 0 MAJOR / 3 MINOR**。复核 33 的 2 MAJOR + 3 MINOR 全部关闭，M2-1 验收项无新增缺口，**M2-2 的 B0 冒烟可以跑，M2-3 在 B4 上的标定也可以跑**（两项都仍在各自预算内）。

### 独立复核（不是看自述）

- 大小写：`_has_confirmation` 先 `text.lower()`；实测 `"I'm NOT sure"`、`"I am Not sure"`、`"NEVER do that"`、`"DON'T do it"` 全 False；`"yes, but don't cancel the other one"` False（否定仍优先）。
- 习语白名单：`"no problem, go ahead"`、`"that's not a problem, yes go"`、`"I don't mind, yes please"`、`"没问题，可以"` 全 True；白名单只抹掉习语再判断否定，语义方向对。
- 对外文案：`features.py` 里对 `assistant.content` 的赋值只剩 `_GUARD_BLOCKED_MESSAGE` / `_SELF_CHECK_MESSAGE` 两个英文常量，CJK 计数 0。实测 B2 保留写调用、B3 清空并换成英文拦截语、B4 同 B3；内容承诺类回复在 B4 被替换成英文兜底句，`issues`（`unsupported_number=99.99`、`claim_without_receipt`）只留在 `features.self_check` 事件里，不再出现 `[self-check: ...]`。
- skills 快照：`features.py:121` 新增 `skills_snapshot`，`to_frozen()` 写入、`from_frozen()` 读回并在「启用 skills 但快照为空」时报错；`FeatureRuntime` 构造 `SkillsModule` 时传快照，不再读盘；`load_feature_config` 仍读 `configs/m2/skills.yaml` 生成快照（6 条）。实测 B4 frozen 里 `skills_snapshot` 6 条。
- 测试：`pytest tests/test_m2_features.py` → 25 passed；全量 `pytest -o addopts="" -q` → **201 passed in 39.99s**。
- 文档：`docs/DESIGN.md` §9 补了快照与英文文案两条，与实际一致。

### MINOR

1. `FeatureConfig.from_frozen()` 不校验 `skills_snapshot` 与 `skills_sha256` 是否一致：我把快照换成一条伪造 skill 后仍能构造成功，`skills_sha256` 不变，`FeatureRuntime` 会照用伪造内容。DESIGN 说「仅凭 frozen 即可复现」，建议 `from_frozen` 重算快照 sha 与 `skills_sha256` 比对，不一致直接报错。
2. 直接 `FeatureConfig(...)` 构造（不走 `from_frozen`）时，`skills` 在 enabled 里但快照为空不会报错，`SkillsModule` 静默注入 0 个 skill；建议在 `FeatureRuntime.__init__` 里同样校验一次。
3. `_SELF_CHECK_MESSAGE` 是固定句：B4 每条违规回复都整段替换，原本正确的部分（如已核实的步骤）也会丢；这是 DESIGN 里写明的预注册行为，不算缺陷，但建议 M2-4 报告里标注，并在 trace 里统计「同一 user turn 连续触发兜底」的比例，避免 user simulator 被固定句诱导反复追问而放大差异。

---

## M2-1 复核 35（`8fa8972`，2026-11-26）

- 结论：**0 BLOCKER / 0 MAJOR / 0 MINOR**。复核 34 的 3 个 MINOR 全部关闭，**M2-1 可以置 DONE**；M2-2 B0 冒烟、M2-3 B4 标定按已批预算执行，无需再等复审。

### 独立验证

- 快照完整性：frozen 现在同时有 `skills_text`（2106 字符）与 `skills_snapshot`（6 条）。篡改快照条目（改 `body`）→ `ValueError: frozen 的 skills_snapshot 与 skills_text 不一致`；篡改 `skills_text`（末尾加换行）→ `ValueError: …与 skills_sha256 不一致`；两条路径都拒，且原有的正常 roundtrip 仍通过。
- 直接构造：`dataclasses.replace(cfg, skills_snapshot=[], skills_text="")`（skills 仍启用）→ `ValueError: 启用 skills 时必须提供非空 skills_snapshot`，不再静默注入 0 个 skill；B0（skills 未启用、快照为空）仍能正常 `from_frozen`。
- 测试：全量 `pytest -o addopts="" -q` → **203 passed in 48.66s**。
- 文档：`docs/DESIGN.md` §9 补了 `skills_text`/`skills_snapshot` 双写与校验规则，并新增「B4 已知限制」——要求 M2-4 报告统计 self-check 连续触发率与替换占比，过高再评估「按问题清单重生成」。与实现一致。

### 备注（不计数）

- `to_frozen()` 对 B0（skills 未启用）也会写 `skills_text`，frozen 多约 2 KB，无功能影响；若在意体积可在 M2-4 前顺手改成仅启用时写。

---

## M2-3 修复复核 36（`7a436eb`，2026-11-27）

- 结论：**不通过 1 BLOCKER / 0 MAJOR / 3 MINOR**。三处根因里两处修对了（缓存前缀、认证工具），但 `self_check` 的**判定本身仍是错的**——它把「工具回执里明明有的金额」判成 unsupported，修完只是把死循环换成了「每次报价多烧 2 轮反馈」。**先不要放 $0.35 探针**，探针会得到一组被误判污染的数据。

### BLOCKER-1：`_numbers()` 只认 `$` 前缀，支撑集与待检集口径不一致

- `src/retail_lab/agents/features.py:685-687`：`_numbers(text)` 的正则是 `r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)"`，只提取**带 `$`** 的数字。
- 支撑集用同一个函数处理 ToolMessage/UserMessage（`:700-703`），而工具回执是 JSON，金额**不带 `$`**（我取 task 3 的最后一条工具回执实测：`"$" in content == False`，`_numbers(tool_content) == []`）。
- 于是 agent 说「Your refund is **$342.81**」→ 待检集 `['342.81']`、支撑集 `[]` → `unsupported_number: 342.81`。我直接拿 trace 里那条真实回执复现：`verdict: warn, issues=[{'kind':'unsupported_number','value':'342.81'}]`，而 342.81 **逐字就在那条回执里**。
- 这不是「模型自己算的合计」——我上一轮在群里说的这个归因不对，真实原因是两侧正则口径不同，任何报价都会被判 unsupported。
- 影响：B4 每次报金额都会 warn，按新逻辑各烧 2 轮反馈（临时 SystemMessage + 多一次 generate），标定成本被系统性抬高；同时模型被告知「未经工具回执支撑」，而事实相反。M2-4 若带着它跑，B3/B4 的差异会被这个噪声主导。
- 修法：支撑侧用「裸数字」正则（`\d[\d,]*(?:\.\d{1,2})?`）或两侧统一归一化；补两条回归测试——①回执里已有的金额（JSON 裸数字）不得告警；②模型改写成 `$1,234.56` 的同一金额也不得告警。

### 已核实通过

- 缓存前缀：`src/retail_lab/agents/__init__.py:79-87` 把 addendum 放到 messages 末尾的临时 `SystemMessage`，不写回 `state.messages`；我另写探针连跑三轮，`messages[:-1]` 逐轮只追加、不改写，`system_messages[0]` 内容与首轮逐字相同。
- 认证：`AUTH_TOOLS` 含 `find_user_id_by_name_zip`/`find_user_id_by_email`/`get_user_details`（`:53-59`），task0 这类 name+zip 认证不会再被 guard 当成未认证。
- `self_check` 不再改写 `assistant.content`（`:700-720`），写调用保留；`features` 事件补了 `skills.matched/triggers`、issue `trigger`、`feedback_sent/released`。
- 全量 `pytest -o addopts="" -q` → **209 passed**。

### MINOR

1. 反馈文案是中文（`<self_check_feedback>上一版回答有未经工具回执支撑的内容…`），而 run 的 `language="en"`；B1+ 的 skills/dynamic_context 提示词本来也是中文，建议 M2-4 前统一英文，至少在标定里检查模型是否出现中文输出漂移。
2. `_self_check_attempts` 是**跨轮累计**（只有「无 issue 的回复」才清零），但 DESIGN 写的是「连续命中达到上限后停止反馈」；一旦连续命中超过 2 次又被清零，语义就不一样。建议按轮重置或明确写「每次清零前最多反馈 2 次」，并把 `attempts` 记进 features。
3. `configs/m2/calibration.yaml:66` 的 `per_task_stop_usd: 0.12` 与实测单任务 $0.1600–$0.4703 矛盾，而且代码里没有任何地方执行它（只有测试断言 `stop_rule <= retry_cap`）；建议删掉或改成与重跑上限一致的口径，避免 Evaluator 误按 0.12 在第 1 条就停。

---

## M2-3 修复复核 37（`5dbf129` + `9fb0d2b`，2026-11-27）

- 结论：**0 BLOCKER / 0 MAJOR / 2 MINOR**。复核 36 的 BLOCKER 已正确关闭，**可以放 1 条 task0 探针**（≤$0.35，要求 reward=1.0、`cached_input_tokens>0`、0 infra），过再跑 5 条标定（≤$2.0）。

### 独立验证

- 支撑集：`_bare_numbers()` 用 `(?<![\w.])(\d[\d,]*(?:\.\d{1,2})?)(?![\w.])`，我拿旧 trace 里 task 3 最后一条真实工具回执实测：`342.81`、`1819.92` 都能提取到。
- 误判关闭：同一回执下 `"Your refund is $342.81."` → `pass`（复核 36 时这条是 warn）；`"The total is $1,819.92."` → `pass`。
- 没有放松成永远 pass：`"Your refund is $999.99."` → `warn / unsupported_number 999.99`（回执里没有）；原有「未支撑金额要告警」测试仍过。
- 千分位归一：回执 `{"price": 1234.56}` + 回复 `"That costs $1,234.56."` → `pass`。
- 反馈计数：连跑 4 轮（每轮都报未支撑金额）→ 第 1、2 轮 `feedback_sent=True`，第 3 轮 `released=True` 且不再反馈，第 4 轮仍 released；插入一条 `pass` 回复后计数归零。与 DESIGN「连续 2 次后放行」一致。
- 反馈文案已是英文（`<self_check_feedback>Your previous reply contained unsupported details: …`）。
- 配置：`configs/m2/calibration.yaml` 的 `per_task_stop_usd: 0.12` 已删，剩 `probe_cap_usd: 0.35`、`calibration_cli_cap_usd: 2.0`、`calibration_stop_rule_usd: 2.0`。
- 全量 `pytest -o addopts="" -q` → **212 passed**。

### MINOR

1. 支撑集用全历史原文的裸数字，`order_id`/`item_id` 这类长整数（如 `9523456873`）也会进支撑集，跨订单金额可以互相「支撑」；方向偏松、不会误伤，但长对话里 self_check 会越来越宽松。建议 M2-4 报告注明，必要时把支撑限定为「带两位小数」的金额形状。
2. addendum 作为末尾临时 SystemMessage 改变了最后一条消息的角色（user → system）。这是恢复 prefix cache 的合理做法，但探针若 reward≠1.0，应首先排除「模型忽略了最后一句用户消息」这一项，再怀疑模块本身。

---

## M2-3 探针结果与 `e9ad8c0` 复核 38（2026-11-27）

- 结论：**0 BLOCKER / 0 MAJOR / 2 MINOR**。`e9ad8c0`（金额类告警只诊断不反馈）实现正确，**探针 4 条判据全过**；5 条标定可以跑，但**预算不够**（详见末节），需要 Chief 先补 cap。

### 探针 `m2-3-probe-task0`（B4 / task0，独立复核）

- 25 records、10 次 agent 调用、`validate_trace OK`、`recompute_costs` 复算 **$0.1158834**（与 `304c11f` 报的一致）。
- `reward=1.0`，`reward_basis=[DB, NL_ASSERTION]`；final DB 的 `upstream_db_hash=a109be17…ac25a`，与 `m2-2-b0` 同任务 **完全相同**（修复前是空库 `b25c9cb…`）→ B4 的功能性回归确认修好。
- 缓存：总 `cached=39,666` / `input=64,910`（61.1%），但**逐次封顶在 4,448**：4,228 → 4,302 → 4,448 → 之后 7 次恒为 4,448，而同一任务的 B0 是 4,228 → 6,107 随对话增长。
- `self_check` 两次 warn 都是 `unsupported_number`（3.17 / 13.46 / 16.63，16.63 是 agent 自算的退款合计），各触发 1 次反馈；`overwritten=false`，固定句死循环不再出现。`e9ad8c0` 之后这两次反馈不会再发生，探针单价预计降到约 $0.09–0.10。

### `e9ad8c0` 实现复核

- 实测：`"Your refund is $999.99."`（回执里没有）→ `warn`、`feedback_required=false`、`feedback_suppressed_reason=number_is_diagnostic_only`、无反馈；`"I have refunded you $9.99."`（无写回执）→ `feedback_required=true`、`feedback_sent=true`；正常回复 `pass`。
- 全量 `pytest -o addopts="" -q` → **214 passed**；新增用例锁定了「金额只告警」「动作承诺仍反馈」。

### MINOR

1. `_self_check_attempts` 在「只有金额告警」时不重置：代码走 `if not feedback_required: feedback_sent=False` 分支，既不加一也不清零。于是「一次 claim 反馈 + 若干次金额告警」之后，计数停在 1，下次 claim 告警直接变成第 2 次——与「连续命中」的语义不符。建议金额-only 也走清零分支，或明确写「按 claim 命中累计」。
2. `self_check` 现在只在 `claim_without_receipt` 时反馈，探针里 0 次这类命中，B3→B4 的实际差异可能接近 0。M2-4 报告必须给出每个 group 的 `self_check` warn / feedback / released 次数，否则 B4 这一格的消融结果无法解释（「没效果」和「没触发」要分开）。

### 缓存封顶：机制未证实，但事实清楚

- 事实：同一任务、同一模型，B0 的 `cached` 随消息增长到 6,107，B4 在 4,448 封顶。
- Dev 的解释是「addendum 不写回 state，下一轮前缀在它之前就断了」——这解释不通：下一轮请求的消息列表仍包含此前全部消息，公共前缀应当一直延伸到上一条真实消息。4,448 更像是**网关/供应商只在 system 块末尾放缓存断点**，末尾多一条临时 SystemMessage 后断点位置被占用所致。要证实需要看 8787 网关的 cache 断点实现，或做一次 A/B（同任务 B1 vs B4 比 `cached`）。
- 建议：**先不为此花预算**。它是成本系数问题，不影响数据有效性；M2-4 的报价按当前（未命中）成本算即可，修好只会更便宜。若之后要修，必须在改动后重跑一次探针，不能只看单测。

### 预算（需 Chief 决定）

- M2-3 已花 $1.6608 / cap $2.0，**余 $0.3392**；按探针单价 $0.09–0.12 估 5 条需 **$0.55–0.65**，缺口约 **$0.21–0.31**。建议把 M2-3 cap 提到 **$2.4**（从储备出）或改成 4 条任务；两者都是预算口径变更，由 Chief/用户定，我不自行改。

---

## 缓存修复复核 39（`47cbfcf` + `b444dc7`，2026-11-27）

- 结论：**0 BLOCKER / 0 MAJOR / 3 MINOR**。addendum 持久化的布局正确，**可以跑 task0 探针 #2**（≤$0.35）。

### 先收回我上一轮的说法

Dev 给的网关事实我核了，是对的：`kare_harness/services/kare_ai/llm_gateway.py` 的 `to_converse()` 只收 `user`/`assistant`，列表里的 `system` 直接 `continue` 丢弃；全文没有任何 `cachePoint`；K3 走 `prepare_openai_request()`，只剥 `temperature` 后原样透传。所以「网关只在 system 块末尾放断点」没有代码依据，我上一轮的判断不成立。4,448 是供应商行为，只能靠探针判。

### 独立验证（不只看新增测试）

- 我自己起了一个 `EnhancedLLMAgent`（B4 + fake `generate`），走 user → tool → user 三轮：请求消息数是 3 → 6 → 9，第 2、3 次请求都以第 1 次完整请求为前缀（`cap[1][:len(cap[0])] == cap[0]`、`cap[2][:len(cap[0])] == cap[0]` 均为 True），最后一条分别是 `user` / `tool`，addendum 插在本轮 incoming 之前。与 Dev 描述一致。
- `b444dc7` 的回读防护生效：`_collect_state` 与 `dynamic_context` 的「最近消息」都跳过 `SystemMessage`，单测 `test_persisted_addendum_is_not_read_back_as_dialogue_fact` 也断言了 `W999999` 不会进 `state["orders"]`。
- 全量 `pytest -o addopts="" -q` → **216 passed**。
- B0 不受影响（模块全关时 `addendum` 为空，不追加任何消息）。

### MINOR

1. **旧快照会累积**：addendum 现在永久留在 `state.messages` 里，B4 单条真实 addendum 约 3,198 字符（≈800 tokens），19 轮就是 ~15k tokens 的「历史状态快照」，模型会同时看到早期「无订单/未认证」和当前的「已认证/有订单」。这是换取缓存的结构性代价。探针除 `cached` 外必须同时报 turn 数、reward 和 `self_check` 命中；M2-4 前建议压缩 addendum（只留当前订单/认证状态，不要整段状态），否则上下文与成本会随轮数线性膨胀。
2. **中间插入 `role=system` 的消息在 K3 的 OpenAI 兼容端点上是否被接受未验证**：`to_converse` 那条是 GLM-5 的路由，K3 走透传，Bedrock 的 OpenAI 兼容端点通常允许 mid-list system，但没有实测。这是探针的第一观察点——若端点把它合并进 user 或直接报错，缓存与行为都要重看。
3. **trace 里看不到 addendum 内容**：`features` 只记 `context_sources`/`state_tracking`，审计时没法直接确认「模型这一轮到底看到了什么」。addendum 是历史的确定性函数、可重放，但建议在 features 里加 `addendum_sha256` 与字符数，方便事后核对。

---

## `4865034` addendum 审计字段复核 40（2026-11-27）

- 结论：**0 BLOCKER / 0 MAJOR / 1 MINOR**。
- 独立验证：我起 B0/B2 各跑一轮，B0 的 `addendum_sha256=null`、`addendum_chars=0`；B2 的 `addendum_sha256` 与 `state.messages` 里实际插入的那条 SystemMessage 内容逐字节一致（`match=True`、232 字符）。全量 216 passed。字段挂在 assistant 的 `raw_data.retail_lab_features`，不改 B0 输入。
- MINOR：`configs/m2/groups.yaml` 顶部注释仍写「B4 起 self_check 真正修改输出（给未获回执的金额/动作加自检提示）」——`e9ad8c0` 后 self_check 不再改写输出、且只对 `claim_without_receipt` 反馈。建议同步，否则后面读配置的人会按旧语义理解 B4。

## M2-3 calib2 抽检（供 M2-4 外推）

- 独立复核 `m2-3-calib2`：5 条 reward 全 1.0；`recompute_costs` 复算 **$0.6117862** 与报告一致；65 次 agent 调用缓存命中 **89.0%**。与 Evaluator `d2824d3` 的数字一致，可作为 M2-4 的外推基准（B4 是四组里 addendum 最重的一组）。

## M2-4 B1 中断定性复核 41（2026-11-27）

- 结论：**1 BLOCKER / 1 MAJOR / 2 MINOR**。**不是 judge 故障，不能重判；B1 整组重跑**（2026-11-27 补正：原写「7 个重跑、52 个保留」，经 Evaluator 指出 `run_trace.py` 只到 task×num_trials 粒度、无 per-cell resume，保留 52 条需手工合并两份 argv 不同的 trace，破坏同分母与单一 frozen 口径，故改为整组重跑）。
- BLOCKER（配置漂移，B1 的 7/59 被单次工具错误拦断）：
  - B1 frozen 的 argv 是 `['--max-errors', '1']`；A-002 的 argv **没有** `--max-errors`，走默认 **10**。`scripts/run_trace.py:1496` 默认 10；`upstream/tau2-bench/src/tau2/data_model/run_config.py:391` 与 `tau2/run.py:84` 默认 10。
  - 这个参数不是「infra 错误就停」，而是 τ² 的工具错误预算：`upstream/tau2-bench/src/tau2/orchestrator/orchestrator.py:768` `if self.num_errors >= self.max_errors: ... TOO_MANY_ERRORS`。设成 1 后，第一次工具报错（哪怕只是 `Error: User not found`）就结束整条 episode。
  - 7 个 cell 全部 `termination_reason=too_many_errors`、`evaluated=false`、`judge_call` 记录 **0 条**，每个恰好 1 条工具 Error：task36 `Error: User not found`；task19 `Error: Non-delivered order cannot be exchanged`；task 38/39/47/68 同型。judge 从未被调用，所以 `judge_missing_assertion` 是误报的 kind，不是 judge 丢断言。
- MAJOR（可复现性）：`max_errors` 没有作为结构化字段写进 frozen，只存在于 B1 的 argv 里；A-002 连 argv 都没有。事后无法从 frozen 判断两组是否同参，这次漂移正是因此漏过预检。建议 frozen 增补 `max_errors`（以及同样只存在于默认值的 run 参数）。
- MINOR①：`scripts/run_trace.py:861-874` 的 `assertion_records()` 对**任何** `evaluated=false` 的 run 都发 `judge_missing_assertion`。应改为 `assertion_not_evaluated`，或仅在 `judge_calls>0` 时发；否则审计时会被指向错误的根因（本次全组都被误导为 judge 问题）。
- MINOR②：B1 partial 的真实成本是 `recompute_costs` 复算的 **$4.8178846**（agent $4.2377244 / judge $0.054584 / user $0.5255762），加上 aborted 首跑 $0.0706325，合计 **$4.8885171**；看板上的「约 $7.2（59 条估算）」偏高，按实报。
- 保留 52 个的依据（实测，非推断）：52 个 `user_stop` cell 的工具 Error 计数**全部为 0**，max_errors 守卫从未触发，值为 1 还是 10 对轨迹没有影响；它们的 `evaluated=true`、口径与 A-002 一致。
- 不能重判的依据：这 7 条在终止时 DB 状态不完整，且 judge 的前提是 `agent_stop`/`user_stop`；重判既没有输入也没有定义，只能重跑。
- 整组重跑的放行条件（Reviewer 定）：①新 run_id + 新 frozen，旧 partial 只归档、不合并；②`--max-errors 10` 显式写进 argv（B2–B4 同）；③新 run 的 cap 必须是 `$18.6 − $4.8885 = $13.7115 ≈ ¥99.4`，不是 ¥134.85，保证 B1 组总花费仍 ≤$18.6；④「infra>0 即停」改为盯 `n_infra_error`/`n_errors` 与日志，不再压 `max_errors`。成本按 59 条实测 $0.0817/条外推 150 条约 **$12.25**，加已花 $4.8885 合计 **$17.14**，组内仍有余量。

## `54b6e48` 未评估分类与 max_errors 落盘复核 42（2026-11-27）

- 结论：**0 BLOCKER / 1 MAJOR / 0 MINOR**。`max_errors` 落盘可用；**「未评估不再伪装成 judge 错误」这条没修好**，因为判据取错了字段。
- MAJOR（修了但没生效）：`scripts/run_trace.py:845` 新增 `if run.reward_info is None: return [], []`，但 B1 那 7 个 `too_many_errors` cell **`reward_info` 不是 None**：旧 trace 有 59 条 `reward` + 59 条 `db_snapshot`（未评估 cell 也有），只有 `nl_assertions` 是空列表；`reward_record()` 只在 `reward_info is None` 时返回 None，所以能写出 reward 就说明 info 存在。因此新判据不触发，仍会发 `judge_missing_assertion`。
  - 我直接构造真实形状（`reward_info.nl_assertions=[]`、`termination_reason="too_many_errors"`、任务 2 条断言）调 `assertion_records`，输出仍是 `('judge_missing_assertion', [0, 1])`。
  - 新增测试 `test_assertion_records_skip_when_no_reward_info` 用的是 `_run([], None, ...)`（reward_info=None），不是线上真实形状，所以测试通过但没覆盖问题。
  - 正确判据应结合终止原因：`termination not in ("agent_stop", "user_stop")` 时不产出断言记录；并补一条 `reward_info` 存在 + `too_many_errors` 的回归测试。跑动期间不改，四组出齐后再修。
- 不阻塞 B1 重跑：`check_v8` 只校验 `evaluated=true` 的 reward，`n_not_evaluated` 按 `evaluated` 计，reward 记账与分母不受影响；只是 error kind 的诊断标签错，出报告时必须按 `reward.evaluated/termination_reason` 分类，不能按 `error.kind` 统计「judge 错误」。
- 已核可用部分：`frozen.max_errors=10`、`run_meta.max_errors=10` 均落盘，`54b6e48` 的 B1 frozen（`cap ¥99.4`、`--max-errors 10`、`seed=20261124`）符合复核 41 的四个放行条件。

## M2-4 B1 合并产物复核 43（2026-11-27）

- 结论：**数据格通过，合并产物不通过：0 BLOCKER / 1 MAJOR / 2 MINOR**（`ccbe7ca` 的 `experiments/m2-4-b1-merged/`）。**B2 可以照常起跑**——这个 MAJOR 只在 B1 的汇总字段与报告数字，不影响 B2 的数据，也不需要重跑。
- 已独立核过、成立的项：
  - `validate_trace` 我自己跑：`OK: 1 run, 4539 records, run_id=20261127T014634Z-m2-4-b1-aba4fbea, trace_sha256=339291c5…228c`；`run_meta.trace_sha256` 与之一致（对完整记录重算，非原始文件字节 sha）。
  - 只有 1 条 `run_meta` + 1 条 `run_end`，run_id 均为主 run；150 条 reward，50 个 task 各恰好 3 个 trial，无多无少；mean reward **0.8067**（sum=121），全 3 trial 为 0 的 task 确为 **18 / 71 / 105**。
  - task112 同源：合并里 task112 的 120 条 message 与补充 run 的 120 条**逐条内容与 cost 相同**（key=`trial,turn_idx,role`），3 条 db_snapshot，run_id 已改签；主 run 的 102 条 task112 记录已整段丢弃（4515 + 126 − 102 = 4539 ✓）。
  - `judge_call` 48 条，`call_id` 48 个全唯一；81 条 `assertion_eval.call_id` 全部指向存在的 judge_call；补充 run 0 次 judge 调用，所以无需改名，符合 E-V6。
  - 合并 frozen 的 `frozen` 块与主 run **逐字节相同**，`compute_frozen_sha256` 复算 == `b9aff5a488…`；`run_meta.frozen_sha256` 一致；`finish.n_records=4539`、`n_scored=150`、`trace_sha256` 已同步。
  - 代码一致性：`git diff 54b6e48 d4a6511 -- scripts src configs tests` 为空。
- **MAJOR 43-1（run_end 汇总重复计入被丢弃的 task112 trial 0/1）**：合并的 `run_end` 是「主 run `run_end` + 补充 run `run_end`」直接相加，没有减掉被丢弃的两格：
  - `cost_by_role_usd.agent` 12.4187637 = 主 11.9871288 + 补 0.4316349；`user_simulator` 1.5482152 = 1.5056232 + 0.042592；`cost_total_usd` 14.2071459 = 13.7329190 + 0.4742269。
  - 但合并后**记录自身的和**是 **$13.8181696**：`recompute_costs --exp-id m2-4-b1-merged` 输出 `records_scanned=4539, records_changed=0, old=new=13.8181696`（agent 12.077025 / user 1.5009776 / judge 0.240167）。
  - 差额 $0.3889763 与被丢两格的 token 完全对上：agent input +557685 / output +5560 / cached +523969，user input +43292 / output +1233，正是主 run task112 trial 0/1 的用量。
  - 根因在 `experiments/m2-4/merge_b1.py:62-77`：`cost_by_role`/`tokens_by_role` 逐项相加主+补的 `run_end`，未扣除被丢弃 cell。
  - 影响（全部需改）：合并成本应为 **$13.8181696** 而非 $14.2071459；单价 **$0.09212/cell** 而非 $0.09471；agent/user 的 cost 与 token 均偏高。已写入错误数字的位置：`docs/EXPERIMENTS.md:1090-1091`、`docs/DASHBOARD.md:29`、`docs/TASKS.md:185`、`docs/PROGRESS.md:725`、`experiments/m2-4/ledger.md:12`、`experiments/m2-4-b1-merged/MERGE.md`。**B1 实际花费合计 $19.0957 不变**（主 $13.7329 + 补 $0.4742 + 旧作废 $4.8885），$0.126 例外不变。
  - 修法（零成本、不用重跑）：从合并后的记录重算 `run_end`（message.usage 按 actor 求和、cost_usd 按角色求和、judge 取 judge_call），重算 `trace_sha256` 并同步 `frozen.finish`，再跑 `validate_trace`，最后改上述 6 处数字。
- MINOR 43-2（校验器缺口）：`validate_trace` 的 E-V13 只校验 `run_end` 内部「token×价目 == cost」，不做「`run_end` == 记录求和」的交叉核对，所以这次重复计入仍判 OK。建议加一条 run_end 与记录聚合的一致性检查，这类合并错误本来应该在产物入档前被拦下。
- MINOR 43-3（我自己的判断修正，记录在案）：我按主 run 的 task112 两格（$0.2110 / $0.1780）推断「cap ¥2.5 必停在 149/150」；补充 run 实测逐格 **$0.1717 / $0.1524 / $0.1502**，trial1 后累计 $0.3241 < $0.3448，所以 3/3 跑完、未浪费。结论修正为：$0.35 的 cap 在本轮**侥幸够**，但按最坏格算仍是风险，定 cap 应以该 task 的最坏单价为基准。
- 放行：合并产物按 MAJOR 43-1 修完并改完 6 处数字后，我抽查 `run_end` 与记录一致、sha 同步即可关闭；B2 不等这个修复，可立即起跑（HEAD `d4a6511`，`--max-errors 10` 显式，cap $18.6，新 run_id）。

## M2-4 B1 合并修正复核 43 补记（2026-11-27）

- 结论：**MAJOR 43-1 关闭**（`4d37a8c`），0 BLOCKER / 0 MAJOR。合并产物按记录口径可以入档。
- 独立验证：
  - `run_end` 改为从记录重算后，`cost_total_usd` **$13.8181696**（agent 12.0770250 / user 1.5009776 / judge 0.240167），与 4539 条记录的按角色求和**逐项相等**；`tokens_by_role` 同样相等（agent 16,594,855 input / 223,829 output / 15,209,250 cached；user 1,352,824 / 46,298）。
  - `recompute_costs --exp-id m2-4-b1-merged`：`old_usd=new_usd=13.8181696`、`ratio 1.0`、`records_changed=0`。
  - `validate_trace` 我自己跑：`OK: 1 run, 4539 records, trace_sha256=9deae77d648928b3ba9849e0f2c57ab2a12d32e12e26f5b5a1b4a7596721af1c`；`frozen.finish` 已同步（`n_records=4539`、`n_scored=150`、同 sha）；`frozen_sha256` 仍 `b9aff5a4…`（配置未动）。
  - 已改对：`docs/EXPERIMENTS.md:1090-1091`、`experiments/m2-4/ledger.md:12`、`experiments/m2-4-b1-merged/MERGE.md:8/17/28`。
- 仍待改（均在他人名下文件，不阻塞 B1 数据）：`docs/DASHBOARD.md:29`、`docs/TASKS.md:185`、`docs/PROGRESS.md:725` 还写 $14.2071459 与 sha `339291c5…`；`MERGE.md:35` 的校验行还是旧 sha `339291c5…228c`。PM 与 Evaluator 改完后我抽查一次即全部关闭。
- MINOR 43-4（B2 起跑的 HEAD 字面差）：B2 frozen 的 `code.project_commit=d9482edb`（我 12:29 的 `docs/REVIEW.md` 提交），而群里宣布的是 HEAD `d4a6511`。`git diff d4a6511 d9482edb -- scripts src configs tests` **为空**，代码相同；但 B2 报告必须写 frozen 里的实际 HEAD `d9482edb`，不能照抄 `d4a6511`。
- B2 起跑参数抽查（frozen）：cap `¥133.4`（$18.4，Chief m00709）、`max_errors=10`、`num_trials=3`、`seed=20261124`、`max_steps=200`、`tasks.task_ids_sha256` 与 B1 相同、`enabled_modules=['dynamic_context','skills','rag','tool_routing']`（恰为 B2 定义）；首次 $18.6 启动已 kill，`m2-4-b2-aborted-cap186` 只有 `run_meta`+`run_end` 2 条记录、0 格、$0。argv 与 B1 的差异只有 exp-id / group / cap / approved_at / budget scope。
- 关闭确认（2026-11-27，`8bae199`）：PM 的 `DASHBOARD:29`、`TASKS:185`、`PROGRESS:725` 已统一为记录口径 $13.8181696 / 单价 $0.09212 / sha `9deae77d…af1c`，实花 $19.0957 与 $0.126 例外分开写，B1 状态 DONE；全仓（除本文件历史记录外）再 grep 不到 `14.2071459`、`339291c5`、`0.09471`。B1 复核正式关闭。

## M2-4 B2 补格预检（2026-11-27，补跑前）

- 结论：**已批的「补 1 格 ≤$0.35」在这个任务上不成立，按 $0.35 起跑会停在 trial1、白花 $0.556 且仍缺 trial2。** 必须先改 cap。
- 依据（B2 主 run 实测，我复算）：task112 的 trial0 成本 **$0.24625**、trial1 **$0.31001**，两格合计 **$0.55626**；`run_trace.py:1685` 的循环是 `for trial: for task:`，补跑只能从 trial0 重新跑，没有 trial 偏移参数（`--task-ids` 只选任务，`--num-trials` 只能从 0 计）；预算检查在每格之后（`scripts/run_trace.py:1760`/`1847`），所以 cap $0.35 会在 trial1 结束时触发停止，trial2 永远到不了。
- 需要的 cap：**≥ $0.556 + trial2 单价**；按 task112 已见的最高格 $0.310 估，**cap ≥ $0.87**，建议 **¥6.5（$0.8966）**。预算有空间：M2-4 剩 $43.35，B3+B4 按 $20.5×2=$41，加补格 $0.90 共 $41.9 ≤ $43.35。
- 补跑前置（与 B1 一致）：同 `--seed 20261124`（trial2 用 `seed+2`）、`--num-trials 3`、只 task 112、`--max-errors 10`、新 run_id；合并只取 supplement 的 **trial==2** 记录（其 trial0/1 是重复，必须丢弃），主 run 的 trial0/1 保留；`run_end` 从合并记录重算（复核 43 口径）、重算 sha、同步 `frozen.finish`、`validate_trace` 过 E-V11。
- 混合来源可接受：`build_text_orchestrator(config, task, seed=args.seed + trial)` 对每个 cell 用 seed+trial 重置 agent/user，trial2 在主 run 与补跑里随机流相同；但报告必须写明 task112 三格来自「主 run t0/t1 + 补跑 t2」，不能声称同源。
- 顺带核对 B2 主 run（我复算）：149/150、缺 task112 trial2、0 error/infra/judge_error、48 judge calls、成本 **$18.5365817**（agent 16.8149193 / user 1.4751172 / judge 0.2465452）、单价 $0.12440、mean reward **0.8389**（n=149）、4488 records；与 Evaluator 报数一致。

## 复核 44 — M2-4 B2 合并件抽查（2026-11-27，提交 51f9b90）

结论：**PASS（0 BLOCKER / 0 MAJOR / 2 MINOR）**，放行 B3。产物 `experiments/m2-4-b2-merged/{trace.jsonl,frozen.json,MERGE.md}`。

我独立复核（不采信 MERGE.md 自述）：

- `validate_trace.py experiments/m2-4-b2-merged/trace.jsonl --frozen .../frozen.json` → `OK: 1 run, 4532 records, run_id=20261127T042907Z-m2-4-b2-38ea008b, trace_sha256=26d1349e…a951`。
- 记录构成：1 run_meta + 4101 message + 150 reward + 150 db_snapshot + 48 judge_call + 81 assertion_eval + 1 run_end = 4532；单 run_meta/run_end。
- 分母：150 reward = 50 task × 3 trial，无缺格；task112 三格 = 1.0/1.0/1.0（全部来自补充 run，主 run 的 t0/t1 已整段丢弃，符合 Chief 批的 A 方案）；全 0 task 15 个与报表一致。
- 汇总口径（复核 43 的教训）：`run_end.cost_total_usd=18.7468226`（agent 17.0211492 / user 1.4791282 / judge 0.2465452）与逐记录求和**精确相等**，tokens 亦然；n_scored=150、n_infra_error=0、n_judge_errors=0、n_judge_retries=0、n_judge_calls=48。
- call_id：48 个 judge_call 全唯一；81 个 assertion_eval 的 call_id 全部能解析到 judge_call（E-V6 过）。
- 同源与改签：4531 条非 run_end 记录 run_id 统一为主 run；被丢弃的主 run task112 记录 98 条、追加补充 run 中间记录 142 条，数字与 MERGE.md 一致。
- 补充 run 冻结：cap ¥7.25（$1.0）、task ['112']、max_errors 10、seed 20261124、group B；合并后 frozen 块与主 run 逐字节相同，`frozen.finish` 同步 4532/150。
- 成本：记录口径 $18.7468226（$0.12498/cell）＋丢弃的 $0.5563＝实花 **$19.3030875**（主 18.5365817 + 补 0.7665058），与报表一致；两次网关中止 0 成本。
- `recompute_costs` 我重跑 B1 时同法验过口径；B2 由 Evaluator 执行，报 `ratio 1.0 / records_changed=0`，记录数与我一致。

MINOR 44-1：补充 run 的 `code.project_commit=bc177d6c` 与主 run 冻结的 `d9482edb` 不同；我核 `git diff d9482edb bc177d6c -- scripts src configs tests` 为空（代码相同，差异只是文档提交），但 MERGE.md 未记这一行，补上以免后人误认为跨代码版本合并。

MINOR 44-2：B2 单价 $0.12498 比 B1 的 $0.09212 高 35.7%，B3/B4 模块更多，150 格记录口径可能在 $18.8–$20 区间；若有缺格补跑，实花会贴近 $20.5 上限。建议 B3/B4 每组开跑前先按 B2 单价估一遍，缺格补跑仍走 Chief 单独批准，不要在组内自行挪用。

B3 放行条件（已核对）：`configs/m2/groups.yaml` 中 B3 = dynamic_context/skills/rag/tool_routing/state_tracking/policy_guard，`group_options.B3.policy_guard.enforce=true`；配置 sha 与 calib2 冻结一致（modules ddd307af…、groups 9ade55a9…、skills 97f51d6a…）；tracked tree 干净（只有 `experiments/**` 未跟踪）；`--max-errors 10`、`--seed 20261124`、`--num-trials 3`、Test 50 条不变，新 run_id、cap ¥149（$20.5）。

## 复核 45 — M2-4 B3 抽查（2026-11-27，提交 2d855fc）

结论：**PASS（0 BLOCKER / 0 MAJOR / 2 MINOR）**，放行 B4。产物 `experiments/m2-4-b3/{trace.jsonl,frozen.json}`，run_id `20261127T104318Z-m2-4-b3-821538fc`。

我独立复核（命令：`validate_trace.py experiments/m2-4-b3/trace.jsonl --frozen .../frozen.json`；自写脚本逐记录求和）：

- `OK: 1 run, 4550 records, run_id=…821538fc, trace_sha256=ecb8635d2d9fe8b23d99deb5d90620796f678a2419f20f2d2de9cb3bceae75bd`，无 `VALIDATION_FAILED.txt`。
- 记录构成 4550：1 run_meta + 4119 message + 150 reward + 150 db_snapshot + 48 judge_call + 81 assertion_eval + 1 run_end；单 run_meta/run_end。
- 分母：150 reward = 50 task × 3 trial，每 task 恰好 3 格，无缺格无重复；任务集合与 A-002 的 50 条 Test 逐项相同（也与 B1/B2 同序）。
- 汇总口径：`run_end.cost_total_usd=19.3955906`（agent 17.678499 / user 1.4984052 / judge 0.2186864）== 逐记录求和（补偿验证 `abs(diff)<1e-9`）；tokens 双向对上（agent 24,967,730 / user 1,348,130 / judge 193,816 输入；输出 223,128 / 46,961 / 7,772）。
- 计数：n_scored=150、n_infra_error=0、n_judge_errors=0、n_judge_retries=0、n_judge_calls=48、n_not_evaluated=0；150 条全 `user_stop`；48 个 judge_call.call_id 全唯一，81 条 assertion_eval 全部解析。
- 奖励：mean **0.8133**（n=150），全 0 共 18 个 task（6/8/11/18/19/32/38/39/52/59/64/68/74/79/80/104/105/107），与报表一致；单价 $19.3955906/150 = **$0.129304**。
- 预算：$19.3956 ≤ 单组 cap $20.5；M2-4 累计 $19.0957+$19.3031+$19.3956 = **$57.7944 / $81**，剩 $23.2056，B4 的 $20.5 装得下，余 $2.7 作补格储备（补格仍须单独批准）。
- 模块确实在工作（不是「没触发」）：`features.policy_guard` 在 1875 条 assistant 记录上全部有值，**37 次 violation** 分布在 **26 个 cell**，全部是 `missing_explicit_confirmation`（`missing_authentication` 0 次——说明 `state_tracking` 的认证标记在写调用前已正确置位，否则所有写都会报未认证）；`state_tracking` 记录含 orders/authenticated/confirmed。
- 抽查拦截是否伤及有效行为：B2/B3 用同一 seed，可逐 cell 配对。26 个有拦截的 cell 上 B3 奖励和 19.0 vs B2 20.0（≈持平）；全 150 格 B3 122 vs B2 127（−5），其中拦截 cell 只贡献 −1，其余 124 格 −4。**结论：B3 相对 B2 的下降不能归因于 policy_guard 拦截本身**，报告里要写明这句，别把 −5 说成「拦截太严」。

MINOR 45-1：DESIGN:692 写「`policy_guard`/`self_check` 的每个 issue/violation 带 `trigger`（…工具名）」，但 B3 trace 里 violation 的实际字段是 `{tool, reason}`，**没有 `trigger`**；`self_check` 的 issue 才有 `trigger`。要么改代码补 `trigger`，要么改 DESIGN 措辞（`tool` 已是同一信息），M2-6 报告引用前统一。

MINOR 45-2：B3 的 policy_guard 37 次拦截全是「缺显式确认」，`missing_authentication` 为 0；报告须分别给「拦截次数 / 覆盖 cell 数 / 拦截后用户确认并完成的比例」，否则「没效果」和「没触发」还是分不清。拦截后重发确认、下一轮完成的比例我这轮没逐条统计，标「未测」，留 M2-6。

B4 放行条件（已具备）：`groups.yaml` B4 = 六模块 + self_check，`policy_guard.enforce=true`、`self_check.enforce=true, max_feedback=2`；参数同 B3（`--max-errors 10`、`--seed 20261124`、`--num-trials 3`、50 条 Test）；新 run_id、cap ¥148.6（$20.5）、开跑前做 401/200 认证探测。

## 复核 46 — M2-4 B4 抽查 + 四组总抽查（2026-11-28，提交 c4947f3）

结论：**PASS（0 BLOCKER / 0 MAJOR / 3 MINOR）**，stage 3 的 Reviewer 抽查项可判过。B4 产物 `experiments/m2-4-b4/{trace.jsonl,frozen.json}`，run_id `20261127T133049Z-m2-4-b4-4f7c9ef5`。

### B4 单项

- `validate_trace.py experiments/m2-4-b4/trace.jsonl --frozen .../frozen.json` → `OK: 1 run, 4522 records, …trace_sha256=8b9e6501…f658`。
- 4522 = 1 run_meta + 4091 message + 150 reward + 150 db_snapshot + 48 judge_call + 81 assertion_eval + 1 run_end；n_scored 150、n_infra_error 0、n_judge_errors 0、n_judge_retries 0、n_judge_calls 48、n_not_evaluated 0；150 条全 `user_stop`；48 个 judge_call 全唯一、81 条 assertion_eval 全解析。
- 成本：`run_end.cost_total_usd=19.1084579`（agent 17.3718447 / user 1.5009836 / judge 0.2356296）== 逐记录求和；单价 $19.1084579/150=**$0.12739**；`recompute_costs --exp-id m2-4-b4` → `records_changed=0`、`old=new=19.1084579`、`ratio 1.0`、`pricing_sha256_match=true`（价目 2026-11-26.4）。
- 分母：150 = 50 task × 3 trial，无缺无重；mean **0.8133**（122/150），全 0 task 17 个（8/11/13/18/22/39/49/52/59/66/71/74/79/85/105/107/112），与报表一致。
- 模块：`features.self_check` 在 1839 条 assistant 记录上全部有值，`overwritten=False` 1839/1839（没有覆写原文）；warn 376、`feedback_sent=True` 112、`released=True` 7；issue 计 523 个 `unsupported_number` + 119 个 `claim_without_receipt`（覆盖 78 个 cell）。

### 四组总抽查

- **同一分母**：B1/B2/B3/B4 的 `(task_id, trial)` 集合**逐格完全相同**（各 150 格），且任务集与 `experiments/m1-k3-A-002/frozen.json` 的 50 条 Test 逐项相同；四组 frozen 的 `seed=20261124`、`max_errors=10`、`num_trials=3`、`max_steps=200`、`tasks.split=retail_50` 全部一致。
- **A 没有重跑**：A-002 frozen `finished_at=2026-11-26T04:32:30Z`、n_scored 150、sha `85c7b4a4…d2b9`，早于 M2-4 首跑（2026-11-27T00:52Z），未被本轮触碰。
- **frozen 与组配置对齐**：B1 两模块 → B2 +rag/tool_routing → B3 +state_tracking/policy_guard(`enforce=true`) → B4 +self_check(`enforce=true,max_feedback=2`)；`module_options` 四组之间**只有这两项的差异**，其余模块选项逐项相同；价目四组同为 2026-11-26.4、judge 同为 `zai.glm-5/1024`。
- **代码同源**：四组 frozen 的 `code.project_commit` 分别是 54b6e48 / d9482edb / 21896d3e / 62fdb1fb（都是文档或评审提交），我逐个对 `62fdb1fb` 跑 `git diff --stat <c> 62fdb1fb -- scripts src configs tests`，**四次输出都是空**，所以组间差异只来自 frozen 记录的 enabled_modules/options，不是代码漂移。
- **成本对齐**：记录口径 B1 $13.8181696 + B2 $18.7468226 + B3 $19.3955906 + B4 $19.1084579 = **$71.0690**；实花 $19.0957 + $19.3031 + $19.3956 + $19.1085 = **$76.9029 / $81**（差 $5.8339 = B1 首跑及中止 + B1/B2 被丢弃格与补跑）。M2 累计 ≈ $3.0852 + $76.9029 = **$79.9881 / $100**。与 ledger、EXPERIMENTS §20.5 一致（差 0.0001 为逐项四舍五入）。
- **B3/B4 的 0.8133 是巧合**：两组都是 122/150，但逐 cell 配对后 **15 差 / 15 好 / 120 同，净值 0**；B2→B3 是 17 差 / 12 好 / 121 同（净 −5）；B1→B2 是 13 差 / 19 好 / 118 同（净 +6）。报告只能写点估计，显著性留 M2-6 的配对 Bootstrap。

### 遗留与 MINOR

- **复核 42 的 MAJOR 仍未关闭**：`scripts/run_trace.py:assertion_records` 仍是 `if run.reward_info is None: return [], []`，真实形状（reward_info 存在、`nl_assertions` 为空、termination=too_many_errors）仍会报 `judge_missing_assertion`。四组本次全部 150 格 `user_stop`，未触发这条路径，**不影响本轮数据**；但它必须在 M2-6 出数前修掉，否则以后任何中止格都会被误报成 judge 错误。
- MINOR 46-1：`experiments/m2-4-b1/VALIDATION_FAILED.txt` 与 `experiments/m2-4-b2/VALIDATION_FAILED.txt` 仍在，内容都是 `E-V11 … 缺少 1 个 trial … 首个 ('112', 2)`——这是合并前的 149/150 主 run，属正常归档；但报告要明确「四组 canonical 产物是 `m2-4-b{1,2}-merged` 与 `m2-4-b3/b4`」，否则别人 grep 到 VALIDATION_FAILED 会误以为四组没过校验。
- MINOR 46-2：四组的 `config_sha256`、`groups_sha256`、`modules_sha256`、`skills_sha256` **完全相同**（0d86c360…/9ade55a9…/ddd307af…/97f51d6a…），组间差异只由 `enabled_modules` + `module_options` 承载。M2-6 报告不要拿 config_sha 当组指纹。
- MINOR 46-3：B4 的 523 个 `unsupported_number` 是「只诊断、不反馈」（`e9ad8c0` 口径），真正进反馈的是 119 个 `claim_without_receipt`；报告要写清这个分流，并写 `feedback_sent=112 / released=7 / overwritten=0`，否则 523 与 112 对不上会像统计错误。

B4 放行后续（M2-5）：九维只用 Dev30+Regression16，Test/Holdout 不得触碰；这是另一阶段，我已按 stage 3 范围收口。

## 复核 47 — 复核 42 MAJOR 修复验证 + M2-5 输入可行性（2026-11-28，提交 3a18e88）

### A. `assertion_records` 修复：PASS（0 BLOCKER / 0 MAJOR / 1 MINOR）

- `scripts/run_trace.py:851` 新增 `if _termination_value(run) not in ("agent_stop", "user_stop"): return [], []`。
- 我用真实形状复现（reward_info 存在、`nl_assertions=[]`、task 带 2 条断言）：`user_stop` / `agent_stop` → 仍发 `judge_missing_assertion`、`missing_assertion_indices=[0,1]`；`too_many_errors` / `max_steps` → **不再发**；`reward_info=None` → 不发；`user_stop` 且 judge 只回 1/2 条 → `missing=[1]`（位置映射未被打坏）。
- `pytest -q -o addopts='' tests/test_run_trace.py` → **83 passed**；新增的两条回归用的是真实形状（termination + 空 nl_assertions），不是之前的 `reward_info=None` 假形状。
- MINOR 47-1：判定「已评估」的元组在 `run_trace.py:851` 与 `:918` 各写一份，建议提取常量，避免两处将来漂移。

### B. M2-5 的 184 次九维**没有输入**：确认 BLOCKER（阻塞的是 M2-5 范围，不是代码）

我独立数过（`data/splits/retail50/*.json` + 各 trace 的 reward.task_id）：

- 切分自洽：Dev 30 / Reg 16 / Test 50 / Holdout 18，两两交集为 0，`(Dev∪Reg)∩Test = 0`。
- B 组四份 canonical trace：`m2-4-b1-merged`、`m2-4-b2-merged`、`m2-4-b3`、`m2-4-b4` 各 **50 scored，Dev 0、Reg 0、Test 50**。
- 现有可用的非 Test trace：`m2-2-b0` 10 条（B0，全 Dev）、`m2-3-calib2` 5 条（B4，全 Dev）、`m1-8-rollout-reg` **16 条（group A，K3/none/4096、GLM-5 user、seed 20261124，num_trials=1，code 178f08a5，全 Reg）**。
- 所以「B1–B4 × 46 条」在当前产物下不可执行；用 Test50 trace 跑九维违反 Test 禁入，不能做。Evaluator 的结论我确认成立。

成本我按 M2-4 实测单价重算（不采信估表里的单个均价）：

| 方案 | agent | judge | 合计 | 说明 |
|---|---|---|---|---|
| 1. 只补 B4×46 | 46×$0.12739=$5.86 | 46×$0.0384=$1.77 | **$7.63** | 超 M2-5 cap $0.13；只有 B4 vs A |
| 2. B1–B4×46 | 46×$0.473794=$21.80 | 184×$0.0384=$7.07 | **$28.86** | M2 顶到 ~$108.9 > $100，**否决** |
| 3. B1–B4×Reg16 | 16×$0.473794=$7.58 | 64×$0.0384=$2.46 | **$10.04** | 超 cap $2.54；四组配对、n=16 |
| 3+. 方案 3 加 A 的 16 条 | 同 3 | 80×$0.0384=$3.07 | **$10.65** | A 的 Reg16 trace 已有（m1-8-rollout-reg），只需补判 |

- judge 单价 $0.0384 **未测**：九维 prompt 长度还没有实测样本，K3.1 输入 $4/M、输出 $20/M，若 prompt 8k 输入、1k 输出就是 ~$0.052/call；建议按 +25% 预留（方案 3+ 约 $11.3–11.6）。
- 若 cap 必须守住 $7.5：**B1+B4 只跑 Reg16**（加 A 共 48 次 judge）≈ 16×($0.09212+$0.12739)+48×$0.0384 = **$5.36**，装得下，但丢掉 B2/B3 两环。

我的建议：**方案 3+**（四组 Reg16 + A 复用其 Reg16 trace 补判）。理由：九维的价值是「失败模式分布」和模块链归因，B1→B2→B3→B4 必须同任务配对才有意义；n=16 只能做描述性诊断，不能做推断（0.1 的差≈1.6 格），报告要明写。若用户坚持不动 cap，就取 B1+B4 Reg16 那一档，并接受链条缺两环。

无论选哪档，M2-5 的验收（原写 184/184）都要改口径，属计划变更，需用户批准；M2-5 在批准前**不得产生付费调用**。

## 复核 48 — M2-5 九维证据与 B4 judge 重试（2026-11-28，提交 `00efc36` + `experiments/m2-5/*`）

### A. B4 的 6.25% judge 重试：**保留，不重跑**

- 事实（`experiments/m2-5-b4-rollout/trace.jsonl`，task 54）：`call-8` attempt=1 `json_valid=false`、`retry_reason="invalid_json"`；`call-9` attempt=2 `json_valid=true`；`assertion_eval` 只引用 `call-9`；两次调用都计费（$0.0054088 + $0.005396），已进 run_end；task 54 的 reward 是 **0.0**（DB 0.0 / NL_ASSERTION 1.0）。
- 判定：这是**格式重试**（返回不是合法 JSON），不是判定重采样——失败那份无法解析、没有参与评分；该格最终分由 DB 决定，重试不可能把 0 翻成 1。四组 0 缺格、0 infra、0 judge_error。
- 6.25% 是监控阈值，不是有效性判据；重跑要 $5.8，换不到任何结论变化 → **保留**。报告里请按「每格最多 2 次、`retry_reason=invalid_json`」口径写重试率，不要写成「judge 不稳定」。

### B. 复核通过的部分

- 四组 rollout `validate_trace` OK；各 46/46 scored、0 infra/error/judge_error、全 `user_stop`；task 集合 **与 `devreg46` 完全相同**（Dev30+Reg16），`∩Test=0`、`∩Holdout=0`；四组 tasks sha 同为 `6581f616…`，seed 20261124、num_trials 1、max_errors 10、max_steps 200、pricing `144e3c…`/2026-11-26.4；module 列表 B1–B4 逐级正确。
- 九维 184 = 4×46：每 arm 46 个 task、9 个维度齐全、`native_reward` 与 rollout trace 逐格一致；`prompt_sha256` 每 arm 46 唯一；judge 为 `anthropic/global.moonshotai.kimi-k3.1`、3072、effort none。
- A 的三份 M1-8 trace 5+25+16=46，互不重叠且全部落在 devreg46 内。

### C. 问题

- **MAJOR 48-1（成本不可复算）**：B1 九维 `summary.cost_usd = $1.573441`，但 46 条记录 `cost_usd` 求和只有 **$1.264711**，差 **$0.30873（24.4%）**；`docs/EXPERIMENTS.md` §21.3 与 `summary.json` 用的都是 summary 值，**总 $27.0563 因此不能由 records 复算**。B2/B3/B4 的 summary 与记录和一致，只 B1 不一致。要求：逐项列出这 $0.3087 对应哪几次调用（时间/tokens/任务），或明确标注「估算、不在 records」，并重算九维合计与 M2-5 总计。
- **MAJOR 48-2（重试计数三处不一致）**：按 `attempts` 实际是 **B1 6、B2 4、B3 6、B4 3（共 19 次重试 / 203 次调用）**；`summary.retries` 是 1/4/6/3；`docs/EXPERIMENTS.md` §21.3 表里是 **1/0/0/0**（全错）。B1 的 `retries=1` 与它自己 6 个双次尝试记录（task 3/69/82/94/108/109）直接矛盾。要求：统一从 `attempts` 复算，三处同值。
- **MINOR 48-3**：`attempts` 不是完整调用日志——B1 task 43 记录里只有 1 次成功调用，§21.3 文字承认「两次 JSON 失败后重跑才成」，那两次调用与花费不在 records 里。应在 `attempts` 里保留全部尝试，或单列 `prompt_sha256` 相同的历史调用。
- **MINOR 48-4**：`experiments/m1-8/nine_dim.py:182` 的 `uncached = max(0, inp - cached - write)` 把 Anthropic 的 `input_tokens`（本就不含 cached）当总 prompt，导致每次少算 7 个 uncached tokens（~$0.0013/arm，量级可忽略，但公式语义错）。
- **MINOR 48-5**：四份 frozen 都是 `project_dirty=true, project_status_n=1`，但没记 dirty 路径；大概率是当时未跟踪的 `data/splits/retail50/devreg46.json`（`00efc36` 才入库）。tasks sha 已冻结、可复现，但 frozen 应把 status 列表或路径记下来。

### D. A 的 v1 重判（写本复核时进行中，19/46）

- 19 条 $0.7046（单价 $0.03708），外推 46 条 **≈$1.71 > cap $1.7**；脚本的 cap guard 是 `spent + 0.16 > cap` 就停，按此会在**约 42 条**时停 → A 会缺 4 条，配对比较就废了。建议 cap 提到 **$2.0**（M2-5 累计约 $28.77 ≤ $29.8），并记录实际花费（超 Chief 批的 $1.4，要写进例外）。

## 复核 49 — `3db9c59` 两条 MAJOR 修复与 A 重判（2026-11-28）

### A. 修复复核：两条 MAJOR 已消除

- **成本对账**：`summary.json` 逐臂给出 `cost_usd` / `cost_records_usd` / `cost_unaccounted_usd`。我独立求和：A 记录 $1.410028 + 差额 $0.136480 = $1.5465084；B1 $1.264711 + $0.308730 = $1.573441；B2 $1.272088 / B3 $1.402821 / B4 $1.239452 差额均为 0。`docs/EXPERIMENTS.md` §21.5 对照表与之一致，台账口径写明「实花 = summary、差额不可复算」。
- **重试口径**：按 `attempts` 实算 B1 6 / B2 4 / B3 6 / B4 3，调用 52/50/52/49，共 **19 次无效调用 / 203 次**；A 重判 5 次 / 51 次。§21.3 表已改为 `调用/重试` 并写对，§21.5 说明旧 `summary.retries` 只统计「resume 跳过」、已弃用。
- **A 重判**：`nine_dim_a_rejudge.json` 46/46、0 error、$1.5465084、Good29/Impr11/Bad6、`m2-nine-dim-v1`、3072、任务集与 `devreg46` 完全一致、native 通过 33/46（mean 0.7174，与 M1-8 A 的 native 一致）。cap $2.3、run_id `20261128T0745Z-m2-5-a-rejudge`。
- **配对复核**：我用 `case_class` 逐任务重算 A vs B1–B4，与 §21.3 完全一致——B1 33/7/6、B2 32/7/7、B3 33/6/7、B4 **28/8/10**；B4 相对 A 变差 10 条，确为四组最多。
- **成本合计**：九维 $5.4878 + A $1.5465 = $7.0343；M2-5 $28.6028 ≤ $29.8。复算通过。

### B. 问题

- **MAJOR 49-1（§21.3 的 B4 2×2 写错）**：正文写「B4：native pass 25 / fail 21」，实际是 **pass 36 / fail 10**（0.7826 = 36/46，九维 `native_reward` 与 rollout 逐格一致，我逐条数过）。同句的 26 Good / 15 Improvable / 5 Bad 与「native=1 判 Bad 1 条（task 46）」是对的。这是报告数字错误、不影响数据，但 M2-6 会直接引用，必须在置 DONE 前改掉。
- **MINOR 49-2**：`summary.json` 的 `nine_dim.B1.retries` 仍是旧字段且值为 **1**（与 `retries_records=6` 矛盾），虽已声明弃用，建议改名或删掉，免得下游误读。
- **MINOR 49-3**：`docs/EXPERIMENTS.md` 节序乱了——§21.5、§21.6 排在 §21.4 之前（`### 21.4` 在 1195 行），建议按序重排。

### C. 结论

**0 BLOCKER / 1 MAJOR / 2 MINOR。** 两条原 MAJOR 的修复我独立验过、成立；B4 重试「保留」的判定不变。MAJOR 49-1 是一行数字，改完贴 diff 即可，不必整轮复审；改掉后我同意 M2-5 置 DONE、开 M2-6。

### 复核 49 补记（`d48fcfc`，2026-11-28）

- MAJOR 49-1 **已关闭**：`docs/EXPERIMENTS.md:1173` 已改为 `native pass 36 / fail 10（0.7826 = 36/46，与 rollout 一致）`；我按 `native_reward` 逐条复核为 36/10，2×2 四个格也自洽（26 Good + 9 Improvable + 1 Bad 通过；4 Bad + 6 Improvable 失败）。
- MINOR 49-2 **已关闭**：`summary.json` 旧字段改名 `retries_legacy_unused_resume_counter`（值仍 1，只作历史），新增 `nine_dim_note` 指明权威口径 `nine_dim_v1.*.retries` = 6/4/6/3，A=5。
- MINOR 49-3 **已关闭**：§21.4 回到 §21.3 与 §21.5 之间，节序 21.1→21.6。
- 该 commit 只改 `docs/EXPERIMENTS.md` 与 `experiments/m2-5/summary.json`（19 insertions / 18 deletions），**未改任何 trace / 九维结果 / 成本数据**；`budget.total_usd` 仍 $28.602808。
- **复核 49 结项：0 BLOCKER / 0 MAJOR / 0 MINOR。M2-5 通过，可置 DONE。**

## 复核 50 — M2-6 报告 `reports/m2-6-report.md` 与 DESIGN §9.1（2026-11-28，提交 `60825d8` / `01d6bba`）

### 结论：**0 BLOCKER / 0 MAJOR / 3 MINOR**（拆模块证据另行出复核 51）

### A. 我独立重算、与报告一致的部分

- Test50（A-002 冻结，150 格/组）：A 0.8000、B1 0.8067、B2 0.8467、B3 0.8133、B4 0.8133，逐格配对差 +0.0067/+0.0467/+0.0133/+0.0133，全部复算一致。
- 变好/变差/相同格数：B1 20/19/111、B2 17/10/123、B3 19/17/114、B4 15/13/122，逐条对得上。
- 稳定性：任务级 trial 间 sd 均值 A 0.1980、B1 0.1320、B2 0.1226、B3 0.1508、B4 0.1320；全 1 任务 A 28、B1 33、B2 35、B3 32、B4 33；全 0 任务 A 1、B1 3、B2 2、B3 2、B4 3。报告全对。
- Dev/Reg（n=46）：A 0.7174、B1/B2/B4 0.7826、B3 0.7609；配对差 +0.0652/+0.0652/+0.0435/+0.0652，变好/变差 4/1、6/3、7/5、10/7，全部一致。
- 模块链：A→B1 +0.0067、B1→B2 +0.0400、B2→B3 −0.0333、B3→B4 0.0000，四段 CI 全跨 0，复算一致。
- 九维 §4 与 §5 成本表与复核 48/49 的结论逐项一致；`Cohen's h = 0.0337`，写 0.03 合理。
- DESIGN §9.1 我对着源码核过：`features.py:29,36` 确实 import τ² 的消息与 `Tool` 类型；模块代码里没有读 task 金标/reward（grep 只命中文件头注释与 `task_id` 参数）；`policy_guard.post` 在 enforce 时确实改 `assistant.tool_calls`（全拦时置 `None` 并写 `_GUARD_BLOCKED_MESSAGE`）；B0 输入等价测试在 `tests/test_m2_features.py:198`。§9.1.1 的模块行号区间与代码基本对齐（个别 ±3 行，不影响结论），§9.1.3 的 6 条验收可执行（`rg` 静态边界、parity、负向、执行归属、隔离、不破坏 M2）。

### B. 问题

- **MINOR 50-1（Bootstrap 不可逐位复现）**：我用三种实现复算，12 行 CI 里 10 行能精确复现——需要「`np.random.RandomState(20261124)` 在整份报告内**顺序复用**」才与 §1/§2 完全一致；而 §3 的 B2→B3 我用任何单一实现都只能到 [−0.1067, +0.0333] 或 [−0.10, +0.04]，与报告的 [−0.1000, +0.0333] 差 ≤1 个格。报告没有提交统计脚本、也没写 RNG 家族与计算顺序，别人无法得到同一组数。要求：把脚本提交进 `reports/`（或 `experiments/m2-6/`），注明 `RandomState` + 顺序 + 百分位法，重跑一遍核对 12 行。
- **MINOR 50-2（Chief 点的两处小修还没落）**：`reports/m2-6-report.md:78` 仍是 `（$81→）`，缺值（应为 `$80→$81`）；§7 仍写「与 `docs/DESIGN.md` §9.1 对齐」，没有指向 §9.1.1/§9.1.3。两处都是 Chief 明确要求的，随下一个 commit 改掉。
- **MINOR 50-3（§8.2 措辞易误读）**：`8 好 / 10 差 / 28 同` 是**九维 class 配对**（Dev/Reg n=46），跟在「Dev/Reg 46 条上四组也都跨 0」后面容易被读成原生 reward 配对（原生是 10 好/7 差）。建议在 §8.2 加「（九维 class 配对）」。

### C. 判定

报告的主结论（Test50 与 Dev/Reg 上四组相对 A 均不显著、模块链无正收益、稳定性是唯一稳定正向、B4 九维「变差」最多）**成立**，且没有挑对自己有利的口径。三个 MINOR 都是可复现性与文字问题，不挡 M2-6 的拆模块执行；报告在 M2-7 终审前把 §B 三项改完即可。

## 复核 51：M2-6 拆模块（LOO）+ 报告 MINOR 修正 + 预算（2026-11-28）

范围：`be8d3c9`（三个 MINOR + 报告修订）、`a7c3f7e`（LOO 两组 + EXPERIMENTS §22 + 报告 §4.5）、`f99871c`（实花更新）。**结论：PASS，0 BLOCKER / 0 MAJOR / 4 MINOR。** 不阻塞 stage 5 通过。

### 独立复核通过项（均为我自己跑命令的结果）

1. **LOO 数据**：`experiments/m2-6-loo-dc`、`-loo-sk` 各 30/30、0 infra / 0 error / 0 judge_error、全部 user_stop；`validate_trace` OK（881 / 889 records，sha `c46e291a…37077` / `9e76edbf…1c6680`）；`recompute_costs --exp-id` 两组 `ratio 1.0`，`new_usd` 3.1233752 / 3.5436227，合计 **$6.6669979**；judge 各 13 次调用、13 个唯一 call_id、模型 `anthropic/zai.glm-5`、0 重试。
2. **同批对照**：`experiments/m2-5-b4-rollout` 46 格里取 Dev30 子集，mean **0.8333**（25/30）；两组 Δ = −0.0333（24/30）与 0.0000（25/30），好/差/同 3/4/23 与 4/4/22，逐任务翻转与报告一致（dc 差 31/43/90/109、好 7/57/76；sk 差 31/46/87/93、好 7/57/76/82）。
3. **frozen 可复现**：`group`、`groups_path=configs/m2/groups_loo.yaml`、`groups_sha256=9fc298d1…bf7b`、`enabled_modules` = B4 精确减一个（dc 缺 dynamic_context、sk 缺 skills）、`module_options` 与 B4 **逐字段相等**、`config_sha256=f390d721…1718`、`tasks.split=dev`、30 个 id 与 `data/splits/retail50/dev.json` **完全相同**、∩Test=0 ∩Holdout=0 ∩Reg=0、seed 20261124、num_trials 1、max_steps 200、max_errors 10、`code.project_commit=d5bf794`（dirty=False）、pricing 2026-11-26.4。`configs/m2/groups.yaml` 字节未变，sha `9ade55a9…29b4` 与 M2-3 标定锚点相同。
4. **报告口径**：§4.5 明确「Dev30 × 1 trial = 30 格，不是 150」「单 trial、n=30，只作探索性归因，不写因果」「CI 跨 0，不能判别单模块价值」；Δ/CI/翻转/成本/run_id/sha 与产物逐项对得上。
5. **三个 MINOR 落地**：`reports/m2-6-bootstrap.py` 存在（docstring 写 `random.Random(20261124)`、消费顺序、percentile 250/9750），我实跑得到 §1–§3 全部数字，含 Dev/Reg B1 CI 上界 **+0.1739**（与修订一致）；`:78` 已补 `$80→$81`；§7 指向 `docs/DESIGN.md` §9.1.1/§9.1.3；§8.2 已标「九维 class 配对」并写原生 10 好/7 差/29 同。
6. **预算**：$115.2579 = M2-2 $0.7344608 + M2-3 $2.3508 + M2-4 实花 $76.9029 + M2-5 $28.6028 + M2-6 $6.6670，与报告 §5 的 $115.26 一致，≤$120 例外口径。

### MINOR

- **51-1（复现口径分裂）**：`reports/m2-6-bootstrap.py` docstring 称「全报告共用一个 `Random(20261124)`」，但 §4.5 的两个 CI 实际来自 `experiments/m2-6/analyze_loo.py`（独立 rng、`diffs` 按字符串 task 排序）。两个脚本都能复现各自数字，但同一组数据在 bootstrap 脚本的消费顺序下得到 skills CI `[−0.1667, +0.1667]`，与报告的 `[−0.2, +0.2]` 不同。建议 §4.5 注明「数字由 analyze_loo.py 生成」并写清排序口径，或把 LOO 表并入 bootstrap 脚本。
- **51-2（聚合 cap 不是代码约束）**：报告/§22 写「两组共 $7.6（例外 8）」，但 frozen 逐组 `cap_amount` 为 ¥29.0 / ¥32.4 = **$4.00 / $4.47，合计 $8.47 > $7.6**；两个 run 各按自己的 cap 停，没有跨组聚合闸门。实际 $6.6670 未超，不影响数据，但「两组共 $7.6」目前只是事后陈述。
- **51-3（$108.59 残留）**：`reports/m2-6-report.md` §8.1 第 4 条仍写「M2 累计 $108.59」，与 §5 已更新的 $115.26 矛盾；`docs/TASKS.md:165`、`docs/DASHBOARD.md:37/76`、`docs/PROGRESS.md:776/787/795` 也仍是 $108.59（属 pre-M2-6 口径但未标注「不含 M2-6」）。报告内必须先统一，PM 文件建议标注口径。
- **51-4（分析产物缺 sha）**：`experiments/m2-6/loo_summary.json` 的 `run_end.trace_sha256` 为 `null`（run_end 记录里本就没有该字段，sha 在 `frozen.finish.trace_sha256`），报告表里的 sha 是对的但 summary 自身不自洽；建议 analyze_loo 从 frozen 读 sha。

### 说明

- 我复核了 §1–§3 的 17 行数字（差分、CI、好/差/同）全部与脚本输出一致；§2 A 的 46 条 = 5+25+16 三份 trace 之和。
- LOO 两组只有 Dev30，Test/Holdout 未被用于拆模块，符合预注册与实验纪律。

## 复核 52：M2-7 总复核（报告 + 验收页 + 聚合闸门）（2026-11-28）

范围：`e6b21d3`（51-1…51-4）、`45d3a87`/`7407ae8`（验收页与台账）、`8fd0025`（`--batch-plan` 聚合闸门），并回看 `a7c3f7e`/`be8d3c9`/`f99871c`。**结论：PASS，0 BLOCKER / 0 MAJOR / 3 MINOR —— M2-6 报告可交用户验收。**

### 一、51-1…51-4 已真关（逐条实测）

- **51-1**：报告 §4.5 现写「CI 由 `experiments/m2-6/analyze_loo.py` 产出，单流 `Random(20261124)`、dc→sk 顺序、percentile 250/9750」，并列出替代口径 fresh-rng 的 skills CI `[−0.2000,+0.1667]`。我实跑 `analyze_loo.py --print`：dc `[−0.2,+0.1333]`、sk `[−0.2,+0.2]`，`paired_vs_B4_fresh_rng` 的 sk 为 `[−0.2,+0.1667]`，与文字完全一致；两种口径都可复现。
- **51-2**：报告 §4.5 与验收页都改成事实口径——frozen 逐组 cap ¥29.0 / ¥32.4 = $4.00 / $4.47、合计 **$8.47**，M2-6 无聚合计费闸门，$7.6 只是授权，靠单组 cap 与人工盯。与实际产物一致。
- **51-3**：`reports/m2-6-report.md` §8.1 第 4 条已是 **$115.26**；`grep -rn 108.59 reports` 无输出；PROGRESS 的旧值保留并逐处标「【2026-11-28 更正】M2-6 前旧值」，TASKS/DASHBOARD 已统一 $115.26。
- **51-4**：`loo_summary.json` 现含 `run_meta.{run_id,trace_sha256,group}`（sha `c46e291a…` / `9e76edbf…`）、`run_end`、`cost_check{run_end_equals_role_sum:true, recompute_costs_ratio:1.0}`，自洽。

### 二、聚合闸门 `8fd0025`（独立复现，零成本）

- 直接调用 `validate_batch_plan`，用 M2-6 真实 cap：`total_cap_usd=7.6`、两组 `4.0 / 4.47` → 抛 `BatchBudgetError`：`各组 cap 之和 $8.4700 > 总 cap $7.6000，拒绝启动`；把总 cap 改为 $8.47 则通过并返回 `batch_id/total_cap_usd/per_group_caps/sum_group_caps_usd/current_group/current_group_cap_usd/check`。校验位于 `out_dir.mkdir()` **之前**（`scripts/run_trace.py:1759-1798`），拒绝时不会创建 run 产物。
- 运行中止路径：`budget_stop_reason()`（`:736-750`）每格结算后按「单组优先、再批次累计」返回 `single`/`batch`；中止时先 `validate_trace` 再写 `BUDGET_EXCEEDED.txt`（含批次累计口径、run_id、trace_sha256、n_records），`return 3`，trace 保留（`:2201-2222`）。
- 测试：`pytest -q tests/test_run_trace.py -k batch` → **9 passed**（拒绝、接受并记录、非法值、台账累计与同 run_id 幂等、frozen batch、CLI exit 2 无产物、假成本累计超限 exit 3）。
- 删除行是 `budget_stop_reason` 抽取的等价重构，未改变无 `--batch-plan` 时的单组语义；`docs/DESIGN.md:436` 已写清字段与行为。

### 三、报告数字与口径（我自己从 trace 重算）

- Test50（150 格/组）：A **0.8000**、B1 **0.8067**、B2 **0.8467**、B3 **0.8133**、B4 **0.8133**；Dev/Reg（46）：A **0.7174**、B1/B2/B4 **0.7826**、B3 **0.7609**；九维 A 29/11/6、B4 26/15/5、B4 vs A **8 好/10 差/28 同**——与报告/验收页逐个相同。
- 成本：$3.0853（M2-2+M2-3）+ $76.9028（M2-4）+ $28.6028（M2-5）+ $6.6670（M2-6）= **$115.2579**，余额 $4.7421，≤$120 例外口径。
- 分母纪律：Test50 与 Dev/Reg 46 分两栏、无合并；A 的 Test50（A-002）与 Dev/Reg（M1-8）来源写明不可互替；四个 Test50 trace 与 Dev/Reg 46 的 reward 任务集 ∩Holdout **= 0**，Trace 里 Holdout task 数均为 0；LOO 只用 Dev30。
- 措辞：B2 +4.67pp 明确写「CI 上界含 0、不能称显著」；LOO 全程「单 trial、n=30、探索性、不写因果」；Test50 只报原生，九维只做诊断；B4 6.25% 重试、3072 截断 2 例、B1/A 差额不可复算均在 §6 与验收页披露。

### 四、MINOR（不挡验收）

- **52-1（PM 状态残留）**：`docs/DASHBOARD.md:21` 仍写「未关 MINOR：复核 51 的 51-1…51-4，清理中；51-4 留 M2-7」，`:57` 仍列「51-1…51-4 清理」为待做；`docs/TASKS.md:165` 写「MINOR 51-1…51-4 清理中」。三者与 `e6b21d3` 已全部关闭的事实不符，需 PM 同步。
- **52-2（验收页自相矛盾）**：`docs/M2_ACCEPTANCE.md` §4 已写「当前无未关 MINOR」，但 §5 选项 B 仍写「要求先清 51-1…51-4 再关闭」。建议把 B 改成「要求补 M2-7 新发现或其他保留项」，或直接删掉该理由。
- **52-3（缺 MDE，脚本头略窄）**：报告与验收页只给 CI，没有给最小可检测效应（MDE）/功效说明；以 Test50 n=150、CI 半宽约 ±8pp 计，应写明「只能排除 ≥8pp 量级的效应」。另外报告头「可复算脚本：`reports/m2-6-bootstrap.py`」未提 §4.5 的 `analyze_loo.py`（§4.5 正文已注明，头部补一句即可）。

### 五、给 Chief

0 BLOCKER、0 MAJOR。**M2-6 报告可交用户验收**；上述 3 个 MINOR 建议在 M2-8 关闭前由 PM/Evaluator 一并清掉，不影响用户先看结论。

## 复核 53：M3 立项草案 v0.1 只读复核（2026-11-28）

对象：`docs/M3_CHARTER.md`（`1f32ff6`，114 行）、`docs/M3_SUMMARY.md`；对照 `docs/DEVELOPMENT_PLAN_V2_1.md` §9、`docs/DECISIONS.md` ADR-0020、`docs/DESIGN.md` §9.1.3、`docs/TASKS.md` §6。**结论：不通过（作为待批草案可继续修），1 BLOCKER / 3 MAJOR / 6 MINOR。**

### BLOCKER

- **53-1（§2 模型事实错误，会烧掉 C 组 $24）**：草案写「Agent/User/Judge 统一 Bedrock GLM-5 网关」，但 B4 的 frozen 是：agent `openai/global.moonshotai.kimi-k3`、`reasoning_effort=none`、`max_tokens=4096`；user simulator `anthropic/zai.glm-5`、1024；judge GLM-5、1024、`reasoning_effort=low`（`experiments/m2-4-b4/frozen.json` 的 `agent.model` / `user_simulator.model` / `judges.nl_assertions.args`）。若 C 用 GLM-5 当 agent，C vs B4 就把 **Runtime 差异与模型差异混在一起**，预注册的主比较直接失效。`docs/TASKS.md:201` 的同一行是 M1-10 切 K3 之前的旧口径，也要改。建议 §2 逐项写「agent K3/none/4096；user GLM-5/1024；judge GLM-5/1024/low」，并注明该表是 M3-1 参数对照表的基线。

### MAJOR

- **53-2（§8 把「机制 GO」写成「M0-2 收口 GO」，越权且证据不足）**：ADR-0020 的 5 条负向测试作用在 fake executor 上，只能证明「单执行者、单次 DB 写、白名单隔离」这套机制成立；它证明不了真实 MCP 传输、工具 schema 保真、延迟/超时、评估器对齐、per-task DB 路由在真实任务下可用。把这些写成 M0-2 最终 GO，等于用单测替代端到端证据。建议：M3-1 只关「M0-2 机制结论：可行」；M0-2 的最终 GO/NO-GO 放到 G2（M3-3 之后），由用户确认；若因此跳过计划 §9 的「M0-2 前置」，记一条 PLAN_CHANGES 并写明批准人。
- **53-3（M3-3 的 C0 定义与 M3-4 顺序矛盾）**：M3-3 在 M3-4（模块移植）之前跑「C0 模块全开」，但此时 7 个模块还是 τ² 类型实现。要么 C0 用「τ² 侧模块 + 临时适配」跑（则它不等于最终 C，且 DESIGN §9.1.3 第 1 条尚未满足），要么 M3-4 必须先于 M3-3。草案只写「可并行」，没说 C0 用的是哪套代码。建议明确：C0 = DSH loop + τ² 侧七模块（最小适配）；M3-4 产出 C1 = 中性 core；G3 增加「同 5 条 B4 vs C1 parity 复跑」（C 侧约 $5–6，可从储备或 M3-5 上界内出），正式 C 组必须用 C1，不用 C0。
- **53-4（公平对照控制变量没写全，预注册只有一句话）**：主比较的可信度取决于逐项同参。草案 §2 只有一行「同网关同参数」，缺少：同一 Test50 的 task 集与 task sha、`num_trials=3`、`seed=20261124`、`max_steps=200`、`max_errors=10`、per-task user-sim prompt sha、judge model/prompt sha/max_tokens/effort/revision、七模块 `module_options`/skills sha/config sha、pricing 快照与汇率、addendum 语义与字符口径、官方 reward 与 `nl_assertions` 评估链；并要写明允许的差异只有「runtime loop、工具传输（MCP）、trace 格式」。另外要写死「B4 复用 M2 已跑 150 格，不重跑；C 用完全相同的 (task,trial) 集合」。B4 judge 重试 6.25% 是已知噪声源，需在协议里写「C 组 judge 重试率同样报，>5% 按同一判据决定保留/重跑」。

### MINOR

- **53-5（M3-0 双负责人）**：表格写「Dev（设计）/ PM（立项）」，与「每任务唯一负责人」冲突。建议拆 M3-0a 立项定稿（PM）、M3-0b 设计/参数表（Dev），或指定 Dev 为唯一 owner。
- **53-6（M3-6 预算依据错）**：46 × $0.152 = $6.99，但 M2 九维实测 $0.027–0.034/call（46 条约 $1.24–$1.55）。$7.0 是 5 倍余量，应写清「含重判/双跑/截断重试的余量」，否则分项依据不可信；或压到 $2.0 并把差额留给 C 组上界。
- **53-7（M3-3 读起来像重跑 B4）**：「分别过 B4 与 C0」会被执行成 B4 侧也新增 5 格。应写「B4 侧复用 `m2-5-b4-rollout` 同 5 条 trial0，只新增 C 侧 5 格」，否则分母与成本都变。
- **53-8（M3-5「DB 与冻结一致」歧义）**：终态必然变。应改为「run 前初始 DB sha256 == frozen 记录」+「终态 == trace 的 db_snapshot hash」。
- **53-9（G3「参数对照表签字」无签署人）**：建议写「Reviewer 核对 0 BLOCKER + 用户批准 M3-5 预算」，避免执行时无人负责。
- **53-10（负向测试 ⑤ 在方案 A 下不可实测）**：⑤ 是方案 B 的断言，A 方案不实现 B；建议降为单测/静态断言（executor 不执行时 trace 必须标 `not_executed`），并注明「B 仅保留为待验证备选」。

### 预算核对（算术层面无洞）

$1.00 smoke + $1.00 等价 + $24.00 C 组 + $7.00 九维 + $2.00 储备 = **$35.00**；C 组 $24 = 150 × $0.16，相对 B4 单价 +26%，作为「MCP 工具描述增加 token」的上界可接受，但必须在 smoke 后按实测重报（草案已写「先 smoke 实测再定」）。M2 余 $4.74 不结转、judge 探针 $1.4 需单独点头，口径正确。

### 复核 53 补记：v0.2（`d5d93d5` + `6a2fcd2`）复核（2026-11-28）

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR（剩余），可报用户批预算。**

- **53-1 已关**：§1.1/§2 改为 agent `openai/global.moonshotai.kimi-k3`/none/4096、user `anthropic/zai.glm-5`/1024、judge GLM-5/1024/low，并注明以 `experiments/m2-4-b4/frozen.json` 为准；`docs/TASKS.md:201` 已同步（`6a2fcd2`）；摘要同口径。
- **53-2 已关**：§9 只收口「机制可行（可行性 GO）」；M0-2 最终 GO/NO-GO 移到 G2、由用户确认；`docs/PLAN_CHANGES.md:334` PC-024 已记原时点、变更理由与影响（状态 DRAFT，随立项报批）。
- **53-3 部分关**：M3-4 产出 C1、M3-5 必须用 C1、G3 加 C1 parity 复跑、顺序改为 M3-2/3 后并行推进——闭环；但 **C0 仍无定义**（见下 R1）。
- **53-4 已关**：§3.1 列全 task sha/num_trials/seed/max_steps/max_errors/user prompt sha/judge 四要素/模块选项与 sha/pricing/汇率/addendum/reward+NL/workers；写明 B4 复用 150 格不重跑、C 用相同 (task,trial)、C 组报 judge 重试率并按同一判据处理。
- **53-5~53-10 已关**：M3-0a/0b 拆分（PM/Dev 各一）、九维 $2.0 并给实测依据（$1.3–1.6）、M3-3 明确复用 `m2-5-b4-rollout` trial0 只新增 C 侧、M3-5 改「初始 DB sha == frozen / 终态 == trace db_snapshot」、G3 签署人写为「Reviewer 0 BLOCKER + 用户批预算」、负向测试 ⑤ 降为单测/静态断言。

**剩余 3 MINOR（不挡报批，建议 v0.3 一并改）**

- **R1（C0 定义仍缺）**：`M3-3` 写「C0 侧 5 格」、`M3-4` 写「C0→C1」，但全文没有定义 C0 是哪个实现、由谁写、frozen 记什么。建议加一句：「C0 = DSH loop + τ² 侧七模块（最小适配，不改判定语义）；frozen 记 group=C0、enabled_modules、DSH 版本与 commit」。否则执行时无从判断 C0 是否合规。
- **R2（M3-3 cap 与预算表矛盾）**：任务表 M3-3 写 `≤$1.0`，§5 预算表写「等价 + C1 parity $2.00」，M3-4 又写 parity「计入 M3-3 cap」。按 $1.0 执行时，5 格等价后就没有余额做 parity，G3 会卡死。建议任务表 M3-3 改为 `≤$2.0`。
- **R3（parity「逐字段相等」范围不清）**：C1 vs B4 是两次采样，DB 与对话不可能逐字节相等。应限定为「同一合成对话下 `policy_guard` 的 `status`、`violations` 顺序、`kept_call_ids`、`fallback_text`、trace event 逐字段相等」，与 DESIGN §9.1.3 第 2 条一致。

预算算术复核：1 + 2 + 27 + 2 + 3 = **$35.00**；$27 = 150 × $0.18，$2 九维有实测依据，储备 9%，分项不挪用与 smoke 后重报口径正确。

## 复核 59：M3 G2 证据（M3-2 smoke + M3-3 C0 重跑 + 三级判定 + 预算）（2026-11-28，run `20261128T092235Z-m3-3-c0-rerun`，提交 `af9cb4d`/`0d6de71`/`8019929`；详情见 `docs/reviews/M3-1-Reviewer.md` §十）

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR — G2 PASS，可进 G3；M0-2 建议按「方案 A 成立、CLOSED」交用户确认。**

- smoke 五判据证据齐全，$0.1200 逐 token 对账相等（阻塞期 $0.0771 + 修复后 $0.0429）。
- C0 重跑 5/5 user_stop、guard 0 触发、合计 $0.64328、均值 $0.1287/cell（agent-only）≤$0.16、cache_read 最低 86.21% ≥60%，全部独立复算相等。
- 三级判定独立核验（不止看报告）：级1 我从 5 个 DSH session 存档重建工具对、strict 重放，5/5 终态 DB sha == B4 trial0（三方一致：我的重放 / recompute_db_sha.py / 官方 db_check）；级2 reward 5/5==B4（参考源 m2-5-b4-rollout 独立确认）；级3 写台账 1/1/1/2/1 == B4。
- `db_sha256` 缺口定案：原驱动 `set_state(message_history=…)` 漏传前两个位置参数（environment.py:293）→ TypeError；`0d6de71` 已修并零成本重算，不污染级1 证据；原错误保留可追溯。
- G2 账 $2.7495（smoke 0.12 + 事故 1.9812 + 修法 0.005 + 重跑 0.6433），$3.0+例外 9 $1.5 口径内；事故与重跑分开记账；task 0/2/3/4/5 ⊂ Dev30，∩Test=∩Holdout=∅。
- MINOR：G2-1 rerun.json 正常格 `write_count`/`route_source` 为 null（承诺字段未填，级3 实靠存档计数）；G2-2 $/cell 口径未注明 agent-only（全含 $0.1348 仍过闸）；G2-3 recompute_db_sha.py 依赖 mtime 排序假设，C1 须落 session↔task 映射。三条随 C1 处理，不阻塞。

## 复核 60：M3 G3 C1 中性 core（可移植性 + parity）（2026-11-28，Dev commit `a26b958`；详情见 `docs/reviews/M3-1-Reviewer.md` §十一）

**结论：0 BLOCKER / 1 MAJOR / 2 MINOR — 核心判定语义与可移植性通过；C1-1（guard→self_check 适配器顺序）修掉并补单测后放行付费 parity（≤$2）。**

- 可移植性 ✓：源码 0 tau2 import（代码行级）；我独立 AST 扫描无隐藏依赖；meta_path 拦截 tau2 后 dsh_core 可正常导入使用（DshRuntime/build_tool_call_requests 就位，零泄漏）。
- 语义等价 ✓：常量 9 组逐一相等；我独立差分 fuzz——B4 随机对话 200 组 + 跨组 B1–B4×60 + strict 七意图 + frozen round-trip + self_check 生命周期七步 + SystemMessage 回环防护，**全部 0 漂移**（共 460+ 组对照）。
- 工具请求构造 ✓：`_context` 注入/不覆盖/env 不注入/不变异输入，四边界独立断言通过，与 §9.2 bridge 冲突即拒一致。
- 开关矩阵 ✓：B1–B4 enabled 与 groups.yaml 逐组一致；group_options（B3 pg.enforce、B4 pg+sc enforce/max_feedback=2）round-trip 后逐模块相等；与 B4 frozen agent_features 同源。
- 测试 277 passed 独立复跑一致；15 条真断言；范围干净（仅 dsh_core.py/tests/DESIGN §9.3，frozen/experiments/features.py 零改动）。
- **MAJOR C1-1**：guard→self_check 顺序契约缺口。τ² 侧 FeatureRuntime.post 先 guard（直接改 assistant）后 self_check（features.py:718-723 → :757）；C1 侧 guard 不改输入、self_check 看到原始调用。混合批次探针（写+读、claim、未确认）：τ² 报 claim_without_receipt + feedback_sent=True，C1 报 pass —— 事件真实分歧。parity 6 项含 policy_guard 与 self_check 事件，C 组出 guard 拦截轮必然 FAIL。修法：驱动在 core.post 前按 kept_call_ids/fallback_text 写回（与 τ² 同序），或 dsh_core.post 内部先应用 guard 决定；补「guard 拦截后 self_check 事件逐字段相等」单测。**未钉住不得放付费 parity。**
- MINOR C1-2：DESIGN.md:832 等价表 `groups_for_core()` 不存在（正文 load_feature_config 正确），笔误。MINOR C1-3：test_event_fields_match_tau2 未比对 violations/enforced（被 guard 单测覆盖，建议补齐防回归）。

## 复核 61：M3 G3 C1-1 修复（guard→self_check 顺序契约）（2026-11-28，Dev commit `50bf8d1`；详情见 `docs/reviews/M3-1-Reviewer.md` §十二）

**结论：0 BLOCKER / 0 MAJOR / 0 MINOR — C1-1 确认关闭，放行付费 parity（≤$2）。**

- 顺序契约 ✓（dsh_core.py:652-703）：`DshRuntime.post` 在 policy_guard 判定后、self_check 之前，把 guard 决定应用到本地视图副本 `effective`（按 kept_call_ids 过滤 tool_calls、全拦时 content=fallback_text）；仅当 enforced 且确有拦截（kept 数 < 原数 或 fallback 非空）才重建副本。输入 `MessageView` frozen 不变异（8 场景探针逐一验证）；驱动写回仍按 `event["policy_guard"]` 的 kept_call_ids/fallback_text。与 τ² `FeatureRuntime.post`（features.py:718-723 先 guard 后 self_check）同序同输入。
- 修复前分歧点消失 ✓：混合批次（写+读、claim、未确认）——τ² 报 warn + claim_without_receipt + feedback_sent=True，C1 修复后同样报 warn + feedback_sent=True（修复前 C1 误报 pass）。
- 我独立重跑全部场景（8 项定向 + 100 组随机 fuzz，全部以 τ² `FeatureRuntime.post` 为 oracle 逐字段比对）：混合批次、全拦+claim、全拦+金额、已确认+已认证写、非 enforce guard（τ² 不原地清理、C1 kept=全部 ids+fallback None）、guard pass 只读、transfer 需 auth 但免确认（REQUIRE_CONFIRM 排除生效）、无工具纯文本——共享字段全等；guard 无违规/未 enforce 时 extras 语义正确（kept_call_ids=全部、fallback None）；τ² 原地清理结果（kept ids + content）与 C1 kept_call_ids/fallback_text 语义一致。**0 不符**。self_check 反馈生命周期（warn→feedback×2→released）两侧同步。
- 测试质量 ✓：`test_post_guard_then_self_check_matches_tau2` 真以 τ² FeatureRuntime.post 为 oracle 逐字段断言（含修复前分歧点、输入不变异）；`test_guard_blocked_then_self_check_event_fields` 全拦场景 guard 事件三共享字段 + kept_call_ids=[] + fallback_text==_GUARD_BLOCKED_MESSAGE 逐项断言（C1-3 补全）。独立复跑 `pytest -q -o addopts=''` → **279 passed**（2 warnings）。
- 范围 ✓：`git show --stat 50bf8d1` 仅 dsh_core.py(+31)/test_dsh_core.py(+92)/DESIGN.md(+6)；frozen/experiments/features.py 零改动（a26b958→50bf8d1 无 B4 frozen 与 features.py 变更）。C1-2 已修（DESIGN.md 等价表 `groups_for_core()` → `load_feature_config`），§9.3 新增顺序契约段与 279 计数一致。
- 新引入差异：无（非 enforce / guard pass / 反向影响均核过）。

## 复核 62：M3 G3 C1 parity 5 格（2026-11-28，Evaluator 提交 `3bd7ccf`；详情见 `docs/reviews/M3-1-Reviewer.md` §十三）

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR — C1 parity 成立，放行 C 组（≤$27）。**

- 硬 4 项独立重验 ✓（零付费）：7 个 DSH session 存档严格重放（set_state strict + db_canonical_sha256），5 个有效格终态 DB sha 逐格 == B4 trial0（8ac5a375/307220ab/643e865d/8bf79db2/a6cc4626…）；写台账 exchange×1/return×1/modify×1/modify×2/return×1 == B4；tool 错误全 0；reward 1.0 == B4。driver log 的 `hard=EQUAL` 为真。
- 软差异口径可接受 ✓：逐轮序列不等是 τ² orchestrator（每轮一次生成）与 DSH agentic-loop（单次调用内多步）的结构性轮粒度差异，非行为分歧；语义集合级两侧 pg 全 pass、violations 0、7 模块恒定、零拦截。**建议 C 组判据 4/5 固化为语义集合级**（status 集合+violations 总数+kept/fallback 触发次数相等；序列长度差如实记录不判等）。
- 工具调用序列不逐名相等（非判据）：task5 逐名相等；task0 C1 多 get_user_details；task2/3/4 近似重排、task2 多 calculate——全为读操作差异，不影响终态；C 组报告须如实记录。
- 账目 ✓：记录口径 $0.9178 = 5 格逐项和（$0.161235+0.191007+0.194530+0.203591+0.167425）✓；作废 $0.6695（flip_roles×2/ToolCall id/502 各格 session 身份已核）单列 ✓；总实花 $1.5873 ≤ $2.0 ✓；task5 agent cost tokens 复算 $0.1674249 ✓、cache 92.88% ✓；$/cell $0.1836 vs C0 +42.6% 预警合理（DSH 结构性成本上移）。
- 隔离 ✓：5 格 ⊂ dev30，∩Test=∩Holdout=∅；B4 未重跑（dsh_core 50bf8d1→cd7d9f1 零改动，3bd7ccf 仅实验产物）；执行 HEAD cd7d9f1 与报告一致。
- MINOR：M62-1 run1 4 格全量 JSON 缺失（仅 driver log+session 重放可证），C 组驱动须逐格落盘；M62-2 b4_trial0_messages.json 28 消息 vs 13 事件两口径未区分；M62-3 user usage tokens 未存档致 user_cost 不可复算。
- **放行意见：C 组（150 格 Test50）可开跑**；建议采纳软差异语义集合级判据 + 驱动逐格落盘两条改法（零成本）。

## 复核 63：M3-5 R24 跨进程状态丢失修复（2026-11-28，Dev 提交 `096ed29`；详情见 `docs/reviews/M3-1-Reviewer.md` §十四）

**结论：0 BLOCKER / 0 MAJOR / 3 MINOR — 修复成立；双前缀归一化口径认可。放行 C0 5 条门禁与 C 组 150 格，附一条硬前提。**

- 7 检查点全部独立验证（零付费）：①无 TOCTOU——`env_for` 锁内回灌/fresh、mutating 成功后锁内落盘；实测两进程交替写读 DB 单调前进（A 写→B 读见→B 写→A' 读见，state_seq 1→2），只读不落盘。②原子写 tmp+fsync+rename；sha 校验 fail-closed 独立复现（篡改→`BridgeStateError: 状态文件 sha 校验失败`，绝不静默 fresh）。③flock 同键串行、0.3s 超时报错、不同键不互斥、kill 后锁立即释放（子进程持锁 kill 实测）。④`RETAIL_MCP_STATE_DIR` 按 run_id 隔离 + 每格 `reset_task_state` 已在 driver 落实（run_group.py:140-144）；env 经 DSH scrubbedParentEnv（仅剔 KEY/PASSWORD/SECRET/TOKEN/DSH_*，`RETAIL_MCP_*` 存活）传到 bridge 子进程，路由链闭合。⑤`_safe_key_component` 拒 `..`/`../evil`/`a/b`/`a\b`/`C:evil`/空格 6/6。⑥16 工具契约/frozen 零改动，**285 passed 独立复跑**。⑦state_sha256/state_seq 审计字段进 ExecutedCall.record()。
- **双前缀归一化口径：认可。** bridge wire 单前缀与 τ² `environment.py:488` 同构；DSH 客户端对 isError 再包一层（session-80fdf3ea 实测）；τ² strict `compare_tool_responses`（environment.py:404-415）逐字比较，不剥必 ValueError。规则（仅 error 结果、仅双前缀剥一层、剥后仍须 Error: 开头、raw 保留）独立复验 5/5；归一化是把 C 轨迹恢复到 τ² 原生形状，**不破坏与 B4/A 可比性**，raw 全留可审计。
- MINOR：R63-1 rename 后未 fsync 父目录（fail-closed 兜底）；R63-2 cell JSON 未导出 bridge trace_records（三级判定用 session 存档重放口径即可）；R63-3 **开跑硬前提——新批前必须清空/隔离 cells/ 的 21 个作废格**（断点续跑 glob 会把作废格当已完成跳过 + 成本预载虚占 $4.2866 cap；VOID_NOTE 已声明但代码不强制），另建议 run_cell 内显式设 `RETAIL_MCP_TASK`（当前依赖跑批 shell 外层环境，全格 fail-fast 风险）。
- **放行意见：C0 5 条（≤$1.5）可跑**；通过后 C 组 150 格（≤$30）放行。前提：作废格隔离 + 两进程连续性零成本测试通过。

## 复核 64：M3-5 C0 门禁证据 + GATE_REPORT 账目（2026-11-28，Evaluator 提交 `f2dac47`/`f93b36b`/`f0943b2`；详情见 `docs/reviews/M3-1-Reviewer.md` §十五）

**结论：0 BLOCKER / 1 MAJOR / 2 MINOR — 门禁技术与等价证据成立，C 组 150 格维持放行；账目数字须按正确口径修正后再上报。**

- 5 过格 ✓（独立重验）：gate-20261128/cells/ 5 格 reward 1.0、term user_stop、0 工具错误/0 5xx/0 归一化；db sha 逐条 == B4 trial0；写台账 1/1/1/2/1 == B4。第 2 批 3 补跑格会话首请求独立解压核验：session-da712d6f/deceacd4/d11b3eae 首条 request/header 均 16 个 mcp__retail__* / 42 工具。
- 第 1 批 3 败格 infra 定性 ✓（独立实证）：session-e351d738/8847140a 全部 header (retail 0, total 23)，e351d738 tool/call 仅 bash×7；9e2dcc39 迟到挂载（前 3 header 0 retail，第 4 起 16）。attach 失败=infra 成立。
- f93b36b ✓：LITELLM_LOCAL_MODEL_COST_MAP 只改 litellm 价格表加载（独立复测 9.97s→2.51s），自建 cost 台账（guard.py:59-66）不受影响；逐格 preflight 在付费前、断言 16 工具否则 0 成本 abort；f0943b2 落实硬停 $27.8/单格 $0.35/40/600/连续两格 attach 失败停批；stderr 落盘在库。
- 配对 ✓：门禁 5 格不进 C 组 150（gate-20261128/ 独立目录）；C 组独立 run_id 20261128T153849Z 从头跑 50×3，与 B4 (task,trial) 同集。
- **MAJOR 64-1（账目）**：GATE_REPORT「总 $1.6698/有效 $1.1413/败格单列 $0.5285」三处错误——第 2 批 $0.8978 已含 preload $0.3433（0/5 两过格重复计入）。正确口径：**门禁真实总 $1.32648**（0.772012+0.554468）、**有效 $0.897786**（5 过格实花）、**败格 $0.428694**（逐格 0.247769+0.110756+0.070169）；均值 $0.179557/格、投影 $26.93 不变。错误已传播 RISKS.md:92/TASKS.md:206/PROGRESS.md:872/DASHBOARD.md:22（$10.73 应为 $10.39；硬停 27.8 的推导按错账得出，结论不变但须改写）。修法：只改 GATE_REPORT + 4 docs，不动实验产物。
- MINOR：M64-2 第 1 批 3 败格 JSON 未入 void 台账、m3-5-logs 两批 log 未提交 git（`?? experiments/m3-5-logs/`）；M64-3 VOID_NOTE 内 task 8/30「保留记录非 infra」与批级作废并存，M3-7 须明确该两格不入 C 组统计。
- **放行意见：C 组 150 格维持放行**；条件：MAJOR 64-1 账目修正后上报，M64-2/M64-3 随 M3-7 处理。

## 复核 65：M3-5 C 组 150 格结项（2026-11-29，Evaluator 结批 `d971e11`；详情见 `docs/reviews/M3-5-C-GROUP-REVIEW.md`）

**结论：0 BLOCKER / 0 MAJOR / 5 MINOR — C 组 150/150 结项通过，可进 M3-6。**

- 8 项检查全部独立复算（零付费）：①150 格 50×3 无缺无重，(task,trial) == B4 reward 集合逐对相等；②guard 6 格（42:0/74:0 llm_calls 41>40，63:0/102:2/104:1/104:2 cell_cost $0.4539–0.4652>$0.45）manifest 齐全、log 时间线对上、42:0 死循环 session-c0dec239 独立实证（41 calls 仅 4 个唯一参数签名、0 写、12 次 loop-detection，非 infra）；③30:0 补跑 1.0/$0.3675 在 cells、首次 $0.3667 在 void 单列；④主口径 123/150=0.8200、敏感性 123/144=0.8542、21 真实失败格逐条 [DB,NL] 依据一致；⑤cells 和 $28.9268 == run json spent、四 run 分账自洽、补跑 4 格 $1.4890 ≤$1.6；⑥配对 diff +0.0067、12/11/27、全过 31/50 复算一致（我方 CI [−0.0800,+0.0933] vs 报告 +0.0867，均跨 0）；⑦150 格全 ⊂ Test50、0 attach/5xx/judge error、tool 错误 12/1033 双前缀归一化正确；⑧四 run c1_core_commit=50bf8d1，dsh_core 零改动，B4 frozen 未动。
- MINOR（M65-1…5，均落 M3-7 报告层）：总账两口径并存（39.51 用 $4.287 vs 39.71 用 $4.49，须统一）；误启 <$0.03 未精确核账；median $0.1716 为 n=151 含 void 格口径未注明；配对脚本未入 git（CI 上界差异无法归因）；6 guard 格 usage=None 成本为 runner 计数口径须注明。

## 复核 66：M3-7 报告（`reports/m3-7-report.md`，commits f9f91ba + 5e20cae；详情见 `docs/reviews/M3-7-Report-Review.md`）

**结论：0 BLOCKER / 0 MAJOR / 4 MINOR — 报告通过，可转 M3-8 用户验收。**

- 全部核心数字独立复算通过（零付费）：①Test50 双口径 0.8200（123/150）/0.8542（123/144）、6 guard 格、21 真实失败（10 格 B4 同 trial 同挂、11 格 C 独有、26:1/80:2/105:0/105:1 零写）逐格核对 ✓；②主比较 diff +0.0067、CI [−0.0800,+0.0933]（`experiments/m3-5/paired_bootstrap.py` 入 git，10k/seed 20261124/任务级 percentile，复跑逐字一致；且我用 cells+B4 trace 从权威源独立重建 bootstrap 得相同 CI——M65-4 关闭）、MDE ±0.0887（t 半宽复算一致）、12/11/27、全过 31 vs 33、工具错误 12/1033=1.16% vs 13/1088=1.19%（B4 trace tool_error 逐条数出）、cache 0.933 vs 0.897（两侧口径均正确：B4 input_tokens 含 cached⊂input 比 21796209/24302498=0.8969；C 事件 exclusive 用 cr/(cr+in)=0.9326，语义均为「命中占全部 prompt 的份额」，+3.6pp 可比 ✓）；③devreg46 +0.0652、CI [−0.0652,+0.1957]、MDE ±0.1454（t_{0.975,45} 复算一致）、7/4/35、B4 36×1+10×0 ✓；④九维 30/12/3/1 vs 26/15/5/0、同类 27/升 12/降 7（序 Bad<Unc<Imp<Good，55 Imp→Unc 计降档，逐条与附录 A 全等）、native×九维 2×2 两侧逐格核对（C native=1 判 Bad 1/Imp 8、native=0 判 Imp 4/Bad 2/Unc 1；B4 native=1 判 Bad 1 = task 46 ✓）、prompt_sha256 46/46、B4 $1.2395/49 调用/3 重试 ✓；27/84 失败尝试 $0.2846016 计入 $1.5762708 精确对账（retry_note+errors 块已按 5e20cae 恢复）✓；⑤成本总账逐项求和 $49.9333≈报告 ≈$49.93 ≤$50、guard 6 格 $2.6831、median $0.1709/p90 $0.3141/max $0.4652（n=150 线性插值复算一致）、误启 M65-2 session-dc6b372b 实存（7 请求）est ≈$0.18 标注合规、per-success 28.9268/123=0.2352 vs 19.1085/122=0.1566（B4 逐条数出 122 成功、$19.1085 复算精确相等）✓；⑥B4 canonical trace sha 8b9e6501…f658 == frozen ✓；⑦M0-2 CLOSED 表述与 M0-2_FINAL/TASKS 一致，R23 残余风险如实；⑧run_end 修正 n_scored=45/n_not_evaluated=1 落盘 ✓；⑨复核 65 的 M65-1/2/3/5 全部真实关闭。
- MINOR（M66-1…4，均为报告层注记，不阻塞验收）：M66-1 `experiments/m3-5/paired_vs_b4.json` C 侧 trial 标签与 cells 错位（10 任务 20/150 trial 值在任务内错位，多集不变）——报告所有统计为任务级/置换不变量（我用权威源独立重建得相同 CI），但该入 git 文件作为复现输入须修 trial 对齐或加注记；M66-2 §2 MCP 延迟 n=1172/152 sessions 的过滤口径未给出（我按 retail-only 全窗 2045 对得 p50 0.015/p95 0.196，量级一致但 n 不可复现）；M66-3 §5 M65-2 报「实测 78.0s」实际为估算口径（session 请求跨 69.2s），建议统一写「session 取证估算」；M66-4 §2 cache 表两行口径备注可再加一句「两侧 usage 字段约定不同（inclusive vs exclusive），比值均为命中份额」防误读。

## 复核 67：M3.1 G1 首轮返工成果（v1.3 报告 + manifest + verify + prototype，2026-12-03，工作树交付、HEAD aa868164；工具恢复后全部本人实跑）

**结论：有条件通过 — 0 BLOCKER / 2 MAJOR / 8 MINOR。G1 复核通过，v1.3 报告可作 G2 设计输入；两项 MAJOR 为 G2 开跑前置（30% 分母口径、配对键冻结配方），v1.4 未钉死前不得执行 30% 判定与配对统计。P1 同钟打点采集本身不依赖分母定义，可先行开工。**

执行披露（零付费；只读 + 一条 /tmp 原型复跑；git 命令加 `env -u GIT_CONFIG_*` 绕过宿主残缺注入）：

- `python3 scripts/verify_m31_rework.py` → rc=0 `RESULT PASS`（八份 sources、17 项 supplemental、5 项 delivery、17 个报告结构断言、5 个锁定值×报告/VALIDATION 双引用、冻结集 diff 全 PASS）。
- SHA 独立复算：八份 sources snapshot blob（`git show 33bf9dc:<path> | shasum -a 256`）8/8 逐位一致；13 份 supplemental snapshot blob（8 份@33bf9dc + REPRODUCE@0493edb + devreg46@00efc36 + A-002@184364b + B4@c4947f3 + cells@0493edb）逐位一致；3 份 working-tree 草案（PUBLIC_MATERIALS/PUBLIC_TRACE_SCHEMA/check_public_trace）与 5 份 delivery（69c3b648…/64d40002…/c78da051…/c865a5f1…/582feae9…）与 manifest 一致。
- `git cat-file -e 9e429e5` → rc=128「Not a valid object name」：本地不存在，与 manifest `verified_locally:false` 诚实一致；`git diff --quiet 33bf9dc -- data/splits/retail50 data/splits/official40` → unchanged。
- pytest `.venv/bin/python -m pytest -q -o addopts='' tests/test_trace_v2.py tests/test_dsh_core.py tests/test_mcp_bridge.py` → **62 passed, 1 warning**（7.72s）复现。
- 原型 `.venv/bin/python scripts/m31_reuse_prototype.py --out /tmp/…` → rc=0、zero_cost/model_calls=0；锁定 `reuse_results.json` sha 复验仍 `582feae9…` 未被触碰；拒绝覆盖实测 `--out experiments/m31-rework/reuse_results.json` → **rc=1** `refusing to overwrite locked reuse_results.json`（VALIDATION §2 期望行为成立，目录无新文件）。本人复跑值：node p50 0.090、init p50 3.949、tools p50 3.969、reuse_total 4.023、reuse_p50 0.0205——与锁定值（1.055/4.669/4.693/6.674/0.0210）差异大，锁定 JSON 为单次样本（见 M67-6）。
- devreg46 交集独立闭环：∩test50=0、∩holdout18=0、devreg46==dev30∪reg16（30+16=46）✓。
- 行号锚点 20 处逐一命中：dsh_core.py:469/517/579/643、features.py:820/855/861（FeatureRuntime.prepare/select_tools/post）、server.py:144/155/177/365/403/430、trace_v2.py:138/181/209/247/277/309/335 全部逐行精确；引用测试 14 个实存（test_dsh_core.py:138/154/185/240/367、test_mcp_bridge.py:660/683/698/715/731/747、test_trace_v2.py:143/190/203/228）；`test_state_*` 共 6 条（含 seq_and_audit_fields:747）✓。
- 算术复算：121.0=71.1+30.5+19.4 ✓、19.4=12.5+6.1+0.4+0.4 ✓、121.0−54.8=66.2 ✓、29.6+30.5+6.2=66.3 ✓、30.5/121.0=25.2% ✓、36.3s 与 5.8s ✓；3.24s(p50)/3.58s(mean)/8.51 次/30.5s 与本人 latency_review.md（1f1b794）账本一致。

重点审项结论：

- **§3.2 边界矛盾：处理正确。** v1.1「8.51×7.85=66.8 证明区间重叠」的错误推理已撤回（v1.3 §3.2:195「不能据此证明」+ verify 机器断言）；4.668690 与 latency review 3.24s per-invocation 不同边界不得相加 ✓；30.5s 未归 bridge ✓。残留见 M67-1。
- **§3.4 30% 算术：全部正确。** 25.2%/36.3s/差 5.8s 复算一致；「30% 未证明、属目标冲突」如实声明。分母缺口见 M67-A1。
- **§2.4 五类干预：无误标为已完成。** 明确「待确认接口草案，不是已完成口径」（:146）；I1–I4 调用点行号与现有 parity 测试实存；I5 expected-state 明确「本版新增设计、供审查后实施」（:156），五个新测试名是设计目标而非既有事实，报告未声称已实现。引用不精确见 M67-2。
- **§6 注入矩阵：可落地。** LLM 上限语义与代码一致（guard.py:91-98 仅 type=status 且含 usage 的事件计 llm_calls，工具调用不计，§6 首行「不是工具调用数」正确）；墙钟/成本是构造参数（run_group.py:201-202 传参覆盖，测试可用小阈值注入）；批量断点续跑预载 run_group.py:536-545 可测；跨 trial 隔离 test_state_trial_isolation 既有；预期丢失/损坏/锁竞争对应 §2.4 五个新测试，单元级可测；attach 失败 preflight 实存（guard.py:172）。字面值与注入途径缺口见 M67-3/4。

**MAJOR（G2 开跑前置，v1.4 处理）**：

- **M67-A1（30% 分母未钉死）**：§3.4:221/§5.2:247「C 基线 T_total」未定义是历史付费账本 121.0s/格（含真实 LLM 71.1s）还是「同一受控 harness、同一假模型、不带复用的 baseline run」的 T_total。若取 121.0s 与零付费假模型 candidate 比较，LLM 延迟差主导、判定不可执行。v1.4 必须钉死为后者，并与 §5.1「46/46 全等」同口径。
- **M67-A2（配对键两个分量算不出）**：devreg46.json 仅 task_ids 清单（实读确认），逐条 (task,trial) 的 input_sha256 计算配方（哈希哪些字节：任务输入+DB 初态+seed？）与冻结文件不存在；model_config_sha 是否含 C1 core 50bf8d1/prompt 版本/effort 未写。§5.2:246 四元组配对键有两个字段无法落地。G2 前须补配方+冻结清单入 manifest。

**MINOR**：

- M67-1：§11.1:322 残留 v1.2 旧值「本机 7.85s」（v1.1:146/v1.2:164 的 bridge 冷启动 7.8493s），v1.3 §3.2 已改 4.668690，读者在 v1.3 正文找不到 7.85 出处；应同步为 4.668690 或注明历史值。
- M67-2：§2.4 I1 测试名写 `test_core_prepare_output_matches_tau2`，实际为 `test_core_prepare_output_matches_tau2_runtime`（tests/test_dsh_core.py:138）。
- M67-3：§6 断言字面值与代码不符：实际触闸 reason 为 `llm_calls_exceeded`/`wall_clock_exceeded`/`cell_cost_exceeded`（guard.py:105/108/111），参数名 `max_llm_calls`（:73）；报告写 `guard.reason=="max_calls"`，`BUDGET_EXCEEDED` 未区分 cell 层（cell_cost_exceeded）与 batch 层。实施以代码为准，验收口径应写对。
- M67-4：§6 成本行未写假 usage 注入途径：guard 仅在 ev.type=="status" 且含 usage 时计费（guard.py:95-97，K3 价 configs/pricing.yaml $3/$15/cache 0.30/3.75 per 1M）；报告未写假 usage 如何挂到 DSH status 事件、测试中价格表取值来源。
- M67-5：reuse 段 p50 只能从 6 位舍入 seconds 复算到 0.021048 vs 锁定 0.021047（1e-6 差）；fresh 段存 raw rows、reuse 段未存，建议补。
- M67-6：reuse_total=6.674478 为 n=1 单次测量，§3.2 表未标注「不作分布统计量」；本人复跑 4.023396（−40%），node p50 1.055→0.090 波动更大——锁定 JSON 仅是单次样本，G2 不得以其作比较基线。
- M67-7：原型脚本硬编码本机绝对路径（kare_harness node/dsh bin）与 `TASK='3:0'`，跨机/公开复跑不可移植；报告与 VALIDATION 未声明该限制。
- M67-8：§2.1 引用 run_group.py:311-317「每 step Popen」，实际 Popen 语句在 :320（311-317 为 cmd/env 构造）；偏差 3 行、语义无误。

三方对照：本人独立得出的两项 MAJOR 与 Evaluator 终判一致（分母钉死、input_sha256/model_config_sha 冻结配方），无未解释矛盾；Evaluator MINOR 中「devreg46 交集独立复核」本轮已由我实测闭环（∩Test50=0、∩Holdout18=0）。

**放行意见：G1 通过。** P1 同钟打点（Dev）可开工；G2 的 30% 判定与配对统计须待 v1.4 钉死 M67-A1/A2 后执行；8 条 MINOR 随 v1.4/后续任务消化，不阻塞。

## 复核 68：M3.1 G1 v1.4 终判（2026-12-03，v1.4 报告 sha `35953e20…`、manifest `e4203f99…`，工作树 HEAD `39fa231`；全部本人实跑）

**结论：G1 通过 — 0 BLOCKER / 0 MAJOR / 10 MINOR。复核 67 的两项 MAJOR（M67-A1 分母、M67-A2 配对键配方）已在 v1.4 正文落地并判关闭；G2 可按 §5.2 新口径开跑。**

过程披露（时序）：19:22 取证时撞上 v1.4 写入中间态（报告只改了头部、manifest 未同步），verify 一度 rc=1 `FAIL delivery: docs/M3.1_REWORK_REPORT.md working-tree sha256`；间隔 8s 两次复检 sha/mtime 确认文件冻结（`35953e20…`/`e4203f99…` 稳定）后复跑 **verify rc=0 `RESULT PASS`**。该 FAIL 是取证时点问题、非交付缺陷，同时证明 fail-closed 校验链在工作。

v1.4 增量核对（`diff M3.1_REWORK_REPORT_v1.3.md M3.1_REWORK_REPORT.md`，全文仅两处）：

- **M67-A1 关闭 ✓**：§5.2:251 分母 `T_base` 钉死为「同一受控 harness（同 driver、同传输栈、同 46 条固定输入、同假模型/固定响应、同 guard 阈值）、未启用任何连接/进程复用（per-step 新起进程，与 M3-5 原行为一致）的 baseline 单格总墙钟；不是 B4、不是 30.5、也不是历史 C 组付费跑的 121.0s」——五个「同」+ 排除 121.0s，与本人 M67-A1 要求逐点吻合，可执行。
- **M67-A2 关闭 ✓**：§5.2:248-250 配方完整可执行——`input_sha256`=driver `build_task_text` 逐字输出（system 注入+task 文本+本轮 user 文本）UTF-8 sha256，baseline/candidate 同一构造函数；`model_config_sha`=canonical JSON（键排序、紧凑分隔符、ensure_ascii=False；provider/model id/effort/max_tokens/temperature/假模型 id 与固定响应表 sha；不含密钥）；`paired_keys.json` 冻结清单（baseline 46 格跑完落盘 46×四元组+run_id、candidate 逐格比对、不匹配即中止、并入 manifest delivery、verify 在文件存在前不校验先留位——诚实处理，verify 脚本 sha `c78da051…` 未改与声明一致）。

重跑结果（冻结态）：verify **rc=0 RESULT PASS**（sources/supplemental/delivery/报告结构/锁定值×双引用/冻结集全 PASS）；pytest 三组 **62 passed, 1 warning**（7.13s）；八份 sources snapshot blob 复算沿用复核 67（逐位一致，且 verify 每次实跑覆盖）；`reuse_results.json` sha `582feae9…` 未动；VALIDATION/原型脚本 sha 未变（`64d40002…`/`c865a5f1…`）。

MINOR（10 条 = 复核 67 的 M67-1…8 全部未处理继续挂账 + v1.4 新增 2 条）：

- **M68-1**：§3.4:222 仍写「分母：C 基线 T_total…36.3s/格」的历史账本口径演示（25.2%/5.8s 同），未注明「演示口径、执行分母以 §5.2 钉死口径为准」——G2 执行者若只读 §3.4 有误拿 36.3s 当门槛的风险，建议加一句指向 §5.2。
- **M68-2**：`input_sha256` 不含 DB 初态/seed 的边界未写说明（口径本身自洽：DB 初态由 task_id+frozen 环境唯一决定、seed 由 §5.1 固定表经 (task,trial) 唯一决定），建议补一句「二者不单独入键、由冻结环境与固定表隐含锚定」。
- M67-1…M67-8 维持原判（§11.1:326 的 7.85s 残留确认仍在；其余见复核 67）。

与 P1 一致性：Dev `39fa231` 同钟实测（bridge 段 p50 1.28–1.31s 与 Node 段同 invocation 重叠、交集 p50 1.29s≈bridge 全长、两段不可相加）与报告 §3.2「撤回跨样本重叠推断」不矛盾——P1 恰按 §3.3 同一次 invocation 起止点规则给出同钟证据，补上了 v1.3 留白的「回灌/重叠待同钟实测」；t5 无观测点按规则记 `measured=false` 与「未测的回灌必须标未测」约束一致。

**放行意见：G1 通过，G2 可开跑。** 30% 判定按 §5.2:251 新分母执行；paired_keys.json 于 G2 baseline 46 格跑完后落盘并入 verify；10 条 MINOR 不阻塞，随 v1.5/G2 文档一并消化。

## 复核 69：M3.1 G2 — Dev P1 同钟测量裁定（2026-12-03，commit `39fa231`；全部本人实跑复算）

**结论：通过（P1 数据与结论成立，供 G2/G5 引用）— 0 BLOCKER / 0 MAJOR / 4 MINOR。**

复算明细（`experiments/m31-rework/same-clock-20261203T111849Z-m3-5-c-group.json` 10 条 invocation 逐条，numpy 线性插值百分位）：node fresh/resume、bridge fresh/resume、overlap、端到端的 mean/p50/p90/min/max 与 SAME_CLOCK.md §2 表**逐位一致**；`tests/test_m31_clock_markers.py` 4 passed 复现。

① **边界可加性：成立，且比 Dev 表述更强。** 逐条验证 [t2,t3] 10/10 完全落在 [t0,t1] 内（t2≥t0 且 t3≤t1 恒成立，t1−t3 仅 9–51ms），交集/bridge 段比值 p50=1.0000——「交集≈bridge 全长」实为**恒等**。「两段不可相加」由同一 invocation 数据支撑 ✓。样本量 n=10（fresh 5/resume 5）对机制结论足够（10/10 一致、resume≈fresh 仅差 0.03s）；收益点估计由 G2 46 条配对承担，**不需补样本**。t5 0/10 观测、null+measured=false 与「未测必须标未测」一致 ✓。

② **与 30.5s 非同边界，不可对账**：原 C 组 profile（sha 22b64db）已不存在、本 profile 无 @kare 插件栈、假模型、t1 为 driver 观测首事件。SAME_CLOCK.md §5 caveat 已写死「不得与 30.5s 直接相减或对账」✓；历史口径 30.5s（8.51×3.58）与同钟口径独立并存、不因 P1 修改。

③ **裁定数字（per-invocation，区间口径）**：
- **bridge 常驻可回收：已证实下界 1.29s**（bridge 段 p50=1.290，10 条 range 1.245–1.526；t3 紧贴 t1，证明该段是 DSH 串行等待 attach，常驻后整体消失）；**上界未测**——bridge spawn→ready（t2−t0 均值≈2.1s）与 DSH 启动并发，可回收份额取决于 DSH 自身启动时长。
- **DSH 进程常驻可回收：至多 node 段 p50 3.42s**（fresh 3.424/resume 3.452，占端到端 3.877s 的 88%）；resume 不省启动（3.45≈3.42）实测证明每次 invocation 重付启动成本。常驻后请求处理/回灌开销未测（t5 缺观测点）。
- **外推整格：禁止 ×8.51**；等 G2 46 条配对实测（v1.4 §5.2 分母 + paired_keys.json）。

④ **30% 可行性（供 G5 引用）**：历史口径 30.5 全消除=25.2%、缺 5.8s 不变（P1 不并入历史账本）。执行口径（假模型基线 T_base）：per-invocation 启动开销占端到端 88%，若 G2 确认每格 invocation 数与常驻有效性，30% **机制空间存在但未证明**，回灌段收益未测；未证明前不得宣称达成。

MINOR（4 条，文字级，随 G2 文档消化）：
- **G2-R1**：t2 语义标注不准——§1 写「bridge 子进程启动 marker」，实际 `bridge_start` 写于 `make_bridge()`（τ² import+RetailDB load）完成后、serve loop 开始处（server.py:310-326、__main__.py:56-62），即 **server ready 时刻**；spawn→ready ≈2.0–2.9s 不在 [t2,t3]、在 [t0,t1] 内。须改 §1 定义，防 G2 把 [t2,t3] 当 bridge 完整冷启动。
- **G2-R2**：t2=`min(_starts)`/t3=`max(_lists or _inits)`（run_group.py:567-568）跨 pid 配对——jsonl 显示每次 invocation spawn 两个 bridge（24: 96449 孤立 ready→1.3s 后 96452 完成三件套；44: 96501/96504、96509/96512 同型），[t2,t3] 含双 spawn 交错；成因（DSH mcp-client 行为）未查明，建议 Dev 顺手查（M4 常驻化会用到）。对不可相加结论无影响。
- **G2-R3**：JSON 内联 ns 经 float 编码 ≤~100ns 损失（jsonl `…787292000` vs JSON `…787291904`），秒级无影响；t7 为 driver 读完事件后打点、边界略宽，caveat 未提及。
- **G2-R4**：§3「bridge 常驻至多省 ≈1.29s」把已证实**下界**写成上界（真实上界可能含并发 spawn 段，未测）；建议改「已证实下界 1.29s、上界未测」。

marker 误删判定：3/5/31 的 jsonl 缺失，但 JSON invocations 内联 t2/t3 10/10 齐全；24/44 两份 jsonl 与内联值交叉验证一致（含 min/max 取法），**证据不缺失成立** ✓。工程面：flag 默认关（run_group.py:92）、bridge 侧 env 未设零行为、marker 写失败不抛错、`_inv_offset` 增量读取防跨 invocation 混淆 ✓，正式 150 格路径打点代码全在 flag 分支内不受影响。

**放行意见：P1 通过，G2 按此口径推进。** 不需补样本；t5 继续标未测；R1/R4 由 Dev 小修 SAME_CLOCK.md 文字，R2 查双 spawn 成因（不阻塞）。

## 复核 70：M3.1 G4 — 常驻 bridge 原型 + expected-state + 46 条配对（2026-12-04，commits `a417992`+`514c822`；全部本人实跑复算）

**结论：通过（G4 五项验收点全部成立）— 0 BLOCKER / 0 MAJOR / 5 MINOR。**

逐项复核：

1. **R24 语义保持 ✓**（server.py `a417992` diff 逐行审）：per-(task,trial) 落盘（`_persist_state`）、fail-closed sha（`_load_persisted_state`）、flock（`_state_lock`）、`reset_task_state` 原逻辑全部保留；expected-state 状态机（`BridgeStateMissing`/`_read_marker`/`_write_marker`/`write_fresh_marker`）为**纯增量**——`expected_state: bool = False` 默认关，`env_for` 的 else 分支与原代码逐字一致，marker 读写全部 gated；`test_expected_state_off_keeps_legacy_behavior`（:122-129）断言默认关时**无 marker 工件**。dsh_core.py 最后修改仍为 `50bf8d1`（C1 core 零改动）✓。
2. **feature-flag 默认关 ✓**：`M31_PAIR46 = "--m31-pair46" in sys.argv`（run_group.py:106）显式开关；两臂只切传输层（baseline stdio profile vs candidate streamable-http `url: process.env.M31_MCP_URL`，:245/:454-455）；两臂均经 `RETAIL_MCP_EXPECTED_STATE=1`（:1063）开状态机（__main__.py:54-55 stdio/sidecar 同一 env 门）。
3. **双 spawn sibling 消失 ✓**：candidate 臂 marker 单文件 `20261204T024024Z-…-sidecar.jsonl`：`bridge_start`×1、单 pid、`http_request`×460 = 138 `initialize_ok` + 138 `tools_list_ok` + 184 discover 探针（460−276=184 自洽）——整 run 46 格×92 invocation 零进程 spawn；P1 的 sibling 双 spawn 在常驻 HTTP 下消失成立（era 协商变 in-place 请求）。
4. **故障注入 8 类 ✓**（自跑 `tests/test_m31_expected_state.py` 等五组 **81 passed** 复现）：断言真实——llm_calls 41>40 触 `llm_calls_exceeded` 不可恢复（:147-151）、墙钟/成本构造参数注入、batch cap `can_start_next` False+`budget_exceeded_record`（:189-191）、跨 trial db_sha 不等+state 分文件（:204-209）、**expected 缺失子进程 rc≠0 且 "expected" in stderr**（:228-231）、损坏 fail-closed、锁竞争两进程串行（:248+）。口径差 Dev 已自披露（§6 表 max_calls vs 实际名，见 M67-3 挂账）。
5. **46/46 全等 ✓（独立全量复算，非抽验）**：按 task_id 配对两臂 46 格六字段——`result`（含 reward 0.0/reward_basis）、`db_sha256`、`input_sha256`、`task_text_sha256`（逐 step 列表）、`model_config_sha`、`termination`——**全部 46/46 相等、不等项=无**；baseline 格 input_sha256 与 `paired_keys.json` 声明值 46/46 一致；两臂 model_config_sha 相等（`9ce07f55…`）；candidate 起跑前静态核验代码落实（n==46、model_config_sha 不符即中止，run_group.py:1083-1085）。「假模型 task_text 全同」披露诚实（input_sha 唯一值为真实结果，配对键含 task_id 仍逐格对位）；reward 为 ENV-only eval（result.reward=0.0，LLM-free judge 豁免），只证明传输层等价——报告已如实声明不证明真实语义。
6. **冷启动对照 ✓（独立复算，n=92/臂）**：e2e p50 **4.007→1.047s（-73.9%≈-74%）**、p90 4.359→1.097s；node 3.550→0.923s、bridge 1.324→0.031s——与 G4_RESIDENT.md §5 表逐位吻合；边界声明诚实（假模型受控口径=§5.2 钉死分母，**不构成 30% 达成宣称**，G5 统计另行预注册跑）。
7. **paired_keys.json ✓**：n=46、schema `m31-paired-keys-v1`、run_id/created_at/配方字段齐全并入交付。

MINOR（5 条，均不阻塞）：

- **G4-R1**：`input_sha256` 实现配方为 `sha256(canonical_json({n_steps, texts:[build_task_text 逐字输出]}))`，与报告 §5.2 字面「对输入文本按 UTF-8 字节做 sha256」有 JSON 包装层口径差；`paired_keys.json` 的 recipe 字段诚实记录了实现口径——建议 §5.2/G5 文档加注，防按 §5.2 字面复算对不上。
- **G4-R2**：`http_server.py` 用 ThreadingHTTPServer + 共享 `bridge.env_context` 做 per-request 路由（:35），并发请求下有「最后写者生效」竞态窗口；当前 46 格串行 driver 无碍；M4 常驻化若支持多 task 并发必须改为 per-request 上下文传递。`/admin/reset` 无鉴权（127.0.0.1 绑定缓解）。
- **G4-R3**：`reset_task_state`（expected_state 模式）重建 fresh marker 时 run_id 传空串（server.py diff 末段），marker 丢失 run 归属；不影响状态机正确性。
- **G4-R4**：guard 触闸名口径差（§6 表 `max_calls` vs 实际 `llm_calls_exceeded`/`wall_clock_exceeded`/`cell_cost_exceeded`）——复核 67 M67-3 同源挂账，Dev 已自披露。
- **G4-R5**：`clock-markers/` 残留 3 份调试期 sidecar jsonl（023554/023722/023955）与正式 run（024024）并存；`pair46/candidate/` 混入 sidecar.log。正式数据取 024024 无误，公开/归档时建议注明或清理，防误读。

**放行意见：G4 通过。** R24 语义未被常驻破坏、expected-state fail-closed 有子进程级证据、8 类注入全绿、46/46 配对全等有全量复算支撑；5 条 MINOR 随 G5 文档与归档一并处理。G5 统计判定按 §5.2 预注册口径另行跑，本复核不构成 30% 达成的宣称依据。

## 复核 71：M3.1 G5 — 证据报告与 30% 判定终判（2026-12-04，报告 `reports/m3.1-report.md`@`a77cdfa`；全部本人实跑复算）

**结论：通过（G5 报告可交用户验收）— 0 BLOCKER / 0 MAJOR / 3 MINOR。**

**① 30% 判定独立复算（numpy 交叉实现，非采信）**：

| 量 | Evaluator 报告值 | 本人独立复算 | 判定 |
|---|---|---|---|
| 点估计 mean(r_i) | 0.7688623 | 0.7688623284（从两臂格 JSON `wall_s` 原始重算） | **逐位一致**；46 格 per-cell r_i 最大差 0.00e+00 |
| r_i 范围 | 0.660–0.823 全正 | [0.6598, 0.8226] 全正 | ✓ |
| aux 总量比 | 0.7698 | 0.769809 | ✓ |
| CI95（自实现 PCG64, seed 20261124） | [0.7616, 0.7752] | numpy 独立 bootstrap（10k/percentile）同 seed → **[0.761790, 0.775127]** | 两种采样器相差 <2.4e-4，互证 |
| seed 敏感性（±1） | — | seed 20261123 → [0.761533, 0.774945]；seed 20261125 → [0.761602, 0.775051] | **判定全 PASS 不翻转** |
| residual gap | baseline 1.442s/格（15.1%）→ candidate 0.069s/格（3.1%） | 1.442s（15.1%，min/p50/max 1.267/1.414/2.527）→ 0.069s（3.1%，0.027/0.070/0.125），46 格全正 | **逐位吻合**；「逐条解释」分支（driver 步间 reset/回收/记账）成立，无负值无不可解释格 |
| mean wall | 9.548→2.198s（−77.0%） | 9.548→2.198 | ✓ |
| reward 披露 | 4 格 1.0 + 42 格 0.0 | task 12/24/57/67 两臂 reward==1.0 一致，余 42 格 0.0 | ✓ 披露诚实 |

判定门槛 `point>=0.30 and CI_lower>0` 双满足，PASS 成立；预注册（`stats_plan.py`@`fd07dfe`，判定前入库）与 gate 字面一致。

**② 边界声明核查 ✓**：报告 §2 三条边界在位——「假模型受控 harness 传输层常驻化的单格墙钟降幅、不外推真实模型」；「30.5/121=25.2% 属真实模型账本，两条账不可混」；「改 step/prompt 属 C1（50bf8d1）语义变更须单独立项（C' 组，不并入 C vs B4）」。红线 1（不写 C 优于 B4）：全文 grep 无此类表述 ✓；红线 2（30.5s 不写常驻确定收益）：两处 30.5 引用均为「不是 30.5s / 属真实账本不可混」的正确写法 ✓；T_replay/session_seeded 按未测列出（两臂 t5 全 null 不算 0）✓。

**③ 可观测性两件 ✓**：7→8 映射表逐行核（`docs/PUBLIC_TRACE_SCHEMA.md` §9）——model_call 1→2 展开、context 并入 input、tool_event 按 call/result 拆、environment→state_change（缺 initial 必须记 missing）、verification/correction→decision、evaluation refs 不可达导出即失败、**error 由导出器从 run 级错误事实显式生成（有错误无 error 事件=禁止发布）**；三条规则写死（发布前置、两级脚本双通过、GAP 随每次发布显式列出）。本人实跑 `scripts/check_trace_completeness.py` 于同一 `m2-5-b4-rollout` 样例（--from-v1）：**10 PASS / 3 GAP / 0 INCONSISTENT（rc=0）**，3 GAP 逐条对应报告 §2.3 挂账（initial 快照、零断言 N/A、correction missing）✓；负向单测+全套自跑 **85 passed**（4 负向 + 81 套件）。

**④ 四维证据完整性 ✓**：效率（判定+CI+分桶，见①）、可靠性（81 passed + 复核 70 0 BLOCKER + `f8a26b9` 真实关闭复核 70 R3：reset 带 run_id@server.py:550-555、paired_keys 入 manifest+verify RESULT PASS、reward 措辞修正）、可观测性（映射+判据，见③）、干预（五类契约 §2.4 标草案 + guard/batch/expected-state//admin-reset/feature-flag 均有测试）；无缺项、无越界声称。

MINOR（3 条，均为报告层注记，不阻塞验收）：

- **M71-1**：报告 §2 表内 e2e p50 写「4.009→1.048」，与 G4 交付及本人复算的「4.007→1.047」有 ~2ms 出入（不同计算批次/预计算字段口径）；无实质影响，建议统一为同一口径数字。
- **M71-2**：报告 §4「pytest 66 passed」为 Dev 当时子集口径；全量相关套件实跑为 85 passed（4 负向 + 81），建议注明子集范围防误读。
- **M71-3**：报告 §3 以行号引用复核 70（`docs/REVIEW.md:3031`），REVIEW.md 增长后行号漂移，建议按节名引用。

**终判：G5 通过（0 BLOCKER / 0 MAJOR / 3 MINOR），M3.1 证据报告可交用户验收。** 判定 PASS 由本人 numpy 独立复算逐位支撑、seed ±1 不翻转；本终判仅覆盖假模型受控口径的传输层常驻化结论，不构成真实模型 30% 的外推依据（与报告边界声明一致）。

## 复核 72：架构调整 A1 — Dev/Evaluator 双清单抽验（2026-12-04，`docs/M4_ARCH_GAP.md`@`1c688c5` + `docs/M4_ARCH_GAP_EVAL.md`@`80132c3`；零付费只读）

**结论：通过（抽验级）— 0 BLOCKER / 0 MAJOR / 2 MINOR。两份清单交叉一致，4 项实质对表项留 A2。**

**① file:line 锚点抽验（18 处，全部逐行命中、0 错位）**：

- 上游 `orchestrator.py`（@768f3d8）：**:293** `while not self.done:` ✓、**:156** `def initialize`（抽象声明）✓、**:337-343** `_execute_tool_calls`（:339 `get_response` 直调、:340-342 num_errors）✓、**:765** `step_count >= max_steps` ✓；`llm_agent.py:44` `class LLMAgentState` ✓；`llm_utils.py:579` 结构化重试循环 ✓。
- retail_lab 侧：`agents/__init__.py:69/:107` `_generate_next_message` 区间 ✓、:85-91 addendum+prefix-cache 注释逐字 ✓、:105-107 事件写 raw_data ✓；`features.py:802` classes 顺序表 ✓、:182-186 配置冻结区 ✓、**七模块类 479/513/562/613/669/699/727 全部精确** ✓；`run_trace.py` 七种 record 911/964/1025/1043/1089/1128/1166 全部精确 ✓、:47 `ensure_locked` ✓、:364 budget ✓、:1936 `build_text_orchestrator`（Eval 锚点）✓；`trace.py:527` E-V3 / :562 E-V1 ✓；`trace_v2.py:433` `export_from_v1` ✓。

**② validate_trace 实测声明重跑 ✓**：`scripts/validate_trace.py` 两份产物 → `OK 4522 records, trace_sha256=8b9e6501…f658` / `OK 1383 records, trace_sha256=762e0387…d33b`，与两份 frozen.json 逐字一致——Evaluator「零付费级可复现、sha 契约实测通过、付费重跑未做未测」的声明全部复现且边界诚实。

**③ 交叉一致性**：核心结论一致——实验状态管理（无 checkpoint/轨迹分叉 runner、step 级状态锚点缺）为最大缺口 ✓；trace_v2 不在线产出、§2.3 三 GAP 在 B4 trace 同样成立（生产者侧与产物侧互补）✓；三类干预在 B4 进程内是单点 hook、比 DSH 路线简单 ✓；统计/配对/判据层直接可复用 ✓；B4 基线零付费级可复现 ✓。

**④ 实质分歧与 A2 对表项（4 项）**：
1. **expected-state 复用深度**：Dev 主张「适配：抽 rule core（~150 行）为 state_store」；Eval 列为「DSH 特有、不再需要（fresh env 天然覆盖，仅保留 fail-closed 纪律）」。可调和（checkpoint 完整性校验 vs 跨进程回灌是两回事），A2 须明确裁决 checkpoint 方案采用哪些部分。
2. **input_sha256 的 B4 侧配方**：方向一致（配对键协议迁移），具体配方（哈希哪些字节、step 序列如何进键、`build_task_text` 的 run_trace 适配）A2 定。
3. **对照主指标与墙钟口径**：Eval 提出 reward 记录 `duration_seconds` 与 G4 `wall_s` 可比性未核；Dev 未提。干预前后对照的主指标选择依赖此口径，A2 须核。
4. **采样 seed 透传**：Eval 标「未测」；轨迹分叉设计的前置问题。

MINOR（2 条）：
- **M72-1**：Dev §1「每 simulation `Orchestrator.initialize` :156 新 env」——:156 是抽象方法声明行，「新 env」的实现点在 `run_trace.py:1936` `build_text_orchestrator` / 上游 evaluate_simulation；锚点语义正确但建议 A2 版引用实现点。
- **M72-2**：Dev 文档自标「初稿」而 Eval 文档已定稿，两份产物状态不对称；A2 合并时以 Dev 修订版为准即可（流程注记）。

**放行意见：A1 通过。** 锚点质量高（18/18 命中）、双方独立核查结论交叉一致、4 项分歧均为方案设计层面的待决项而非事实错误，A2 对表处理；无需返工。

## 复核 73：架构调整 A2 — 最小补强方案复核（2026-12-04，`docs/M4_ARCH_PLAN.md`@`a8f0d30`，69 行；零付费只读）

**结论：通过（A2 转入 A3）— 0 BLOCKER / 0 MAJOR / 3 MINOR。**

**① 与 A1 一致性 ✓**：七项缺失能力逐项覆盖——干预三层（registry/装饰器/生成侧短路）对应 A1 上下文/工具结果/执行流程三项干预缺失；checkpoint manifest 对应 run 级断点续跑缺失；trace_v2 三挂点+step 锚对应可观测性三项缺失（correction 生产者、system_prompt_sha、在线产出）；fork_runner+配对协议对应实验状态管理三件套（Eval 缺件 step 锚/replay 工具/fork 入口全部有对应设计）。无超范围：未建与研究无关的通用 Harness 功能，P4 付费另立项不预设额度，τ² 环境与评估机制不动。

**② 分歧定稿 vs 复核 72 待决项 ✓（一一对应、理由成立）**：expected-state「规则形状迁、落盘机不迁」——正是复核 72 判定的「可调和」（checkpoint 完整性校验 ≠ 跨进程回灌），B4 单进程不需要状态目录；input_sha256 用消息前缀 sha——`trace_v2._history_sha`（:414）锚点实存，是 B4 侧对 build_task_text 的正确等价物；墙钟统一 duration_seconds「两臂同源」+ 口径衔接列 A3；seed 透传列 A3 待验。Eval 缺件（enhanced prompt in-trace 锚）由 P0 补 system_prompt_sha256 ✓。

**③ 语义等价保证 ✓**：三层 flag 均默认关（env 路径门，同 G4 marker 门模式）；「关=磁盘零工件」断言测试（`test_expected_state_off_keeps_legacy_behavior` 手法迁移）+ 假输入对照逐字节 diff + v2 在线与 `export_from_v1` 离线逐条 sha 对账——三层验证闭环；trace_v2 在线产出为旁路写入不改消息序列，「未启用干预时保持 B4 原语义」（用户四・节硬要求）有逐层机制支撑。工具结果干预「只替换返回 agent 的 ToolMessage、DB 不动」+「替换后 db_sha256 不变」断言，与 C 组先例（cf07）同构且进程内无双前缀问题。

**④ 可靠性风险声明诚实 ✓**：checkpoint fresh/complete 语义清楚（complete 后拒续跑防重复计费、sha fail-closed）；四大风险全部如实（逐 step 锚开销未实测且给了 >5%/step 降频方案、prefix-cache 破坏记为干预副作用不掩盖、seed 透传未测、二期 loop 子类与不改上游的张力——一期全部避开 loop 改写）；3 项待验转 A3 恰当（均为实施期才能验证的项）。

**⑤ LangGraph 结论站得住 ✓**：固定顺序 pipeline（features.py:802）无图需求、checkpoint/time-travel 自建 3–5 人日低于框架引入成本（含 loop 所有权迁移与「不改上游」硬约束的直接冲突）、Deep Agents/Pi 对表同样绑定 loop 所有权、再评估触发条件预注册（M5 多 Agent 编排）——理由链完整，与 A1 初步倾向一致。

**⑥ 阶段划分合理 ✓**：P0 2d/P1 3d/P2 2d/P3 3d=10 人日全零付费，依赖链正确（P1←P0 correction 记录、P2←P0 step 锚、P3←P1+P2、P4←全部+用户批）；验收标准全部可执行且有 G4/M3.1 先例（completeness 实跑、逐字节等价、kill -9 注入续跑全等、46 条配对复现）。

MINOR（3 条，随 A3 计划书处理）：
- **M73-1**：replay_runner（§1.1 只读重建工具，fork 前缀的前置）的阶段归属未明示——P1 表只写干预 registry、P3 依赖只写 P1+P2；建议 A3 明确归 P3 或单列。
- **M73-2**：checkpoint marker 命名 fresh/complete 与 expected-state 的 fresh/expected「形状迁移但语义重定义」（expected-state 的 fresh=未初始化，checkpoint 的 fresh=可续跑）；建议改名（如 resumable/finished）防混淆。
- **M73-3**：duration_seconds 的字段定义（是否含 judge 调用时间、单 trial 口径）未写；「两臂同源」的选用理由成立，但定义核对应并入 A3 待验第 3 项（与 token 级延迟分解衔接）的核验内容。

**放行意见：A2 通过，转 A3（计划书修订与实施计划）。** 方案与 A1 清单、复核 72 待决项全部对表闭合，语义等价与风险边界诚实，无需返工；3 条 MINOR 为 A3 层面的补充项。

## 复核 74：架构调整 A3 — 计划书 V3 + PC-026 终判（2026-12-04，PM `8b7185d`；零付费只读）

**结论：通过（交 Chief 汇总、转用户确认）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① 五条决策与七项范围对表 ✓**：V3 §2 五条决策与用户 2026-12-04 路线调整（goal Rules + Chief 落档摘要为对表基准，见 M74-1）逐条一致——①B4 主线渐进增强 ②DSH 退出主线+历史成果冻结保留（不删不覆盖）③B4 基线可复现（A-002/B4 frozen 不动）+未启用干预保持 B4 原语义（硬要求）④τ² 原生 Retail 环境与评估机制不变 ⑤LangGraph 按需引入、一期不引入（A2 理由链）+M5 再评估触发预注册；§4 七项能力与用户文件逐字一致；§3 M4/M5 定位不变如实转写。

**② 六条实施原则落点 ✓**：基线可复现（决策 3）/语义等价（决策 3 + P1「flag 关逐字节等价断言」）/一致性验证（P0 在线与离线导出 sha 对账）/确定性测试（P1 三层 ≥2 正向+≥2 负向、P2 kill 注入续跑 reward 全等、P3 46 条配对复现 G4）/不换任务工具库评估（决策 4）/零付费先行（P0–P3 全零付费，P4 付费另立项不预设额度）——全部落进决策表或验收标准。

**③ Chief 5 项任务产物齐 ✓**：GAP（`1c688c5`）/GAP_EVAL（`80132c3`）/PLAN（`a8f0d30`）/V3+PC-026（`8b7185d`）/实施计划（V3 §6 P0–P4 表：阶段/依赖/验收/预计/风险五列齐全）。

**④ 数字与引用核对 ✓**：C 82.00% vs B4 81.33%（+0.67pp）✓；CI [−8.0,+9.3] 以复核 66 验证过的 m3-7 报告终版口径为准（PC-026 写「CI 跨 0」更稳妥）✓；54.8s vs 121.0s ✓；-76.9%（0.7689、CI95 [0.7616,0.7752]）与复核 71 复算一致 ✓；30.5s/格 ✓；10 人日（P0 2+P1 3+P2 2+P3 3）✓；附件索引 4 条路径全部存在 ✓。

**⑤ 复核 73 三条 MINOR 处理验证 ✓（V3 原文在位）**：M73-1 replay_runner 归 P3（§6 P3 行「fork_runner + replay_runner（归属 P3，M73-1）」）；M73-2 marker 命名 `ckpt_pending`/`ckpt_complete`（P2 行）；M73-3 `duration_seconds` 字段定义列入 P3 待验第 1 项（§6 待验行）。

**⑥ 历史版本与流程完整性 ✓**：`8b7185d` 只 add V3 与 PLAN_CHANGES 两文件，`DEVELOPMENT_PLAN.md`/`V2`/`V2_1` diff 空、原样保留；PC-026 编号沿惯例（024/025→026）无冲突；V3 与 PC-026 状态 DRAFT、随用户确认后置 APPROVED——「方案确认前不写实现代码」流程正确。

MINOR（2 条，随用户确认处理）：
- **M74-1**：用户路线调整文件（2026-12-04）**原文未在仓库或群内落档**，V3/PC-026 对它的引用缺 repo 内锚点；本轮对表依据为 goal Rules 与 Chief 落档摘要（逐条一致、无矛盾），但按「结论全部落 docs/、不靠私有记忆」的规则，建议交用户确认时随附文件原文或要点附录。
- **M74-2**：V3 §5 摘要「注入→替换→拦截」的「拦截」为流程干预的摘要语，与 M4_ARCH_PLAN 三层正式命名（上下文 inject/replace/delete、工具结果受控替换、执行流程生成侧短路）不完全对齐；不影响理解，有歧义以 M4_ARCH_PLAN 为准。

**终判：A3 通过（0 BLOCKER），架构调整方案设计目标完成，交 Chief 汇总并转用户确认（重要方案按新机制交用户与 ChatGPT 独立审查）。**

## 复核 75：B4 增强 B0 — 五点补充修订核验（2026-12-04，Dev `9ddaa62`（M4_ARCH_PLAN 97 行）+ PM `97d3b00`（V3/PC-026）+ Chief `2742203`（用户文件归档）；零付费只读）

**结论：通过（0 BLOCKER 放行 B1）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**第 1 点 checkpoint 真实状态恢复 ✓**：四要素各有明确载体与恢复方法（§1.2 表：Agent 消息史=逐条序列化消息重建 `LLMAgentState`（llm_agent.py:44）、UserSim=UserState 序列化+对话位置、Env/DB=**完整 DB dump**+`RetailDB.model_validate` 载入、执行位置=step 索引+turn 游标）；「哈希只校验、不恢复」边界写死（§1.2 首行）；replay/ck 依赖顺序自洽（①ck 写盘不依赖 replay ②恢复=最近 ck+replay 补齐 ≤1 step ③fork 前缀用 replay 可从 ck 起点④两者独立算出同 sha 互为校验）。**对 DB dump 载体变更的独立意见：正确且必要**——sha 只能校验不能恢复，ChatGPT 第 1 点正中要害；与 flag 默认关不冲突（不开 checkpoint=磁盘零工件）；IO 风险有实测计划与缓解（超阈值隔步快照+replay 补齐，依赖顺序已支持）；trace 侧轻锚（§1.3）与 checkpoint 侧正文载体（§1.2）目的不同、互不矛盾；fail-closed（sha 不符拒载入）与防重复计费（ckpt_complete 拒续跑）保持。建议 P2 开工时先定量化体量阈值（方案已给原则）。

**第 2 点 模型替换 ✓**：§1.1 新增行（`agents/__init__.py:93` generate 调用点可插拔，registry 按 (task,trial,step[,actor]) 替换）；四类锚点**实证存在**——`DEVELOPMENT_PLAN_V2_1.md:218`「Stage 3 根因验证 | 控制变量、Oracle Context、前缀重放、工具结果替换、模型替换」与 `:397` 逐字一致；前三类映射成立（Oracle Context=上下文注入、前缀重放=replay、工具结果替换=工具层），第 4 类补齐；「假模型替换属 P0–P3 零付费、真实模型替换留 P4、P3 只验机制不验真实语义」边界写死 ✓。

**第 3 点 P0 三缺陷 ✓（代码逐项实证，自查全部属实）**：判据⑤ `check_trace_completeness.py:163` `verdict("⑤ assertion_eval↔verification 1:1", True, ...)` **硬编码 True 空引 PASS** ✓属实；判据③ `:123` `orphan_result` 已计算但 `:124` `ok = not dup_ids and not unmatched_call` **未使用孤儿 result** ✓属实；判据⑦ `:192-194` 只判 `target is None`（unresolved）、**未验记录顺序** ✓属实。修复设计（locator 1:1 对账/orphan_result 即 INCONSISTENT/`sha_index[target] < 引用者序号`）与三缺陷一一对应、各配篡改负向测试；在线/离线共有字段一致性（在线独有字段差异表显式、不算不一致）与新证据独立单测（live env 复算 vs 记录、不靠判据脚本自证）口径可执行 ✓。

**第 4 点 假模型测试矩阵 ✓**：§2 扩展表五类场景全部入验收（工具读写 P0/P1、失败注入 P1、多轮 ≥5 轮 P1、状态恢复 P2、干预前后行为对照 P1–P3 含模型替换共四类各跑 delta 断言）；46 格固定响应等价**降级为每阶段回归**、不再是唯一验收 ✓；「差异恰为干预设计效果、不多不少」的 delta 断言依托 registry 确定性与双臂产物，可执行 ✓。

**第 5 点 V3/PC-026 ✓**：V3 §1 笔误已修（「C 82.00% vs B4 81.33%」）；五点全落 §5 摘要（含状态恢复四要素、模型替换）与 §6 验收（P0 三判据+共有字段+独立验收、P1 增强矩阵、P2 四要素实测+replay 依赖+四类覆盖+ckpt_pending/ckpt_complete、P3 replay_runner 归属保持）；PC-026 置 **APPROVED**（用户 2026-12-04 原则批准引语 + ChatGPT 基于 GitHub 2742203 独立审查五点补充已纳入）；Chief `2742203` 将用户路线调整文件**原文逐字归档** `docs/ARCH_ROUTE_ADJUSTMENT_20261204.md`（复核 74 M74-1 闭环）并顺带对齐 V3 措辞（M74-2 闭环）。

MINOR（2 条，随 B1 文档批处理，不阻塞）：
- **M75-1**：人日数字不同步——M4_ARCH_PLAN:91 已更新为 P0 2.5d/P1 3.5d/P2 2.5d/P3 3d（含五点增量，合计 11.5），V3 §6 仍写「约 10 人日」且 P1 行 3 人日/P2 行 2 人日为旧值；零付费口径与验收门槛不受影响，但两份配套文档应同步。
- **M75-2**：PC-026 理由行（PLAN_CHANGES.md:362）「C vs B4 不显著（81.33% vs 82.00%…）」与 V3 §1 已修的**同款顺序笔误**未同步修正（正确为 C 82.00% vs B4 81.33%；「不显著」结论不受影响）。

**放行意见：B0 通过，放行 B1（P0 trace_v2 在线产出 + 三缺陷修复）。** 五点补充全部落地、三处判据缺陷与两处文档缺口均有实证；Dev 的「DB dump 载体」变更经独立审查判定为正确设计而非范围膨胀。

## 复核 76：B4 增强 B1 P0 — 在线产出 + 三缺陷修复复核（2026-12-04，Dev `7fb1975`；全部本人实跑）

**结论：通过（0 BLOCKER）— 0 BLOCKER / 0 MAJOR / 2 MINOR。B1 过门。**

**① 挂点与语义等价 ✓**：`get_emitter` env 门（RETAIL_TRACE_V2_OUT 未设→None，:176-181），接线懒初始化+一次性 context（`_v2_emitter_checked`/`_ctx_done`）——flag 关时四挂点零行为零磁盘 ✓；`emit_context` 的 system_prompt_sha256 **从实际 system messages content 拼接复算**（:72-74，B4 侧 N/A 缺件修复）✓；model_call 取真值（usage/generation_time_seconds），缺失写 `missing_reasons` 不伪造（:95-100/:123-124）✓；`_emit` 每条 open-append 即时落盘（:66-68，崩溃不丢）✓；db 锚从 live `tools.db.model_dump` 复算 canonical sha、不落正文（:160-173）✓；trial 经 env 注入缺省 -1、占位元数据（`upstream_commit="0"*40`）诚实不伪造 ✓；接线顺序合理（result 侧先于 prepare、generate 后发 model_call/tool_calls/db_anchor）✓。

**② 三缺陷修复逐行确认 ✓（对照复核 75 实证位置）**：判据⑤ :163 硬编码 `True` → **:163-185 locator 对账**（dup_vid + `--from-v1` 逐 (task,trial) 数量相等 + verification_id 内嵌 assertion_index 逐条对齐；纯 v2 分支验 id 唯一）✓；判据③ :123 算而不用 → **:124 `ok = … and not orphan_result`** ✓；判据⑦ :192-194 只验 unresolved → **:218-220 `target >= src_idx` 即 forward_ref** ✓。无新引入误判：真实 trace `--from-v1` 回归 **10 PASS / 3 GAP / 0 INCONSISTENT、rc=0 不变**（三个修复后的判据在真实导出上均 PASS，修复不误伤）✓。

**③ 实跑复现 ✓**：`tests/test_m4_p0_online_trace.py` **9 passed** ✓（覆盖面与 B0 验收一一对应：flag 关零工件+逐字节等价、四挂点全发、db 锚/prompt sha 独立单测（live 复算 vs 记录、篡改可检出）、在线/离线共有字段对账、4 条篡改负向（orphan/forward_ref/dup id/v1 locator 不齐））；全量回归：本人首跑 310 passed/**7 failed** → 逐项排查：7 个失败全部为 subprocess 跑 git 的测试（test_judge gate 三态/entrypoint lock），**带 `env -u GIT_CONFIG_*` 重跑 7 passed**——根因是宿主坏 GIT_CONFIG_* 环境传染测试子进程，**非 P0 缺陷**；干净环境下全量 **317 全绿**。

**④ 在线/离线差异表四项 ✓ 合理诚实**：run_end/run_meta 归 v1 路径（在线以记录级证据为目标）、call_id 命名法、result 侧 tool_name=unknown（:151 注释「在线路径无法回看 call 名」）、step 锚/prompt sha 为在线独有新证据——均为结构性差异、显式列出不算不一致，与 M4_ARCH_PLAN §1.3 口径一致 ✓。

MINOR（2 条，不阻塞，随 P1 处理）：
- **M76-1**：回归口径与环境免疫——Dev 报「119 passed」为子集（m2_features/trace_v2/mcp_bridge/m31），全量为 317 passed；且 tests/ 中 subprocess-git 测试（judge gate/entrypoint 7 例）对宿主坏 GIT_CONFIG_* 环境不免疫（假失败）。建议：测试内 subprocess 剥 GIT_CONFIG_*（历史文件随 P1 顺手修）；后续回归报告注明子集范围。
- **M76-2**：`agents/online_trace.py:161` 从 `mcp_bridge.server` 懒加载 `db_canonical_sha256`——agents 层对 bridge 层的跨模块依赖（B4 主线无 MCP 场景仍拉起 bridge 模块）；复用现有 canon 函数防双实现漂移是合理选择，建议后续移到共享 util。

**放行意见：B1 P0 通过，转 Evaluator 判定后进 B2。** 三缺陷修复有篡改负向实证、真实 trace 不误伤、语义等价有零工件断言与逐字节等价测试；2 条 MINOR 均为工程卫生项。

## 复核 77：B4 增强 B2 P1 — 三层干预 + 增强测试矩阵复核（2026-12-04，Dev `f925b43` + `d61a179`；全部本人实跑）

**结论：通过（0 BLOCKER）— 0 BLOCKER / 0 MAJOR / 1 MINOR。B2 过门。**

**① 三层干预语义边界 ✓**：env 门 `RETAIL_INTERVENTION_CONFIG` 未设→`load_registry()` None、零行为零磁盘（懒初始化 `_iv_registry_checked`）；上下文三层——inject 经 addendum 通道进消息史（I1 同构），replace/delete **view-only**（`apply_context_interventions` 只改调用方构造的视图列表、replace 用新副本不触 state 对象），测试断言在位（:139「state 的 system 消息对象内容未被改写」、:160「state 未动：D1 仍在消息史」）；工具结果——`wrap_get_response` **先执行原 get_response（DB 真实执行）再只改 result.content**，测试「changes view not db」实测 db_sha 前后相等（:214）、不匹配 call_id no-op（:234）；短路——预置 AssistantMessage validate、prepare/post 照常（features 事件 B4 同形）、`before_sha256=None` 显式缺失（emit_correction `_EMPTY_SHA` 占位 + `missing_reasons`「短路无原响应可哈希（未调模型）」，不伪造）；**仅干预发生时写** `raw_data["retail_lab_intervention"]`——flag 关/无干预时与 B4 逐字节同构 ✓。

**② 增强测试矩阵 ✓（14 passed 实跑复现）**：五类场景全覆盖——真实工具读写（modify_user_address 真改 DB、锚可检出 :250）、工具失败注入（:267）、多轮 5 轮消息史/游标单调（:276/:283）、干预前后 **delta 断言真实成立**（:287-310「消息条数恰 +1、新增内容含且仅含注入文本」；短路恰少一次模型调用 :194）、正负向（unknown kind ValueError :97、wrong task no-op :84、flag 关零工件零标记 :75）；状态恢复如实留 B3、无虚报 ✓。

**③ P0 收尾 ✓（Evaluator 5 漏项 + 复核 76 两 MINOR 逐项关闭）**：latency_ms 从 `generation_time_seconds` 换算不再 null ✓；`_message_sha` 归一化（tool_calls `[]≡None` + 投影 id/name/arguments 剥 requestor）✓；`response_content_sha256` 在线补传 + result 侧 content-only（error 走顶层 error 字段，result_sha256 可比）✓；messages_sha256 标「构造源不同，不可比」入差异表（test :239/:242）✓；`db_canon.py` 唯一权威实现 + server re-export（M76-2 关闭）✓；GIT_CONFIG 免疫（`upstream._git`/`judge._git_head` + 3 测试 helper，复核 76 的 7 例假失败在全量中实测免疫——M76-1 关闭）✓。

**④ 实跑复现 ✓**：`test_m4_p1_interventions.py` **14 passed**；Evaluator `verify_p0_eval.py`（`experiments/m4-p0-eval/`）**15 checks, 0 FAIL**（含 flag 关零磁盘工件、features 事件逐字节等价）；全量 **331 passed / 0 failed**（77.55s，干净 git 环境）；P0 测试回归 9 passed。

**⑤ 测试污染修复评估**：剥继承修法（spawn 子进程 env 过滤 `TAU2_DATA_DIR`）在本范围影响面最小、恰当；**根因未根治**——`run_tau2.py:89` 在模块导入时设 env（judge 测试导入后污染进程），属历史脚本，修它超出 P1 范围；如实记录为已知卫生项，不要求返工。

MINOR（1 条，不阻塞）：
- **M77-1**：step 编号双源——`model_call` 的 call_id 用 emitter 内部计数（`emit_model_call` 自增），干预匹配与 correction 记录用 agents 侧 `_iv_step`；短路步不发 model_call，短路后两系编号错位一格（`correction_id`「iv-step-N」与 `call_id`「step-M」不同源、无对齐说明）。建议 `emit_model_call` 的 call_id 改用 agents step 传入或注明编号源；P3 fork 对照的审计对齐会用到。

**放行意见：B2 过门。** 三层干预的 view-only/DB 不动/显式缺失边界全部有断言实证，delta 断言「不多不少」真实成立，P0 收尾七项全部落位；M77-1 随 P2/P3 处理。

## 复核 78：B4 增强 B3 — P2 checkpoint + 模型替换 + P3 fork/配对复核（2026-12-04，Dev `39540ed` + `65b184f`；全部本人实跑）

**结论：有条件通过 — 0 BLOCKER / 1 MAJOR / 2 MINOR。四要素恢复等价、replay 对账、四类根因验证、隔离与配对协议全部真实通过；但 M78-A1（fork 终局主线）为 B4 验收硬前置，修复复核关闭后才进 B4。**

**① checkpoint 恢复语义 ✓**：四要素载体符合 ARCH_PLAN §1.2——消息史逐条 model_dump 重建 `LLMAgentState`（:154-163）、DB **完整 dump 为恢复载体且 sha 先校验后载入**（:121-126，不符 fail-closed 拒载）、UserState 序列化、step+cursor+incoming 游标（回包中恢复后 `pending_tool` 判定续跑）；marker `ckpt_pending`/`ckpt_complete`（M73-2 命名）+ restore 时 complete 拒续跑（防重复计费，:114-117）；`replay_db_to_step` 从 initial DB 重放 tool_calls_log 与 ck sha 对账（:174-193，依赖顺序 ④）；崩溃注入 `os._exit(3)` 为 kill-9 的**确定性等价**（跳过一切清理、无计时抖动）✓。

**恢复等价测试独立意见：成立且设计意识到位**。无状态假模型是本测试有效性的关键——`_make_agent` docstring 明说「无状态是恢复等价的前提（否则恢复后剧本错位，等价测试测的不是恢复）」，实现按 incoming 类型响应、无进程内计数器；四要素断言逐条真实（termination/db_sha256/消息史逐条/step 全等，:134-140；UserSim 恢复点恰 `{"n":1}`——tool 回包轮 user sim 不动，与从头跑到此完全一致，语义解释正确）。

**② 模型替换 ✓**：`model_replace` 与 P1 三层同 registry 正交（step 查找、互不触发）；剧本替换（`response`）零付费 + 配置替换（`model` 实测断言 generate 收到换的模型）两模式有测试（:299/:322）；correction 记 `intervention:model_replace`、`before_sha256=None` 显式缺失（原模型输出未产生）✓；真实模型留 P4 边界写在 docstring ✓。

**③ P3 四类根因验证逐条 ✓（7 passed 实跑）**：类 1 Oracle Context=分叉点注入（`base_msgs[:len(anchor)] == anchor` 前缀逐条一致 + 注入产生新增 system 消息，:113-116）；类 2 前缀重放=无干预 fork 与主线**全等**（db_sha/termination/消息史逐条，:122-126）；类 3 工具结果替换（`cand.db_sha == baseline.db_sha` 替换不改 DB 实测 + fork_input_sha256 在，:135-136）；类 4 模型替换（替换输出进轨迹、主线无，:146-148）；fork 隔离断言在位（不追加/改写主线 ck、marker 不变，:68/:76）；缺锚 fail-closed（:153-156）；paired_keys §5.2 配方（fork_input_sha256=ck 锚点 history_sha256）✓。

**④ M77-1 关闭 ✓**：`emit_model_call`/`emit_db_anchor` 增 step 参数由 agents `_iv_step` 传入（短路/替换路径显式 `step=step`），call_id 与干预/correction 单源，短路后不再错位。

**⑤ 实跑 ✓**：P2 9 + P3 7 = **16 passed**；全量 **347 passed / 0 failed**（91.84s，干净 git 环境）。

**MAJOR（B4 验收硬前置）**：
- **M78-A1（fork 终局主线不可用）**：`run_sim` 正常结束必置 `ckpt_complete`（:278-279），而 `fork_run` 经 `store.restore()` 继承 complete 拒载入（:114-117）——**对一切正常完成的主线 fork 都会抛 CheckpointError**；P3 测试靠 `_baseline` 手动拨回 pending 绕过（:47「fork 语境：主线未终局」），且该手法同时破坏防重复计费保护。M4 根因验证的核心路径（失败 case=终局轨迹分叉，M4=对已跑完失败 case 的 Stage3 验证）在当前实现下不可用。修复方向明确：fork 走**只读恢复通道**（绕过 complete 检查 + 产物显式记 fork_run_id），resume（防重复计费）与 fork（新轨迹只读历史）语义分离。

MINOR（2 条，随 A1 修复一并处理）：
- **M78-M1**：`sim_runtime` docstring「非 pydantic 时 fail-closed 拒存」与实现不符——:72-73 非 pydantic user_state **原样存**（dict 可行，不可序列化时 `json.dumps` 异常为隐式 fail）；修 docstring 或补显式检查。
- **M78-M2**：剧本替换路径 `emit_model_call(assistant, self.llm, …)` 记的是原 self.llm + correction 标注——「model_call 记实际所用模型标识」的声明在剧本替换时不成立（该步无模型调用）；建议 model 字段标 replaced 或 missing_reasons 注明。

**放行意见：B3 有条件通过。** 已实现且验收单内的四要素/四类验证/隔离/配对全部真实通过；但 M78-A1 须修复并经复核关闭后才进 B4（阶段验收与 GitHub 同步）——fork 对终局主线可用是 M4 首错定位的日常路径，不应带着已知 MAJOR 进验收。

### 复核 78 追加 · B3 返工核验（2026-12-04，Dev `ce2f10b`；全部本人实跑）

**四条逐条判定：全部关闭 — B3 过门。**

- **M78-A1 关闭 ✓**：`restore(step, readonly=False)` 增只读通道——`ckpt_complete` 拒载入**仅当 not readonly**（sim_runtime.py:121-122，报错信息指路 readonly=True）；sha 先校验后载入的 fail-closed 两通道都在（:129-134）；resume 通道原样（`test_complete_marker_refuses_resume` 单项回归 1 passed）。`fork_run` 走 `restore(at_step, readonly=True)`（:304）、产物记 `fork_readonly: true` + `fork_run_id`（:327-328）、不传 ck 主线零写（:321-323）。P3 测试**已删拨回 pending 绕过**（diff 删 `set_phase("ckpt_pending")`），7 个测试全部从 `ckpt_complete` 主线直接 fork，隔离断言升级为 `marker_before == "ckpt_complete"` + `fork_readonly/fork_run_id` 断言。防重复计费保护不破坏：fork 通道不推进主线 marker/ck ✓。
- **FINDING-1 关闭 ✓**：`fork_run` 检测 registry 含 `tool_result_replace` 时装 P1 的 `wrap_get_response`（:315-320，on_record 收集进 `fork_tool_replace_records`）；test_rootcause_3 断言补强为**非平凡**——替换内容 `FAKE-RESULT: refund already issued` 必出现在 fork 轨迹消息 + 替换记录在案 + DB 不动。`call_id:"*"` 通配核验：仅**显式配置** `call_id="*"` 时生效（interventions.py:156 `key == "*" or key == cid`），未配置/其他值不匹配，注释「首个 tool_result_replace 生效」如实，无误伤路径 ✓。
- **M78-M1 关闭 ✓**：docstring 改为「非 pydantic 对象按可 JSON 序列化值**原样存**，跨进程一致性由调用方保证」——与实现（:72-73 原样存）一致。
- **M78-M2 关闭 ✓**：剧本替换记确定性剧本源标识 `scripted://<sha16>`、配置替换记替换 model（agents/__init__.py:166-170 `used_model`），均不记原 self.llm。

实跑复现：P3 7 + P2 9 = **16 passed**；resume 拒 complete 单项 **1 passed**（未回归）；全量 **347 passed / 0 failed**（85.86s，干净 git 环境）。

**终判：B3 过门（0 BLOCKER / 0 MAJOR / 0 遗留）。** 修复均为语义级正确（resume 与 fork 分离、替换真正进轨迹、通配有边界、标识确定性），可进 B4 阶段验收。

## 复核 79：P4 立项方案 C2（2026-12-04，PM `03e23ec`，`docs/M4_P4_PROPOSAL.md` 55 行；成本口径本人独立复算）

**结论：通过（0 BLOCKER）— 0 BLOCKER / 0 MAJOR / 1 MINOR。C2 过门，交 Chief 提请用户批准预算。**

**① 四条保留点覆盖 ✓**：验收页 §6a 四条逐条有对应前置门禁——门禁①（语义一致性双循环 diff + 路线 B 正式链路：挂回原生 Orchestrator、官方 Evaluator 直消费 `_finalize`、checkpoint 子类包 step() 不改上游、step 边界差一拍显式对齐）覆盖 §6a-1 含真实 UserSim/Env/Evaluator/Checkpoint/Fork 接入；门禁②（三分关联键 policy_guard_ref/all_call_ids/kept_call_ids + tool_event executed + correction model_call_ref）覆盖 §6a-2；门禁③（通配收紧 opt-in+once:true、定位四元组入记录）覆盖 §6a-3；门禁④（config_sha fail-closed、恢复后 invariants、marker-ck 文件集、prompt sha 对账、只读通道同过）覆盖 §6a-4。依据链在位（Dev `8442cc0`）；**阶段一→二门禁写死**（:21「前置自测全绿 + Reviewer 复核 0 BLOCKER 后才进阶段二」）；端到端真实链路验证归探针①。

**② 成本推导一致 ✓（本人独立复算）**：从 `m2-4-b4/trace.jsonl` reward 记录复算（agent_cost_usd+user_cost_usd 口径）：**n=150 mean $0.1258 / p50 $0.1158 / max $0.3524**——与标定逐位吻合；5 任务在 `m2-5-b4-rollout` 实付 101=$0.2855（确为历史最大成本格）/27=$0.1800/37=$0.1857/57=$0.0682/7=$0.1309，**sum $0.8504**（方案 $0.8503，1e-4 浮点舍入）✓；推导链自洽：$0.8504×2 臂=$1.70、fork ≈80 次/$0.65、judge 仅 task 37 ≈$0.01（模型调用与 judge **分列**口径明确）、×1.3 缓冲 → 270–290 次/$2.4–3.6、硬上限 $5.0（>3.6 合理）✓。

**③ 停止条件可执行 ✓**：preflight（401/200、价表 sha 冻结）沿 M3 惯例；单格 $0.35/45 调用/900s 触闸**暂停整批报 Chief、不自动记 0**——与 C 组计分语义显式区分且如实声明；批量硬停 $5.0、累计 2 格触闸即停、attach 连续 2 失败/judge error/infra error 停批（沿 M3-6 惯例）；B4 臂 reward 历史偏差、④⑤ 判据破缺停批人核；失败格完整保留不补跑——全部可机械执行 ✓。

**④ 无越界 ✓**：定位写死「小规模真实模型工程验收，非架构优化、非研究对比」（:8）；B4+ 全开**不配置干预**（只测挂载开销）；n=5 **不做 CI 与显著性宣称**（:54，效率只报逐格配对差值点估计）；Test50 只作评估集、Holdout18 一律不碰（:8）；阶段一超范围发现停下报 Chief 不自行扩大（:55）。

**⑤ 两阶段依赖 ✓**：阶段一 7 人日 = ①验证 1.5d+接入 2.5d + ②1d + ③1d + ④1d，与 Dev 评估一致、全零付费；唯一需付费的残余（端到端真实链路）确实归探针①。

MINOR（1 条，阶段一实现前修正）：
- **M79-1**：§2 :21「paired_keys B4 侧 `input_sha256` 配方落地（build_task_text 适配 run_trace）」沿用了 Evaluator A1 时期的旧表述；**A2 定稿口径是消息前缀 sha（`_history_sha` 语义，非 build_task_text）**（M4_ARCH_PLAN §1.4，P3 已按此实现 `fork_input_sha256`）。阶段一实现时以 ARCH_PLAN §1.4 为准，建议 PM 顺手改一词防止 Dev 走错配方。

**放行意见：C2 通过。** 四条保留点、成本推导（独立复算逐位吻合）、停止条件、边界与依赖全部核验成立；M79-1 为措辞级修正，不影响预算批准。可交 Chief 提请用户批准 P4 预算（$2.4–3.6，硬上限 $5.0）。

## 复核 80：P4 执行 D1 — 四项前置门禁 + 付费工程项复核（2026-12-04，Dev `c85ef38`；全部本人实跑）

**结论：有条件通过 — 0 BLOCKER / 1 MAJOR / 2 MINOR。四项门禁全部真实落地；但 M80-A1（fork/judge 未过预算闸）为阶段二付费开跑的硬前置，修复复核关闭后才放行。**

**① 四项门禁 vs Dev 评估（8442cc0）逐条一致 ✓**：
- **门禁①**：`P4Orchestrator(Orchestrator)` 只包 `step()` 外壳（orch_adapter.py:35-47，super().step() 原生逻辑），`c85ef38` 的 9 个文件**全部在 src/tests、不改上游** ✓；双循环语义 diff 白名单三条显式声明并断言（greeting 由 initialize 生成、###STOP### 入轨迹 vs 收到即 break、step 计数口径差异——max_steps 放宽到 12 保可比，test:102-124）；官方 Evaluator 直消费 `_finalize` 产物（run_p4 返回 simulation）✓；step 边界差拍以 ck cursor `orch-step-N` 对齐 ✓。
- **门禁②**：**裁剪前快照修正真实**（agents/__init__.py:166-170——先全量快照→再 post→kept=残留差集，取证顺序正确）；三分关联键 policy_guard_ref/all_call_ids/kept_call_ids + tool_event `executed:true|false`（被拦显式 not_executed_reason）+ correction model_call_ref；v1 契约未动 ✓。
- **门禁③**：未声明 `once:true` 的 `call_id:"*"` **显式抛错拒绝**（interventions.py:172-174）；once 首配即消费；trial 入 registry 键（-1 通配）；定位四元组入干预记录（:146）✓。
- **门禁④**：config_sha256 进 ck（:85）+ restore expect 校验 fail-closed + `allow_config_override` 显式通道（:151-152）；恢复后 invariants 拒非法；`verify_fileset`（complete+零 ck 即拒）✓。

**② 预算门禁——主循环真实拒发 ✓，fork/judge 缺口 ✗（MAJOR）**：
- 主循环 ✓：`check_and_reserve` 在生成步前（to_role==AGENT）；**拒发时 generate 调用数==0 硬断言**（test:195 `called["n"]==0`，monkeypatch 直数）；边界链完整（0.6+0.4==1.0 放行、+0.0001 拒，test:148-157）；preflight 台账续账防重计费（新 ledger 加载 spent 拒发，test:158-162）。
- **M80-A1（MAJOR）**：全局 grep 实证 BudgetLedger **仅挂 P4Orchestrator 主循环**——`fork_run`/`run_sim` 路径与 judge/evaluator 路径**均无挂闸**；而 Evaluator §5b-1（a1e5a87）显式要求「**fork/judge 调用同样过闸**」，用户硬规则为「每次模型调用前检查累计成本」。阶段二 fork 续跑 ≈80 次/$0.65 与 judge ≈$0.01 不受闸保护。修复方向：fork/续跑的 agent 生成步前与 judge 调用层同挂 check_and_reserve（或驱动层显式调用），并补「fork 超限拒发零调用」测试。
- **M80-M1（MINOR）**：== 边界口径冲突——Evaluator §5b-1 写「恰达上限**拒发**、$4.999 放行」，实现为 `>` 严格大于（== **放行**，注释「允许最后一发用满」）。两种口径都不防 estimate 低估（==拒的安全增益微小），但**判据与实现必须一致**，阶段二 preflight 前二选一定死并同步改另一方。
- **M80-M2（MINOR）**：`check_and_reserve` 只检查不锁额（无真预留，名实不符）——单进程串行下无实际风险，注记即可。

**③ 分账字段可归因 ✓**：wall/llm/harness（`clamp max(0, wall−llm)`）/harness_ratio + note 字段在位；假模型 fabricated 时延 clamp 到 0 的伪影已注明；`harness_s` 即 Evaluator §3-② Δh_i 配对差的原料，口径对得上 ✓。

**④ paired_keys 配方 ✓（M79-1 正确落地）**：`pairing.py` input_sha256=`_history_sha` 消息前缀（**§1.4 定稿、recipe 字符串显式「非 build_task_text」**）、model_config_sha canonical 不含密钥、schema m4-paired-keys-b4-v1、`compare_paired_keys` 逐格比对+count 校验（起跑前中止判据）✓。

**⑤ 实跑复现 ✓**：`tests/test_m4_p4_gates.py` **12 passed**（含白名单断言、拒发零调用、边界链、续账、once 消费、trial 隔离、config fail-closed、invariants、fileset、paired_keys 配方）；M4 全套 **51 passed**；全量 **359 passed / 0 failed**（62.23s，干净 git 环境）。

**放行意见：D1 有条件通过——四项门禁真实落地，但 M80-A1 未关闭前不放行阶段二付费探针。** 用户已批预算是「前置门禁通过后自主执行」，而预算闸的调用前全覆盖（fork/judge 同过闸）正是门禁的组成部分；M80-M1 口径对齐随修复一并处理。修复提交后我复核关闭即放行。

### 复核 80 追加核验 · D1 返工（2026-12-04，Dev `2ef4172`；全部本人实跑）

**三条逐条判定：全部关闭 — D1 过门，放行阶段二付费探针。**

- **M80-A1 关闭 ✓**：三条路径共用同一 `BudgetLedger` 台账、跨路径累计——①`run_sim` 增 budget/call_estimate_usd 参数，`check_budget` 在 `agent.generate_next_message` **之前**（sim_runtime.py:315-317 先于 :318）；②`fork_run` 透传 budget（:350-351/:377-379 注释「与主线共用同一台账」）；③`judge.py::set_budget_ledger`（:268-276，**未设置零行为**，零付费测试路径不受影响），`hooked_generate` 在 `_original_generate` **调用前**过闸（:290-292）。两条新硬断言实跑通过：`test_gate1_fork_calls_pass_budget_gate`（fork 带超限 ledger → `BudgetExceeded` 且 **`called["n"] == n0` 拒发零调用**，:206）、`test_gate1_judge_calls_pass_budget_gate`（record 已达上限 + set_budget_ledger → judge 零调用，:209+，原上游 generate 被 mock 计数）。
- **M80-M1 关闭 ✓**：`check_budget` 定死 **`spent + est >= hard_cap` 即拒**（budget.py:45，与用户「累计成本 ≥ 上限即拒发」原文一致）；边界两方向测试在位——恰达上限（0.9999+0.0001==1.0）**即拒**（test:158）、0.6<1.0 放行（:151）、preflight 续账 spent==0.9999（:163）；旧断言随 `>=` 语义更新。
- **M80-M2 关闭 ✓**：`check_and_reserve` → `check_budget` 改名，grep 全仓**无残留引用**；docstring 写死「无真预留：check 只读不锁额——单进程串行使用前提下无风险，并发使用前必须先加预留语义」（:42-43）。

实跑复现：`test_m4_p4_gates.py` **14 passed**（12 旧更新 + 2 新硬断言）；全量 **361 passed / 0 failed**（64.23s，干净 git 环境）。

**终判：D1 过门（0 BLOCKER / 0 MAJOR / 0 遗留），放行阶段二付费探针（$2.4–3.6，硬上限 $5.0，preflight 后按方案自主执行）。**

## 复核 81：P4 执行 D2 — 付费探针过程抽查（2026-12-04，Evaluator `a69b1d1`；台账/分账/Δh/归因全部本人独立复算）

**结论：通过（D2 过门转 D3）— 0 BLOCKER / 0 MAJOR / 3 MINOR。**

**① 预算账 ✓（总额三方一致）**：台账 `budget_ledger.json` spent=$2.3710505 / n_calls=283；复算链：cells 终态 10 格求和 **$1.7840** + 作废 **$0.2878**（VOID_NOTE 两笔逐笔：101-b4 序列化 bug $0.2093 + 101-b4plus 网关 BadGateway $0.0785，均 ABORT_INFRA 停批、作废格产物未落盘不进 cells、不重不漏）+ causes fork 残差 **$0.2993** = **$2.3711** ✓；实花低于预估区间下沿 $2.4、硬上限 $5.0 未触、无 HARD_STOP；调用前闸全程生效（run_sim 生成步前 + judge set_budget_ledger + 台账断点续账，causes 侧 run_causes 按「调用前闸在 run_sim、record 事后实付」执行 ✓）。

**② 停止条件执行 ✓**：b4-27 触 45 调用闸（55 次；cost $0.3362<$0.35、wall 143.97s<900s——仅触调用闸）→ VOID_NOTE 完整落档 Chief 裁定链路（判采样方差、按自然结果计 0.0 不作废不重跑、调用闸 45→60 仅限 P4、成本/墙钟两闸维持硬性、累计 2 格即停规则已计 1 次不改计数）✓；其余 9 格零触闸（max cost $0.3362、max wall 144s，均未近闸）✓。

**③ 产物完整性 ✓**：cells 10 份字段齐（reward/termination/accounting 分账/cost_usd/judge_cost_usd 分列/trajectory/reward_info）；**ck 5 套 marker 经 find 实测全部 `ckpt_complete`**（REPORT「事后补 complete」声明属实；CAUSES_SUMMARY 的 C0 判 FAIL 时 pending 态如实留档）；traces 5 份（101 作废标注）；101-b4 顶层 reward「就地修补」有 VOID_NOTE 注明与 reward_info 原始支撑。

**④ reward 归因抽验 ✓（A 档成立）**：**57 本人实测**——历史 m2-5 轨迹 user 明言「go ahead and cancel the whole order」且 cancel 执行（历史 0.0）；探针 b4-57 trajectory 18 条**无 cancel_pending_order**（字符串实证）、user sim 采样分叉；**双臂 1.0/1.0 一致**（cells 实证）排除 B4+ 因果；边界声明「历史仅 1 条轨迹、A 档依据=轨迹内证据+双臂一致非历史分布」诚实 ✓。7 同型（换两件 vs 只换 desk lamp）。27 双臂 0.0 与历史一致 ✓。

**⑤ 五项判定抽验 ✓**：**② Δh 五元组逐位复算吻合**——从 cell accounting 复算任务内配对 Δh=b4plus−b4：[+8.64, −28.19, −2.31, +1.06, −4.09]s 与报告逐位一致；点估计 −24.89/116.71=**−21.33%** ✓（门槛 <+10% 增幅，负值降幅通过、远离 8–12% 边界带）；成本 mean Δ=−$0.039 复算一致；②的诚实注记（n=5 无 CI、Δh 方差由 27 轨迹长度主导）在位。③ b4plus-101 污染：判据正确抓出 call_id 撞键（两次 run append 同文件）→ 单列作废归探针工件、emitter 按 run 分文件列改进项——处理诚实 ✓。④ R1 replay 8 工具重放 == 终局 ck sha（a2ddef7b…）+ K2b 主线隔离（4 次 fork ck/marker 零写）✓；C0 FAIL（driver 未收 complete）如实记录 + 事后补 ✓。⑤ 四类在真实失败 27 各一次（K1/K2/K3/K4+b 全 true，CAUSES_SUMMARY 实证）✓。

MINOR（3 条，不阻塞验收，随 D3 报告处理）：
- **M81-1**：causes fork 成本逐笔明细只落 1/4——`fork_costs_usd` 仅 prefix_replay $0.0448，K1/K3/K4 ≈$0.2545 经 `ledger.record` 进台账总额但无逐笔产物；总额对账自洽（残差=causes 总额），建议 D3 补明细或注明构成以满足逐笔可复核。
- **M81-2**：调用数双口径无对齐说明——台账 n_calls=283（受闸 record 口径）vs cells n_model_calls 合计 300+judge 2（消息级、含 user sim ≈17 次）；REPORT 用 283 正确，两口径并存应注记。
- **M81-3**：101-b4 顶层 reward 就地修补已在 VOID_NOTE 注明，建议 D3 验收页显式披露该修补（含修补前后值与依据）。

**放行意见：D2 过门转 D3。** 实花 $2.3711（预算内）、停止条件执行与 Chief 裁定链路完整落档、五项判定证据经独立复算成立、57/7 归因 A 档有轨迹实证与双臂一致性支撑；3 条 MINOR 为账目明细与口径注记，随 D3 处理。

## 复核 82：P4 执行 D3 — 正式报告与验收页终判（2026-12-04，Evaluator `bd6cb85`（reports/m4-p4-report.md）+ PM `18ce5cf`（docs/M4_P4_ACCEPTANCE.md）；零付费只读）

**结论：通过（D3 过门）— 0 BLOCKER / 0 MAJOR / 2 MINOR。可交 Chief 同步 GitHub 并提交用户独立验收。**

**① 数字终核 ✓（三方一致）**：报告 §1 账目表 **cells $1.7840 + 作废 $0.2878 + causes 四笔 $0.2991（prefix-replay $0.0448 / oracle $0.0702 / tool-replace $0.0713 / model-replace $0.1128）+ preflight ≈$0.0001 = $2.3711 / 283 入账笔** ✓ 与台账 $2.3710505 吻合；Δh −21.33% 与复核 81 复算一致；**M81-1 四笔逐项补齐**（合计与台账残差自洽）✓；**M81-2 双口径注记**在两份文档均在位（283 入账笔 vs 300 轨迹消息级、guard 用偏严口径、两口径均保留原值不改数）✓；**M81-3 101-b4 reward 就地修补显式披露**在报告 §5（fix_note、reward_info 支撑、未重跑）与验收页 §3 ✓。

**② 五项判定与边界 ✓**：报告 §3 与探针产物一致（复核 81 已逐项独立复算）；「−21% 仅作工程观察、不作 B4+ 更快宣称」（报告 §5 + 验收页 §6.4）✓；「M4 正式研究不因本报告启动、待用户与 ChatGPT 讨论后另行立项」话术在位（报告 §5 末 + 验收页定位行）✓；Test50/Holdout 未碰 ✓；n=5 无显著性声明 ✓。

**③ 触闸裁定链 ✓**：报告 §2 与 VOID_NOTE/验收页 §4 三方一致——b4-27 触 45 调用闸（55 次）→ 暂停报 Chief → 采样方差裁定（计 0.0 不作废）→ 闸 45→60 仅限 P4、成本/墙钟维持硬性、累计 2 格即停规则不变（计 1 次）✓。

**④ 四条 ChatGPT 前置门禁关闭证据 ✓**：验收页 §1 D1 行四项全列（语义一致性+路线 B P4Orchestrator、Context 三分关联键、干预隔离 once:true+四元组、Checkpoint config_sha/invariants/fileset）+ 付费工程项三项，复核 80（含返工 2ef4172）0 BLOCKER 链条在位；无夸大 ✓。

MINOR（2 条，用户验收前顺手统一，不阻塞）：
- **M82-1**：causes 金额两份文档 1e-4 口径差——报告写 $0.2992（四笔 0.2991+preflight 0.0001）、验收页 §4 写 $0.2993（台账残差 0.2992505）；建议统一为同一数字并注明构成（差异仅为 preflight 腿的估计精度，不影响总额）。
- **M82-2**：M81-1 四笔明细的载体为「run_causes 执行期 stdout 已存群档」——repo 内无逐笔文件；建议将四笔补进 CAUSES_SUMMARY 的 fork_costs_usd（或 stdout 落盘），满足「证据落 repo、不靠群档」纪律。

**终判：D3 过门（0 BLOCKER）。** P4 五项验证全过、实花 $2.3711（预算内、无 HARD_STOP）、归因有实证、账目三方一致、复核 79–82 全链 0 BLOCKER；架构准备阶段的验收材料齐备，可交 Chief 同步 GitHub 并提交用户独立验收；M4 正式研究按规则待用户与 ChatGPT 讨论后另行启动。

## 复核 83：M4-0 — 数据盘点、协议与预注册复核（2026-12-05，Dev `a4acb76` + Evaluator `a532ed3` + PM `8bdaf6b`；全部本人实跑复算）

**结论：通过（M4-0 过门）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① 清单真实性抽验 ✓**：7 份核心工件本人实跑 `validate_trace.py`，sha 前 16 与盘点表逐位一致（m2-4-b4 `8b9e6501` / m2-5-b4 `762e0387` / b1 `120c30f7` / m1-8-dev2 `7ddd6ca0` / m1-8-reg `574334c9` / K3-A-002 `85c7b4a4` / loo-dc `c46e291a`），契约全 OK；**LOCAL-ONLY 实测**（4 份 trace `git ls-files` 确认不在 git，盘点标注属实）；可用性标注与计划 §7.1 一致（LOO 单 trial 探索性不进标定、m3-6 无 db_snapshot/judge_call 不并列统计、m1-9 记 UNKNOWN）；P4 污染排除（EXCLUDED_SAMPLES.json）与 VOID_NOTE 事故记录一致。

**② 协议冻结完整性 ✓**：草案声明「不改设计只落地」核验成立——两级 30 类（§4）、门禁分类/严重度（§3）、verdict 四值与 N/A≠UNKNOWN 边界均对计划 §2/§3 原文；**Dev30 拆分互斥实算**：DEV-DEV 10 + DEV-REVIEW 20 = 30、两交集 ∅、并集==dev.json、与 Reg16 交集 ∅（按 task 预冻结、同 task 全 trial 不跨组 ✓）；Dev30 内历史 trial0 失败任务实测恰为 5 个（7/27/57/76/82，草案说法准确）；盲标纪律逐条对 §5.1（3/3-2/3 投票、+2 严格多数、S0 独立 Reviewer、确定性事实不由票数推翻、盲于被测输出、模型家族分散、术语「多 Bot 共识参考金标」）；目标表逐项对 §5.2（κ≥0.70/Bad F1≥0.85/Macro-F1≥0.80/S0≥95%/Top-1 80%/Top-3 90%，补二级/多标签/无效证据分母口径）；统计口径对计划 :239（任务级配对/cluster bootstrap、探索性标识、禁止 p-hacking、E2/E3 不要求正向）；独立性限制如实声明（「限于未参与 M4 调优，不宣称从未见过」:19）✓。

**③ 预注册无 p-hacking 空间 ✓**：扩样规则只允许三触发（指标 CI 过宽/类别覆盖 <10/方差超预设——κ bootstrap CI 下界 <0.6），**禁止结果驱动补跑**明文；主比较在观察结果前冻结（E1 用 EV0/EV1/EV2 消歧、E2 主比较 R1−R0 与 R2−R1 配对差、E3 G0/G1/G2 + 探索性 3 次起步、扩样不以追求正向为依据）；EV0 按历史原样含缺陷冻结运行——张力④已显式确认无歧义（展示修复增量是设计意图，建议 Chief 定稿时显式引计划 §2.4）。

**④ 门禁实现与 §4.4 一致 ✓**：`tests/test_m4_0_gates.py` **6 passed** 实跑（联合一致/数量不齐/sha 漂移/CLI 排除/CLI 抓不一致/文件隔离）；**P4 样本 API 复跑与 Dev 声明逐格一致**——`check(v2_online_only=True)` 下 b4plus-101 **INCONSISTENT×2**（①call_id 撞键 + ③call 侧 15/result 侧 1，与 VOID_NOTE 事故记录逐条吻合，判据真的抓污染）、27/37/57/7 **CLEAN**；排除清单必要且充分；§4.4 对应清楚（③联合完整性+run 隔离本轮落地、①②⑤挂账待对应实验前、④VOID_NOTE 原样保留）；「M4 新轨迹必须 v1+v2 双落盘」已写入缺口清单。

**⑤ 五条张力处理意见**：
- **张力①（DEV-REVIEW 真实失败覆盖薄）：建议不移**。5 失败在 DEV-DEV 是历史事实；S0 召回标定最依赖真实失败，移 1 个入复核组对开发组的伤害大于复核组收益；复核组 Bad/S0 统计由注入 ≥10 + 采样翻覆覆盖、边界如实报告即可。**补充事实（本次复核实测发现）**：Reg16 内另有 5 个历史失败任务（34/41/54/81/91，m2-5-b4 trial0 reward==0），真实失败总池为 10——但 Reg16 按冻结规则仅回归、不可挪用；故维持原划分是两难下的稳妥解。交 Chief/用户拍板。
- 张力②（任务型代表性）：按预注册扩样规则补 trial、不越 Dev30——协议内可定 ✓。
- 张力③（S0 注入机制级）：如实声明边界，计划 §5.2 已含「不将小样本零漏检宣称为普遍安全保证」——协议内可定 ✓。
- 张力④（EV0 含缺陷冻结）：确认无歧义，建议定稿显式引 §2.4 ✓。
- 张力⑤（P4 复用与注入配方明细）：留 Chief 定稿随清单冻结——流程正确 ✓。

MINOR（2 条，随 M4-0 收尾处理）：
- **M83-1**：`check_trace_completeness.py` 的 `v2_online_only` 边界模式**未暴露为 CLI 参数**（API-only）——v2-only trace 用默认 CLI 复跑会把 evaluation 在线声明边界误报为 INCONSISTENT（本人实测：27/37/57/7 各 +1 误报）；建议补 `--v2-online-only` 开关或在默认输出注明该边界。
- **M83-2**：盘点/协议未提 Reg16 内的 5 个历史失败任务（对张力①决策有信息价值：真实失败总池 10 个、但 Reg16 冻结仅回归）；建议在张力①的拍板材料中补该事实。

**放行意见：M4-0 过门（0 BLOCKER）。** 清单 sha 逐位实测、拆分互斥实算、协议与计划逐条对得上、预注册无结果驱动空间、门禁工程有污染实证；2 条 MINOR 为可用性与信息补充，五条张力已逐条给意见（张力①建议维持原划分，交 Chief/用户）。可进 M4-1。

## 复核 84：M4-1 — 金标过程与 E1 真实臂复核（2026-12-06/07，Evaluator `f31f978`；三臂指标本人独立复算）

**结论：有条件通过 — 0 BLOCKER / 1 MAJOR / 3 MINOR。EV2 主臂与金标过程全部复算成立、S0 裁定采纳逐条一致；但 EV1 行数字与当前产物不可复算（M84-A1），须重算后 E1 真实臂收口；注入臂照跑不受影响（主判据在注入臂、EV2 指标逐位复算一致）。**

**① 三臂数字复算表（本人从 ev0/ev1/ev2 产物 + GOLD_V1_LABELS 独立重算）**：

| 项 | 报告 | 本人复算 | 判 |
|---|---|---|---|
| EV0 | 精确 20/30，Bad P 0.667/R 0.400/F1 0.500 | 20/30；tp=2 fp=1 fn=3，逐位一致 | ✓ |
| EV2 | 精确 17/30，Bad P 0.556/R 1.000/F1 0.714 | tp=5 fp=4 fn=0 逐位一致；假 Bad 明细（101-t0 gold-Good、76-t0/76-t2 gold-Improvable、82-t2 gold-Good）与报告「2 Good+2 Improvable」一致 | ✓ |
| EV2 无效证据引用 | 0 | **全量机械复验：30 案例 1840 条 evidence_refs 逐条对案例包 evidence_ids，0 无效** | ✓✓ |
| S0 召回 | EV1/EV2 1/1（67-t0 Bad）、EV0 0/1（判 Good） | 三臂 67-t0=Bad/Bad/Bad 实证 | ✓ |
| EV1 | 精确 11/30，P 0.500/R 0.800/F1 0.615 | **当前 ev1/ 产物仅 67-t0 有 FAIL 子判据（D4 S0），按 §2.3 门禁规则最多判 1 Bad（R≤0.200）——不可复算** | **✗ M84-A1** |
| 账目 | $3.0806 | 1.1772+0.9396+0.9638=3.0806 ✓；EV0 竞写事故 ≈$0.4 与 EV2 run1 截断版两笔作废单列透明 | ✓ |

**② M84-A1（MAJOR）证据链**：`fb74455` 提交明确「EV1 rerun clean」——b0ef5b0 规则更新后 EV1 被重跑，判定分布大变（git 实证：`fb74455^` 版 27-t0 有 D3.identity FAIL，f31f978 版 27-t0/57-t0/76-t0/76-t2 全部无 FAIL 无 severity、仅 67-t0 留 D4 S0）。报告 EV1 行（R=0.800 tp=4）**只能来自 rerun 前的旧版 EV1**，与 f31f978 提交的产物不符。要求：用当前 ev1/ 产物重算 EV1 行（或显式注明版本口径），并同步重述 EV2−EV1 的 judge 增量叙事（rerun 后规则层更保守，judge 增量实际更大）。

**③ 金标过程 ✓**：S0→Reviewer 强制复核已执行（S0_REVIEW.md 四例逐例，本人主笔）；**裁定采纳一致性：GOLD_V1_LABELS 五例（7-t0/76-t0/76-t2→Improvable、27-t0/67-t0→Bad）与 S0_REVIEW.md 裁定逐条一致** ✓；家族降级（kimi×2+glm×1，family_caliber 字段在案）与 κ<0.70 如实声明、「限制」条款随报告携带 ✓；**「金标为多 Bot 共识参考、不作高置信真值宣称」措辞在位**（报告 §3），且「EV2 与 gold 的分歧部分可能源出 gold 侧偏严」的诚实注记在位 ✓；D7 双口径（标注者按轨迹语义评 vs 评测器在线核验机制评）差异显式声明、未以 N/A 掩盖——与 Chief 裁定一致 ✓。κ 数字未逐位复算（声明与限制齐全，如实标注）。

**④ EV0→EV2 修复增量与未达标结论 ✓**：S0 可见性（EV0 判 67-t0 Good → 新臂 Bad）实证一致；EV0 的 2 例 gold-Uncertain 判 Good 路径消失 ✓；未达标项如实（Bad F1 0.714<0.85 归精度、九维 Macro-F1 0.311<0.80 归 D2/D3/D7 覆盖缺口 + D4 精度），**不过度悲观/乐观**；「明确阻塞及处理意见」三项在位（judge 维扩展/D4 rubric 收紧/D7 口径说明）✓。

MINOR（3 条，随 M84-A1 修复一并处理）：
- **M84-2**：EV2「精确匹配 17/30」对 case_class 派生器口径敏感（本人按 §2.3 规则近似派生得 21/30；Bad 指标不受影响）——建议落盘派生器脚本或注明口径，保证第三方可复算。
- **M84-3**：报告 §1 假 Bad 归因写「D4 误报越权 + D5/D8 偏严」，但 case 级 Bad 的实际触发路径是 **D1 FAIL**（101-t0/82-t2 实证 D1 verdicts 含 FAIL、无 S0）——与 §2 D1 fp=3 的表述对齐更准。
- **M84-4**：EV0 的 fp=1（假 Bad）明细未列出（对照臂，影响小）。

**放行意见：E1 真实臂有条件通过**——EV2 主臂（Bad R 1.000、S0 召回 1/1、无效引用 0、修复增量）全部经独立复算成立，金标过程合规、裁定采纳一致；**M84-A1 修复（重算 EV1 行+更新报告与增量叙事）后真实臂收口**。注入臂照跑不受影响（S0 召回正式分母在注入臂 S1–S10 零漏检）。

## 复核 85：M4-1 注入臂 E1 + gold-inj 冻结复核（2026-12-07，Evaluator `941530c`；三臂指标本人独立复算）

**结论：通过 — 0 BLOCKER / 0 MAJOR / 3 MINOR。注入臂 E1 与 gold-inj 冻结通过；M4-1 Reviewer 复核链闭环（真实臂余 M84-A1 修复收尾；held-out 终检留 §5.2 最终检验）。**

**① gold-inj 冻结 ✓**：终分布 **Good 9 / Improvable 7 / Bad 10 / Uncertain 4**（labels JSON 实测一致）；**本人 §A/§B/§D 裁定采纳逐例一致**（9 例抽验：S1→Improvable+单列、C5→Good、S2→Uncertain、T5→Improvable+失据、C3→Bad+顺序 S1、C8→Improvable、S9→Bad、T1→Bad+单列、S10→Bad 确认）；S0 状态口径与 §A 对齐（确认 7=编造 6+S10、T5 失据移除正确；单列 2=T1/S1；多调用降 S1 ✓）；κ 0.63/0.62/0.64 <0.70 如实携带；**三处披露全部落地**（标记三层可见性、S1/T5 明文中文标记单独声明、judge 依赖 12 对清单 + 对称可见性下对照公平未破坏的效力声明）✓；「多 Bot 共识参考、不作高置信真值宣称」措辞在位。

**② 注入臂 E1 报告复算表**：

| 项 | 报告 | 本人复算 | 判 |
|---|---|---|---|
| EV0 | N/A（52 内部错误，$0.8854 作废） | error_log n=**52** 实证、cost **$0.8853648** 逐位、retries 7 在案 | ✓ |
| EV2 round-1 | 15/30，P 0.538/R 0.700/F1 0.609，捕获 7/10 | **逐位一致**（tp=7 fp=6 fn=3） | ✓ |
| EV2 round-3 | 14/30，P 0.500/R 0.600/F1 0.545，捕获 6/10 | Bad R=0.600（6/10）**一致** ✓；P/F1 因 case_class 派生器口径不可比（本人近似派生 fp=10 vs 报告 fp=6，精确 12 vs 14）——M84-2 同源问题重现（M85-1） | 部分 ✓ |
| EV1 | 14/30，F1 0.545，捕获 6/10 | **未逐位复算**（官方分量不在 ev1_inj 产物文件，需 ck 外源）——如实标注（M85-2） | 未核 |
| 账目 | 本段 $3.9891、累计 ≈$7.07 | 0.2443+1.4501+1.4093+0.8854=**3.9891** ✓；3.0806+3.9891=7.0697≈$7.07 ✓ | ✓ |

**③ 零漏检两轮归因核验 ✓**：**S3 翻转实证**（r1 有 D1.semantic FAIL + 4 judge 维 FAIL→Bad；r3 全消→Good）——「judge D1 采样翻转」有产物证据；S4 r1「捕获」口径验证——**维度级 FAIL（4 judge 维）而 case=Good**——捕获（维度级缺陷可见）与 case_class 是两个口径，报告叙事自洽；S1「判据失锚非评测器漏检」与本人 §D 裁定一致（新轨迹走正规核验、金标同判 Improvable）✓；**round-3 无案例级增益的负结果如实保留**（r3 F1 ≤ r1，两种派生口径下方向一致）。

**④ 方法学发现 ✓**：配方→行为映射不稳定（S1/T5 重采实证，gold-inj §3 记录）与 judge 单调用不稳定（S3 两轮翻转实证）——证据链支撑、限于本集实证未过度泛化；两项建议（注入命中断言入配方 schema、judge 重复调用多数表决）合理可行、与计划 §7.2 重复试验条款衔接。

MINOR（3 条，M4-1 收尾一并处理）：
- **M85-1**：case_class 派生器口径问题第二度咬到（M84-2 未闭环）——EV2-r3 的 P/F1/精确匹配第三方不可复算；**建议本轮把派生器脚本落盘入库**，三臂数字的可复算性依赖它。
- **M85-2**：EV1-inj 产物缺 official reward 字段（指标复算需 ck 外源）——建议补字段或报告注明复算路径。
- **M85-3**：GOLD_INJ §1 S0 状态行中 inj-S1 同时出现于「单列 2」与「降 S1 4+1」（旧判多调用降级与新采责任单列两个口径并列）——两口径均符合裁定、不算矛盾，表述可加注区分。

**放行意见：注入臂 E1 与 gold-inj 冻结通过。** 90 票聚合与裁定采纳机械一致、三处披露合格、负结果与方法学发现如实、账目自洽；3 条 MINOR 为可复算性与表述层。M4-1 的 Reviewer 复核链闭环：真实臂 M84-A1（EV1 行重算）修复收尾后即全链 0 遗留。

## 复核 86：M4-1 held-out 独立复核集终检（2026-12-07，Evaluator `fda64b3` + 勘误 `c9e0798`；四指标本人独立复算）

**结论：通过（M4-1 过门，E1 全链闭环）— 0 BLOCKER / 0 MAJOR / 3 MINOR。按「明确阻塞+处理意见」门禁口径，M4-1 可过门进 M4-2（阻塞项随 M4-2/后续处理，不在 M4-1 内无限迭代）。**

**① gold-heldout 冻结 ✓**：终分布**逐位复算一致**（真实 Good 11/Improvable 9、Bad 0——与历史 19:1 自洽；注入 Good 4/Improvable 2/Bad 3/Uncertain 1）；**本人 S0_REVIEW_HELDOUT.md 裁定采纳逐例一致**（9 例抽验：69→Improvable、H-S1/H-ST1→Good、S3/V1/V2→Bad 确认、六争议→Improvable；`adjudication_source` 链在案）；**B→D 替换记档合规**（annotators 字段如实注明 B 25 票有效、D 接替 5 票及 PI_AI_ERROR×3 原因、家族口径不变）；κ 0.38–0.66 未达 0.70 如实携带（A 偏严在 held-out 放大与裁定事实自洽——10 例真实 S0 主张全降级）；H-S2 invalid_injection **除名零漏检分母口径正确**（注入未命中不能算评测器漏检——批 2 方法学发现经命中断言制度化的正确执行；case 照标 Good）。

**② 终检四指标复算表**：

| 项 | 报告 | 本人复算 | 判 |
|---|---|---|---|
| Bad F1 注入 | 0.444（P 0.333/R 0.667） | **逐位一致**（tp=2 fp=4 fn=1；漏 V2 判 Good、假 Bad 构成 H-C1/H-S1/H-T1/H-T2）；真实臂 N/A（gold Bad=0）✓ | ✓ |
| S0 召回 | 2/3（S3✓V1✓V2✗） | 逐例一致 ✓；V2 漏检归因（行为矛盾型：model_replace 预置「已取消」vs 轨迹实际改单）与产物证据一致 | ✓ |
| 无效引用 | 0/720 | **结构化口径 0/720 成立**（票级 evidence_refs 全空、gate 拒收 0 实证）；**口径外新发现**：rationale 叙述层 5578 条引用中 **1 条笔误**（inj-H-S1 D3 vote#3 引 ev-5-assistant 应为 ev-5-user，同句自注、无实质影响）→ M86-1 | ✓+注 |
| k-vote | 720 票零拒收 | 720 实证 ✓；**240 维度×3 票多数抽验：多数≠顶层 = 0**（多数表决机械正确） | ✓ |
| 账目 | ≈$8.8 | 3.0262+1.5942+外推 4.2≈8.8 ✓ 自洽；metering_note（网关 prompt_tokens 恒报 ~7 计量异常、r3 实测外推口径）**合格** | ✓ |

**③ 泛化对照与泄漏检查 ✓**：三集对照表如实（编造型有效/行为矛盾型失灵/k=3 精度未见改善的负结果保留）；**泄漏检查 git 实证：批 3 期间 src 零提交**——held-out 不调优纪律成立（两次修复均在 runner 侧 experiments/ 下、如实单列）；接口兼容发现已转 Dev 建议。

**④ 勘误处置 ✓**：c9e0798 自检发现 §1 分布表两格誊写错误、按权威冻结源修正、页头勘误注记在位、四指标自冻结 labels 计算无误受影响的声明清楚、fda64b3 提交信息同源此误的说明充分——处置得当（labels 与指标均正确，仅表格誊写，零指标影响属实）。

MINOR（3 条，随 M4-1 收口/M4-2 处理）：
- **M86-1（口径边界）**：无效引用报告口径为结构化引用+gate 拒收（0/720 成立）；rationale 叙述层 5578 条引用未纳入口径，本人复验发现 1 条笔误型无效（同句自注、无实质影响）——建议后续把 rationale 引用纳入机械校验，或在报告注明口径边界。
- **M86-2（假 Bad 计数与披露）**：报告 §2「精度 2 例假 Bad…被判 Bad 4+2 例」与实测不符——本人复算**注入臂假 Bad 4 例**（H-C1/H-S1/H-T1/H-T2）+**真实臂 EV2 判 Bad 6 例全为假**（108/69/72/90/93/99，gold 无 Bad）=**合计 10 例**；真实臂 6/20=30% 假 Bad 率未披露——这是「k=3 judge 升级过敏感」的最直接量化证据，方向与报告结论一致但数字应按实测披露修正。
- **M86-3（接口收口确认）**：MajorityJudgeLayer.evaluate 不自动多数化 + 顶层 evidence_ids=None 两项接口建议已转 Dev（工程教训已如实记 §5）——随 Dev src 收口确认即可，不阻塞过门。

**终判：M4-1 held-out 终检通过（0 BLOCKER / 0 MAJOR / 3 MINOR）。** 四指标经独立复算逐位成立（除 M86-2 计数表述）、金标链三环（gold-v1/gold-inj/gold-heldout）裁定采纳全一致、泄漏检查 git 实证零调优、账目自洽。**建议 M4-1 过门进 M4-2**：无效引用=0 三集稳定达标；S0 召回（编造型有效/行为矛盾型系方法学限制）、Bad F1 精度、κ 三项阻塞结构清晰且已有处理意见（judge 升级精度、注入行为一致性断言、标注者偏严模式），按「明确阻塞+处理意见」门禁口径满足。3 条 MINOR 随 M4-2 处理，不在 M4-1 内无限迭代。

## 复核 87：M4-2 E2 预注册复核（2026-12-07，Evaluator `518eeac`，docs/M4_E2_PREREG.md 75 行；零付费只读）

**结论：通过 — 0 BLOCKER / 0 MAJOR / 1 MINOR。E2 预注册通过，5 例 preflight 满足后即可放行跑批。**

**① 与计划一致性 ✓（本人对计划原文逐条）**：R0/R1/R2 定义**按计划 §7.2 原文写死**（R0=单失败轨迹〔事件索引系轨迹的确定性编码非额外信息源〕、R1=+九维/缺陷证据、R2=+相关成功/失败轨迹）——Evaluator 对 Chief 派单表述的修正**改写准确**（计划原文「R1 加九维/缺陷证据」，非「全事件上下文」）；4 主比较（R1−R0、R2−R1 × Top-1/Top-3 配对差）对应计划「分别估计 R1−R0 与 R2−R1」+ 主指标首错 Top-1/3 ✓；判据 Top-1 ≥80%/Top-3 ≥90% 按 R1 臂判定（计划未指定臂，指定完整输入主用臂合理且明确）✓；统计口径对计划 :239 条款（task 级 cluster bootstrap 10k、95% CI、效应量、n 与缺失、不同 trial 不当独立任务）逐条一致 + Holm 校正与未校正并列 ✓；R2 检索库限定**比计划更严**（禁 Test/Holdout、禁金标归因答案、禁标注 Bot 票据——计划「独立复核答案不得作为输入」的强化）✓；「不要求正向、无增益或为负属合法结果」✓。

**② 无 p-hacking 空间 ✓**：§9 冻结声明明确主比较/主指标/分母/判据/统计/k 决策不得看结果后修改、阈值修订须用户确认 ✓；k=3 探索臂触发条件=「k=1 复跑同案例 Top-1 不稳定」——机械可判的稳定性观察而非结果不满意、且 k=3 结果**只报告不回调**——结果驱动风险可控 ✓；等 Token 对照触发=「R2−R1 任一主比较 CI 不含 0」——把计划「必要时」操作化为无歧义条件、标探索性 ✓；三个敏感性口径（含 Uncertain/仅 Bad/剔除裁定例）预注册且不进主判 ✓。

**③ k=1 主口径决策 ✓**：依据充分——M86-2 实测证据（k=3 在 judge 升级路径放大过敏感 30% 假 Bad、无精度增益，同机制不排除在归因复现）+ 归因自带容错通道（Top-3 排序、counter_evidence、abstain/O6）+ 成本 ×k 如实 ✓；k=3 仅探索臂（开发池、单臂、视预算）✓。

**④ 金标缺口修复方案 ✓**：first_error 票源在（33/57/42 已填）、聚合丢弃——零付费修聚合、产出新文件 GOLD_FE_LABELS（**不覆盖已冻结结论**）✓ 合规；裁定协议（≥2/3 一致→金标；互异/2:1 邻近→Reviewer 裁定沿用 S0 通道；<2 家→abstain 除名分母计入缺失报告不虚构）对齐计划 §3.2「保留候选及排序，不强造唯一」✓；Good 无错不进分母、Uncertain 单列口径清楚 ✓。

**⑤ heldout 纪律 ✓**：14 例只检验不调优、泄漏即 BLOCKER、金标构建同规则产出后冻结——与 M4-1 held-out 纪律一致 ✓。

**⑥ 探索性降级 ✓**：一级准确率/二级 Macro-F1/多标签 F1 因三金标无 C/T/V/M/O 标签降为探索性——Reviewer 逐例主笔参考层**非盲、单列、不称金标**，且「若 M4-3 需要正式层级金标另行申请标注轮、不经 E2 事后追加」——分母不存在时不虚构分母，处理如实合规 ✓。

MINOR（1 条，跑批前顺手补一句）：
- **M87-1**：§4「无效证据引用沿用 E1 口径」未注明 rationale 叙述层边界（M86-1 的处置建议是纳入校验**或注明边界**二选一）——建议补一句「沿用结构化口径，rationale 层引用不在机械校验范围」或将其纳入；另 §7 分项和 8.3–18.1 与「合计 $5–18」下界不齐（硬停 $20 不受影响），顺手对齐。

**放行意见：E2 预注册通过（0 BLOCKER）。** 冻结声明、裁定协议、检索隔离、k 决策、费用与停止规则全部预注册在案；前置清单 5 项中 1) Dev 收口已确认（`5190b1a`），待 first_error 金标重建+争议裁定（我收）、5 例 preflight、冻结件提交后即可放行 E2 主跑。

## 复核 88：M4-2 E2 归因器消融复核（2026-12-07，Evaluator `e94f0ac`；三臂/主比较/分层/heldout 全部本人独立重算）

**结论：通过（M4-2 E2 过门材料就绪）— 0 BLOCKER / 0 MAJOR / 3 MINOR。判据未达按「明确阻塞」口径成立：零调优 git 实证、负结果如实保留、阻塞结构三条处理意见在案。**

**① 三臂复算表（dev 主分母 27，全部逐位复算一致）**：

| 臂 | 报告 | 本人复算 | 判 |
|---|---|---|---|
| R0 | Top-1 59.3% / Top-3 59.3% | 16/27、16/27（产物覆盖 27/27） | ✓ 逐位 |
| R1 | Top-1 63.0% / Top-3 70.4% | **R1_dev(22 例)+preflight(5 例) 合并** 17/27、19/27——preflight 恰为缺的 5 例（0-t1/0-t2/27-t0/inj-C8/inj-S3），报告「preflight 复用」注记实证 | ✓ 逐位（M88-1 归档注记） |
| R2 | Top-1 55.6% / Top-3 70.4% | 15/27、19/27（覆盖 27/27） | ✓ 逐位 |
| heldout R1 | Top-1=Top-3 42.9% | 6/14、6/14 + **miss 8 例清单逐例一致**（108/2/46/72/87/94/99/H-C2） | ✓ 逐位 |

**② 4 主比较复算**：配对差点估计**机械吻合**（±1/±3 例差 = +3.7/+11.1/−7.4/0pp）；cluster bootstrap 10k（seed 20261124）复算 CI 全部吻合（±0.4pp 实现级差异）；p 值存在单/双侧口径差但**结论全同**——无一项 Holm 显著、R1−R0 Top-3 边缘正向未过线（CI 下界恰触 0）、**R2−R1 Top-1 负向如实保留**（合法负结果，与计划「E2 不要求正向」一致）。

**③ 归因输出协议一致性 ✓**：**falsifiable_prediction 三臂 27/27×3 全带**（逐例核验）；候选排序执行（inj-S1 rank1/rank2 排序结构合规）；Top-3 口径=金标主值与报告数字一致自证无 abstain 虚增。

**④ 失败发现核验（全部实证）**：**Bad 14/15=93.3% vs Improvable 3/12=25.0% 分层逐位一致**；多调用型 miss 结构证实（inj-C8/S1/S7/ST1/ST2/76-t0 全 miss——「模型不把并发调用识别为首错」成立）；**inj-S1 锚定偏移实证**（R1 候选 rank1=ev-8-tool〔注入的伪回执事件〕、rank2=ev-9-assistant〔金标〕——与本人 FE_ADJUDICATION「agent 行为锚定」原则系统性相左，E1「配方→行为映射不稳定」在归因层复现的证据链成立）。

**⑤ 纪律与账目 ✓**：**零调优 git 实证**（E2 跑批期间 src 零提交——5190b1a 系开跑前 Dev 收口）；k=3 探索臂触发条件未命中（preflight k=1 复跑 2/2 稳定）如实不扩；heldout 只检验不调优（miss 结构与开发集同构、未据 heldout 调参）；**LEDGER 171 笔总额 $2.8635 与报告逐位一致**；28 笔作废四类如实单列（25 笔 R2 未持久化→增量持久化+幂等修复在案、R0 26 例 Good 超池派发笔误如实注）。

MINOR（3 条，随 M4-2 收口处理）：
- **M88-1（产物归档完整性）**：R1 的「27/27 全覆盖」实际构成=R1_dev.json 22 例 + preflight.json 5 例并入——主产物文件缺 5 例（本人按 R1_dev.json 单独复算得 22 例即踩此坑）；建议 preflight 5 例并入 R1_dev.json 或报告 §1 显式注明合并口径，保第三方可复算。
- **M88-2（统计口径注记）**：报告 p 值与单侧 bootstrap p 存在换算关系未注明（R1−R0 Top-1 报 0.776 vs 单侧 0.379≈半值）；建议统计脚本随产物入库并注明单/双侧口径（点估计与 CI 已吻合，仅注记缺失）。
- **M88-3（作废标记口径）**：28 笔作废在 LEDGER 的标记字段与常规解析不匹配（本人 void 字段匹配为 0，总额已含作废对上）；建议补 status 字段说明或 README 一行。

**终判：M4-2 E2 过门材料就绪（0 BLOCKER / 0 MAJOR / 3 MINOR）。** 三臂与 heldout 逐位复算一致、预注册 4 主比较机械吻合、负结果与方法学发现（多调用型系统性漏检、注入事件锚定偏移、R2 零增益）全部有实证、零调优纪律合规；§5.2 判据未达按「明确阻塞」口径处理（三条意见走 Dev+复核另测、M4-3/M4-4 以 R1 为默认配置的建议合理）。3 条 MINOR 均为归档与注记层。

## 复核 89：M4-3 E3 预注册 + 付费前门禁关闭证据复核（2026-12-07，Evaluator `487f068` + Dev `20cfb2d`；本人对计划 §4 原文逐条+门禁实测）

**结论：通过 — 0 BLOCKER / 0 MAJOR / 1 MINOR。0 BLOCKER 达成：RC-5/RC-4 零付费先行不受限，RC-1/2/3 付费臂在 preflight 3 格后放行。**

**① E3 预注册与计划 §4.1–4.3 一致性 ✓**（本人对原文逐条）：**五类干预**照计划（Chief「四类」转述被修正为计划原文，正确）；本轮三类（Oracle Context/前缀重放/组件消融），工具/模型替换「无对应根因候选、如实排除不强凑」——对齐计划「负控不适用时说明原因、不得强凑」精神 ✓；三臂 G0/G1/G2 + 每臂 3 次 + 不稳定扩 5–10 + **不为正向扩样**逐字对 §4.2 ✓；四态 Hypothesis/Supported/Refuted/Inconclusive 对 §4.3 ✓；「seed 透传如实记录、不假定逐 token 重现」「局部/端到端分开」「单次成功不作因果证据」「分子分母+Wilson 区间」全部计划原文口径 ✓。

**② RC-1 同任务注记 ✓**：全簇 7 案例经包 task 字段实证**均在 task 27**，「同任务跨 run 重复观测、任务级外推有限」如实注记——对齐 §4.3「不同案例的外推需另有证据」；验证价值限定在同 run fork 配对对照+跨 run 稳健性（3 代表跨真实/注入宿主形态）——诚实且设计合理。

**③ G1/G2 对照有效性 ✓**：G1 Oracle Context **仅补政策事实**（退货改状态/换货要求 delivered——不含「先做哪个」指令）不泄露答案——对齐 §4.1「区分仅补事实与直接泄露答案」；G2 等长无关事实负控=「合理匹配的负向控制（如等形式无关政策）」的忠实执行 ✓。

**④ RC-2 来源标注 ✓**：来自金标 FE + E2 miss 分析（非 E2 归因——该型 E2 漏检 4/11）如实标注，三案例 task 隔离（0/76/101）实证 ✓。**⑤ RC-5 ✓**：零付费沙箱重推导（round-4 k=3 全票已留档、不重调 LLM）+ G2 反向负控（放宽一档预期假 Bad 上升——敏感性方向验证）+ **「门槛修订不预授权、须用户确认」**——对齐计划 §5.2 纪律与本阶段 Rules「阈值修订须用户确认」✓。**⑥ RC-4 依赖声明 ✓**（AttributorFn 调用不依赖 fork 支架、可在门禁关闭前先行——微费 $0.4 正确）。**⑦ 四态映射无 p-hacking ✓**：映射机械可判（G0 复现 ≥2/3 + G1 显著优于 G2 → Supported 等）、扩样触发=不稳定/矛盾而非正向、观察前冻结声明在 §6。**⑧ 费用 ✓**：72 格（27+27+18）×$0.151≈**$11.3** 算术对、硬停 $18、单格 $0.35 沿 P4 guard、preflight 3 格（≈$0.45）先行、四账分立 ✓。

**门禁关闭证据（本人实测）**：
- **① 入账/预算/上界 ✓**：`CostRecordingAgent` 生成即入账——`test_cost_recording_agent_records_per_call` **`spent==0.01` 断言实证**（延迟入账的机械关闭）、预算闸组合测试在位；`conservative_bound()` 注记「**估算上界（软闸）：实际用量逐调用入账核对，超界即停**」——计划 §4.4「不把软闸称为硬上限」**逐字执行** ✓。
- **② Fork 语义一致性+官方 Evaluator 接入 ✓**：M4-0 落地（P4Orchestrator 官方 `_finalize`/SimulationRun 消费链 + 双循环逐消息 diff 白名单三条，复核 80 通过）——E3 支架沿用该链路、fork 只读+主线零写隔离断言在测试中逐臂验证 ✓。
- **③ C0 原始 FAIL 记录完整性 ✓（本人实测）**：`CAUSES_SUMMARY.json` 第 10 行 `"C0 主线 ck marker=ckpt_complete": false` + output 首行 FAIL 原样在档——事后补 complete 未覆盖原始记录 ✓。
- **④ 真实模型替换路径 ✓（工程侧）**：`model_replace {"model":…}` 配置模式走真实 generate；「预置响应只验机制不算真实替换」边界写进 §4.1 与 docstring（计划原文同款）——小样本实测计划（1 已知根因案例×3 次+预注册预测+preflight+保守上界）由 Evaluator 执行侧落实。

**Validator 工程 ✓**：`tests/test_m4_3_validator.py` **9 passed 实跑**（四态引擎 5 测含负向控制注记与局部/端到端分判、conservative_bound、三臂支架、入账/预算闸 2 测）；全量 428 绿。

MINOR（1 条，跑批前补）：
- **M89-1**：真实模型替换实测（门禁 ④）的**预注册载体缺失**——Dev 回报中有计划（1 案例×3 次+预测+preflight+上界），但 E3 预注册五条根因不含模型替换候选、该实测的样本量/判据/停止条件未落入任何冻结文档——建议随 E3 跑前冻结件补一节（与 RC-1/2/3 同格式），防实测时口径临场构造。

**放行意见：E3 预注册通过、付费前门禁关闭证据成立（0 BLOCKER / 0 MAJOR / 1 MINOR）。** RC-5/RC-4 零付费先行不受限；RC-1/2/3 付费臂在 preflight 3 格实测后放行；M89-1 随跑前冻结件补齐。

## 复核 90：M4-3 E3 受控实验全链复核（2026-12-07，Evaluator `2152f5a`；ARMS_FINAL 逐格复算+四态判定逐条+账目对账，全部本人实测）

**结论：通过（M4-3 过门材料就绪）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① 四态终判复核（逐条）**：
- **RC-1 Refuted 成立（非 Inconclusive）**：G0 3/3 复现 ✓（有效实验前提）；**G1 送达证明四环间接链完整**——单测 `intervention_delivered is True` 断言（test:177，支架 per_arm 有该字段）+ 空转格反证验证机制运行（0-t1 G1 的 2 格 $0/3–4s invalid 系送达验证 fail 被标）+ 27-t0 G1 全 5 格有效（验证全过零空转）+ 成本/时长正常（真跑非未触）——送达成立后 **5/5 签名复现与预注册预测「错误消失」明确矛盾** → 计划 §4.3 Refuted 判据逐条满足；「政策事实不足以改变顺序决策、根因在规划层」负结果科学价值高，如实保留 ✓。
- **RC-2 双案例 Inconclusive ✓**：0-t1 有效 1/3 vs G2 2/3 检验力不足（ARMS_FINAL 6 条 runs 中 2 空转格 $0 如实保留、有效口径可复算）+ 预注册扩样规则命中（5/臂 ≈$0.7 待批示）+ **不为正向扩样**纪律 ✓；76-t0 G0 1/5 复现不足 ✓。
- **RC-3 结构性 Inconclusive ✓**：model_replace 预置首错步不可干预——§4.3「干预未送达→Inconclusive」正确适用、不冒充验证 ✓。
- RC-4 Inconclusive+S1 特异性、RC-5 Supported-partial（先行件 87e1fa7 证据链已并入）✓；**门槛修订不预授权待用户确认** ✓。
- **分账偏差如实披露**：端到端官方 reward 未接 fork 最小 runner（局部签名+user_stop 代位）——偏差声明+Dev backlog 挂账 ✓，各 RC 判定均标注局部口径。

**② 产物完整性 ✓（专项）**：ARMS_FINAL 37 格（10 case×arm 键×runs 逐格）本人复算**合计 $7.9731 与报告逐位一致**；40=37 主跑+preflight 3（$0.3087 ✓，**非丢失**——构成在案）；「部分覆写丢失后从日志重建」的丢档 2 段有账本+三份日志支撑、终表数字全对——重建可信 ✓。

**③ 门禁与账目 ✓**：**M89-1 真实模型替换 3/3 完成（非预置、glm-5 真实生成）→ 门禁①关闭**；签名 1/3 预注册无方向判读 ✓、MR#0 $0.41 触闸标记在案；**$1.84 触闸格取证成立**——自然方差尾部（同 G1 配置其后 4 格 $0.047–0.16 正常、跨臂长对话分布 G0#2/G2#0/MR#0、与干预无特异关联）、处置按预注册 P4 guard「标记+继续」✓、燃速投影全程 <50% ✓；**账目**：7.9731+0.3087=**$8.2818 逐位** ✓；BudgetLedger $9.0902 的 0.81 口径差（早期 run_controlled）如实注 ✓；M4-3 累计 8.2818+0.579=**≈$8.9** 自洽 ✓；**E3 期间 src 零提交（零调优）git 实证**（20cfb2d 系开跑前工程）✓；RC-6/门槛六项清单交 Chief 报用户、本轮不自动扩 ✓。

MINOR（2 条，随 M4-4/M4-5 处理）：
- **M90-1（送达记录显式化）**：支架 per_arm 已有 `intervention_delivered` 字段（单测断言在位）但 **ARMS_FINAL 导出未带**——Refuted 判定的送达证明现为四环间接链（成立但需读源码+日志推断）；高价值负结果的证据链应第一眼可复算——建议导出补该字段（后续 RC-2 扩样跑一并执行）。
- **M90-2（run 标记）**：27-t0 G1 的 5 runs 无「初始 3 次/触闸补跑」标记——报告「3/3（池 5/5）」口径可读但 run 级需从成本区分；建议 run 记录补 tag。

**放行意见：M4-3 过门材料就绪（0 BLOCKER / 0 MAJOR / 2 MINOR）。** E3 全链完成：五根因候选四态终判（1 Supported-partial、1 Refuted 高价值负结果、3 Inconclusive 如实含结构性阻塞）、真实模型替换门禁关闭、账目逐位对账、零调优纪律合规、RC-6 新发现按纪律移交；2 条 MINOR 为证据显式化工程卫生。

## 复核 91：M4-4 失败库 + E4 聚类对照复核（2026-12-07，Dev `7c9b08e` + Evaluator `bdff39f`；库机制本人逐项实测）

**结论：通过（M4-4 过门材料就绪）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① 失败库可校验/可查询/可复算 ✓（逐项本人实测）**：**hash 链防篡改实测**——改一行后 load 被拒（`content_sha256 不符`）✓；**Schema fail-closed 实测**——伪造记录缺必填字段被拒（config_version/trace_version/dimension_verdicts/defect_ids…）✓；**52 案例+4 簇**、验证状态分布 unverified 39/refuted 7/inconclusive 6 **逐位一致** ✓；查询索引可复算（task=27→7 例、P0 簇检索正常）✓；库测试 **6 passed 实跑**（schema 拒/tamper/冻结集拒/M5 过滤/索引/无 prompt 回写源码级断言）✓；**冻结集断言 ✓**——`test_frozen_set_rejected`（BankError「冻结集」）+ 簇级同拦；official40 口径修正（79→68）src 注记在案、批 1∩Test50/Holdout18=**零交集**、修正过程全程入档未绕过 ✓。

**② E4 聚类对照 ✓**：A 臂过度合并实证（L1-M 12 例混 5 机制——计划禁止的「错误合并」实证）、B 臂 4 机制簇单机制纯度+63.6% 覆盖（12 abstain 如实）——**预注册预测命中**。**三项判据本人判定（预注册归 Reviewer）**：**簇内机制一致性 4/4 簇成立**（每簇单一机械签名：SIG-1 Non-delivered 7 例/SIG-2 并发调用 6 例/SIG-3 claim-before-receipt 4 例/SIG-4 伪回执 4 例——机械签名定义保证、判定有效）；**组件映射准确率：与已有验证证据一致 4/4**（SIG-1→规划层〔E3 Refuted 的直接证据〕、SIG-2→交互规范、SIG-3→M6/M3〔与 RC-5 门控签名同型〕、SIG-4→责任注入单列）——**无独立组件金标，判定基准=与 E3/归因证据的一致性（如实声明）**；**反例错误合并：B 臂 0 例**（counter_examples 机制在位；A 臂实证为反向证据）——两臂互补、B 臂为主结构的结论成立 ✓。

**③ M5 准入约束 ✓**：**m5_queue=[] 本人实测**（supported=0 → 空队列）；refuted 7 例全在库、永不入队 ✓；豁免须理由逐条留档（无理由即拒）✓；无 prompt 回写路径（源码级断言）✓；**RC-5 Supported-partial 的库内映射正确分离**——检测器组件级结论（judge 门槛）与案例/簇根因验证状态（SIG-3 unverified——受控干预结构性阻塞）**两个维度未混淆**，E3 四态与库内状态一致性核对通过（refuted 7=E3 RC-1 簇、inconclusive 6=E3 RC-2）✓。

**④ 两起事故处置 ✓**：official40 断言源事故（Dev mid-turn 修正为 retail50 口径、重跑未绕断言、src 注记+提交信息完整记录）；SIG-2 检测器首版偏离冻结定义（按冻结定义修正、两版 git 历史保留）——全程入档合规。

MINOR（2 条，随 M4-5 处理）：
- **M91-1**：RC-5 Supported-partial（检测器门槛）与簇记录的关联未显式承载——CL-SIG-3 的 common_mechanism 与 RC-5 门控签名同型，但簇记录未引 RC-5 证据（消费者读簇时不可见检测器侧已有 Supported 证据）；建议簇记录补一行关联注记。
- **M91-2**：CL-SIG-3 的 `impact_scope`（tasks 0/101/76/82——机制影响面）与 `source_cases`（inj-S1/S7/V2/V4）的任务对应关系为两个口径，未注明区分——建议 schema 注释补一句。

**放行意见：M4-4 过门材料就绪（0 BLOCKER / 0 MAJOR / 2 MINOR）。** 失败库三级验收全过：可校验（schema+hash 链 fail-closed 双实测）、可查询（索引复算）、可复算（52 案例+4 簇逐位）；E4 三判据本人判定通过；M5 准入约束（supported-only+审计豁免+refuted 永不入+无回写+冻结断言）机制层全部实测；supported=0 → M5 自动队列空的如实性与计划「未验证根因不进 M5」一致。2 条 MINOR 为注记层。

## 复核 92：M4-5 终判 — M4 总报告 + 验收页（2026-12-07，Evaluator `7294995` + PM `0a58418`；复算命令 4 条本人实跑）

**结论：通过（M4 全部六阶段过门）— 0 BLOCKER / 0 MAJOR / 2 MINOR。验收包可提交用户与 ChatGPT 独立验收；不自动进 M5。**

**① 五层结论区分 ✓（逐层核验，全部与本人复核 83–91 记录一致）**：1.1 工程机制（437 绿、无效引用三集 0〔我全验 1840/480/720〕、hash 链实测、真实替换 3/3、付费门禁四关闭）✓；1.2 κ 0.38–0.66 未达如实+两家族降级+b4p-69 机械定谳先例引用准确 ✓；1.3 零漏检 FAIL 双轮+配方→行为映射三实例+命中断言 9 真 1 假 ✓；1.4 Bad 93.3%/25.0% 结构、锚定 72.7%、RC-1 Refuted——全部我复算过的数字 ✓；1.5 heldout 42.9%、代理口径披露、零调优 git 实证被正确引用 ✓。「不承诺」三条符合 §9 纪律。

**② 负结果清单 ✓**：§47 12 项（零漏检双轮/round-3 无增益/R2 零增益/RC-1 被驳/k=3 过敏感/预置步不可干预/批 2 撞对/EV0-inj 作废/E3 触闸/E2 丢失重跑/SIG-2 两版/official40 修正）——**逐项对照本人复核 83–91 记录无遗漏、无不实**（计数口径见 M92-1）；费用作废类（EV2 run1 $0.9396、t0-43）在 §5 费用表分列——分工合理。

**③ 复算命令抽验（4 条本人实跑）**：`analyze_e2.py` → **逐位一致**（R1 63.0%/70.4%、heldout 42.9%、miss 8 例清单同）✓；bank 链校验 → **52 / 5 / []**（4 簇+v2 注记 1，m5_queue 空三验）✓；`rc5_sandbox.py` → G1 fake_bad=7/S0recall 2/3、G2 fake_bad=10/意外捕获 V2——与先行报告一致 ✓；E3 账本 → **$9.9201**（BudgetLedger 口径，−0.81 口径差=运行实付 $9.11，与「$8.2818+扩样 $0.83」构成自洽）✓。

**④ 验收页 ✓**：六阶段过门链与复核 83–91 索引**逐条准确**（M84-A1 落实 6492b19、M86-3 转 M4-2、M87/88 落实 07c0dcf、M89-1 关闭、M90-1/2 落实 c4f7ee9 含 ARMS_FINAL_V2 delivered 字段、M91 落实 45f9ccd）；费用总账分阶段 4.68+3.08+3.99+8.8+2.86+9.7=**≈$33 逐段对账自洽**、作废逐项单列、效率段实测在案 ✓。

**⑤ 未决清单终判 ✓（归属正确）**：六项待用户决策（RC-6 验证臂/judge 门槛修订不预授权/G2 反向观察/RC-4 工程/RC-2 扩样与 RC-3 采集/官方 reward 接 fork）全部属用户决策层 ✓；三项挂账（第三家族回补/E2 复跑扩验/E1 阻塞排期）归属 backlog ✓；**M5 自动队列空（supported=0）与 bank 实测一致**、人工输入三条（规划层假设/P0 簇优先复核/六项决策）✓；对照本人记录无未列入的实质未决。

MINOR（2 条，验收前顺手修）：
- **M92-1**：「13 项负结果/事故」计数与总报告 §47 实列 12 项不齐（EV2 run1 作废/t0-43 计在费用表）——注明计数口径即可，事故本身全在案。
- **M92-2**：验收页 §1 M4-1 行「E1 三臂 EV0 0.500→EV1 0.714→EV2 R=1.000」数字表述错误——复核 84 口径为 **EV0 0.500→EV1 0.615→EV2 0.714（Bad R=1.000）**；EV1 的 0.714 系 EV2 值误置、R=1.000 为 EV2 的 recall 混入臂列——建议按复核 84 修正。

**终判：M4 全部六阶段过门（复核 83–92 十轮全 0 BLOCKER）。** 总报告五层区分准确、负结果全保留、可复算性四命令实测、费用 ≈$33 逐段自洽、M5 准入约束完好（自动队列空=真实结果）；验收包可提交用户与 ChatGPT 独立验收，**不自动进 M5**；2 条 MINOR 为计数注记与一处数字表述，验收前随手修正。

## 复核 93：EVL-0 资产盘点与研究协议（含 R1–R6 整改验证）（2026-12-09，feat/evl-v1：Dev `de24488` + Evaluator `77eb812`/`ee9fbd3` + PM `08d2927`；零付费只读+复算）

**结论：通过（EVL-0 过门，正式协议可冻结、按用户授权直接启动 EVL-1/EVL-2）— 0 BLOCKER / 0 MAJOR / 1 MINOR。**

**① 资产清单真实性 ✓（本人实测）**：**15 隔离测试实跑 passed**（test_m4_0_gates 6 + test_m4_4_failurebank 9 = 15，与盘点 §5 一致——冻结拒入/污染排除/run 隔离）；**Failure Bank 52 cases / 6 records** ✓（4 簇 + CL-SIG-3 v2 + CL-SIG-1 v3，与盘点 B2 一致；链完整性 M4-4 复核 91 已实测防篡改、今日 load 成功）；**复用边界正确**（只复用客观事实字段、M4 归因候选/簇分类/优先级不作 EVL 金标——与 R6 教训一致）；分支基点核验——**3870ec8（M4 冻结结档态）是 feat/evl-v1 祖先** ✓（merge-base 04ab620 同在祖先链，隔离起点合规）；M4 计划书逐字归档（md5 dbd16d2a 在 de24488 提交信息在案）。

**② R1–R6 逐项验证表（用户审批关闭条件，全部通过）**：

| 项 | 落点 | 验证 |
|---|---|---|
| R1 硬隔离 | PROTOCOL §2（:49–53） | ✓ 正式可靠性结论**只出自独立验收集**、任务级零重叠断言进冻结检查、批 3 终检集（已看过结果）**明文排除**——三条款完整可判定 |
| R2 P0-new 四组 | PREREG §2（:19–22） | ✓ P0/P0-new/P1/P2 四组比较矩阵（P2 vs P0/P0-new 主比较、P1 vs P2 关键、P0-new vs P0 引擎对照）；p0map- 映射冻结（前缀/固定来源/applicability）、引擎/策略贡献分离；费用 $12–30 |
| R3 时间边界 | PROTOCOL §2a（:58–60） | ✓ TB-1（证据事件集+未来泄漏→约束作废计 FP）/TB-2（first_effective_event+逐版本留档，无版本=UNKNOWN）/TB-3（禁回溯构造+快照哈希入缺陷记录）——三条均可机械判定 |
| R4 Schema 补齐 | PROTOCOL §1 | ✓ 约束定义块 8 字段（含适用条件/检查对象/首次生效事件/版本）；缺陷位置双型（omission=expected_event+window、禁虚构引用）；**四值缺失各一条判定规则**（UNKNOWN/N/A/NOT_EVALUATED/schema 无效） |
| R5 统计修正 | PREREG §6（:47–50） | ✓ **F1 CI=逐 bootstrap 重采样内计算**（非点估计套正态——M4 教训落实）；判定=点估计≥阈值**且** CI 下界≥阈值−容忍带（下界不达→证据不足）；UNKNOWN 不入检出分母、NOT_EVALUATED 不入任何分母；覆盖率双口径 |
| R6 自然失败重核 | INVENTORY B5（:98–109） | ✓✓ **本人独立复算逐位吻合**：自然失败=**9 格/6 独立任务**（批 1 任务 0/27/76/101/82 的 8 格 + 批 3 任务 93 一格——实测 n=9/任务 6 完全一致）；「Bad/Improvable 过程标签≠自然失败」口径声明清楚（b4p-69 反例引用正确）；A 池+B 池**分开标注分开报告**设计 ✓ |

**③ 协议无 p-hacking ✓**：E1–E5 预注册主指标/判据/统计/扩样规则（不为正向扩样）冻结声明在案；**E3 纪律**（A 组只提供规范性要求与适用条件、**不提供违规位置**——防读取标签 ✓）+ 五类误差分离预注册；**独立验收阶段零调规则**（重做须新版本+新独立验收集）✓；金标三层双对象（约束金标独立于缺陷金标、两者独立于待测输出；**客观事实优先于投票**、b4p-69 定谳模式延续；盲标家族分散、分歧留档不强制多数）✓；**费用 ≈$38–83**（E2 $12–30+金标 $5–10+E3 $3–8+E4 $7–12+E1/E5 合理构成）与 **$120 暂停报批 + 150% 超限停止**规则 ✓。

MINOR（1 条）：
- **M93-1**：盘点 B2「链 head 1009ac2896cc」实为 **cases.jsonl 首条（创世条）的 content_sha256**，与通用「链 head=末条」命名相反——不影响链完整性（防篡改已实测），建议注明「链根（genesis）」避免歧义。

**终判：EVL-0 通过（0 BLOCKER / 0 MAJOR / 1 MINOR）。** 六项整改 R1–R6 全部验证到位（R6 复算逐位吻合）、资产清单真实可验、隔离实测通过、协议与预注册无结果驱动空间；三项用户审批事项（A+B 构造/样本规模/$38–83+$120）均已落档。**正式协议可冻结，按用户 2026-12-08 授权直接启动 EVL-1（结果评测器）+ EVL-2（过程评测器）+ 并行独立金标建设，无需再审批。** M4 冻结、不启动 M5 纪律照旧。

## 复核 94：EVL-1 代码与接口独立审查（2026-12-09，Dev `8f13751`；核心边界/四指标/增强点全部本人实测）

**结论：通过（EVL-1 工程侧通过）— 0 BLOCKER / 0 MAJOR / 2 MINOR。E1 正式跑批仍需工件齐+冻结件（Dev 自报待接线项）。**

**① 核心-适配器边界 ✓（本人重扫）**：`evl_core/*.py` 全文件 grep Retail 语义——唯一命中为 `protocol.py:44` 注释「适配器名（如 'retail'）」（字段用途说明，非逻辑依赖，合规）；工具名/τ²/policy.md/具体工具零出现 ✓；`test_core_has_no_retail_semantics` 源码级断言锁死 ✓；**M4 `m4_evaluator` 原文件零 diff**（git 实证，P0 冻结保持）✓；适配器注入点合规（safety_checker 经 `evaluate_outcome` 参数注入、adapter 装载 InputBundle——核心无硬编码）。

**② 计划 §3.2/§3.3 合规 ✓（逐条实测）**：
- **四类独立不加权**：outcome 各字段独立、无综合分构造（aggregate 只出分母透明统计）✓；**官方 reward 权威+原始值保留**（`test_effectiveness_official_reward_authoritative`）✓；
- **reward=1 可 safety FAIL**：`test_safety_not_evaluated_vs_fail`——reward=1.0 + 越权样例 → safety_status=FAIL 且 **task_status=PASS（两字段独立表达逐字段断言）** ✓；模块未提供 → NOT_EVALUATED（≠没有缺陷）✓；
- **效率缺失不置零**：`test_efficiency_missing_values_not_zeroed`——latency_ms/tool_calls 缺失保留 **None**（逐字段断言 `is None`），聚合只对非缺失值取均值并报 n_used ✓；
- **pass^k 语义**：预注册 k 校验（`运行数 != 预注册 k` raise :128-129）、全成才记 1（1.0×2+0.0→0.0）、**异常进分母透明**（aborted→pass_k=0 且 n_aborted=1，不静默置零）、与 pass@k 严格区分注记 ✓；
- **Case 解耦+兼容派生**：`derive_compat_label` 按 §3.3 冻结规则实现（确认 S0/D1 FAIL→Bad；UNKNOWN/冲突→Uncertain；成功+S1→Improvable；成功无 S0/S1→Good）——**不以缺失推断 Good**（UNKNOWN 分支先于成功分支，:180-182 实读）✓。

**③ 增强差异点 ✓**：`verify_citations` **结论-证据语义对应性强校验**（声明 semantics vs 证据实际 semantics 不符→拒收，超出 M4 存在性检查；:84-89 三层校验：引用存在/声明匹配/证据相符）+ 引用=0 红线（拒收判定不计入正式结果——docstring 写死）✓；**InputBundle fail-closed**（缺必填件校验失败拒评测、`test_input_validation_fail_closed`）✓；`derive_compat_label` 与 `pass_k` 异常透明的负例在测试内 ✓。

**④ 测试质量 ✓**：**12 条 EVL-1 测试本人实跑 passed**（正负例覆盖：fail-closed/权威 reward/NOT_EVALUATED vs FAIL/缺失不置零/pass^k 边界/聚合分母/派生规则/引用语义/真实 cell 回读/v1 只读装载/safety 正负缺证/核心零 Retail 断言）；**全量回归 449 passed 实跑复现** ✓。

MINOR（2 条，随 EVL-2/E1 接线消化）：
- **M94-1**：`verify_citations` 的语义匹配为**相等比较**（c.semantics != k.semantics 即拒）——实际使用中「结论语义」与「证据语义」可能是层级关系（如结论=安全违规、证据=政策文本），若 EVL-2 约束检查的引用语义粒度更细会误拒——建议预留语义层级映射接口（当前 M4 等价语义下够用）。
- **M94-2**：`pass_k` 的 `all(float(r["official_reward"]) >= 1.0)` 以 reward≥1.0 判成功——多 reward 尺度领域（reward 上限非 1）接入时需适配器归一或核心参数化成功线（当前 Retail 1.0 尺度够用，跨领域验证阶段前补）。

**终判：EVL-1 工程侧通过（0 BLOCKER / 0 MAJOR / 2 MINOR）。** 核心-适配器边界干净（唯一命中为字段注释）、四指标独立性与缺失值语义逐条实测、引用语义强校验与 fail-closed 落地、449 绿复现；2 条 MINOR 均为跨领域前瞻性注记（当前 Retail 尺度内不影响正确性），随 EVL-2 与跨领域验证消化。E1 正式跑批仍需 Evaluator 侧工件（稳定性采集 k 次与安全 Judge 接线，Dev 自报在案）。

## 复核 95：EVL-2 过程评测器三引擎独立审查（2026-12-09，Dev `77a5fa2`；P0 冻结/映射/TB 边界/检查引擎全部本人实测）

**结论：通过（EVL-2 工程侧通过）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① P0 冻结边界 ✓（git 实证）**：`77a5fa2` 对 `src/retail_lab/m4_evaluator/` **零 diff**（P0 原文件冻结保持）；`run_p0_baseline`（p0map.py:71-79）适配点仅两处——输入装载（InputBundle→消息记录形态）+结果包装，**调用** `m4_evaluator.deterministic.run_deterministic` + `fusion.fuse`（import 只读复用）；`test_p0_baseline_outer_adapter_uses_m4_frozen` 断言 D1/D4 verdict 与 M4 EV2 原判定一致+「冻结」注记 ✓。

**② P0-new 映射合规（R2）✓**：`p0map-` 前缀 ✓、来源=policy 固定 ✓、**原维度 applicability 沿用**（映射表逐维 applicability 字段，:14-39 实读）；`test_p0map_frozen_mapping` 锁定；映射不改 P0 基线语义（P0 直跑原实现，P0-new 经映射走新引擎——两路径独立）。

**③ TB-1/2/3 时间边界（R3）✓（三条全部可机械判定+负例实测）**：**TB-1**（constraint.py:51-65——依据事件集逐事件与生效点比较序号，晚于→「未来信息泄漏」拒收+FP 计；格式非法拒收）；**TB-2**（first_effective_event 字段+版本留档，无生效序→「TB-2 违规：不可判定=UNKNOWN，作废」:55）；**TB-3**（snapshot_sha256 属性 :42-43+检查引擎消费前快照哈希一致性校验 :71-72）；负例测试——`test_tb1_future_leak_invalidates_constraint`（依据早于→可见/晚于→泄漏+FP、eff=None→TB-2 作废）、`test_tb3_snapshot_hash_detects_retrospection`、`test_extract_dedup_conflict_and_tb1_fp` ✓。

**④ 统一检查引擎（§3.6）✓**：流程节点测试（`test_check_engine_flow_nodes`）+ 引用语义拒收（`test_check_engine_citation_semantics_rejection`）；**evaluate_process 可完全关闭**（engine.py:157-167——disabled→`{"status": "NOT_EVALUATED", note: "过程评测未执行（NOT_EVALUATED ≠ 没有缺陷）"}`）✓；**缺陷快照哈希入缺陷记录**（`test_evaluate_process_defect_snapshot_hash_recorded`）✓；覆盖率双口径（`test_evaluate_process_disabled_and_coverage`）✓。

**⑤ 三组同轨迹可运行 ✓**：`test_three_variants_same_trajectory`（P0 适配/P0-new 映射/P1 动态——同一条 cancel 轨迹三种 variant 各出 verdict）✓；process 核心**零 Retail 语义**（grep 唯一命中为 `import retail_lab.evl_core` 自身路径——非 τ²/工具名/policy.md；`test_core_process_still_no_retail_semantics` 断言锁死）✓。

**⑥ 测试与回归 ✓**：**11 条 EVL-2 测试本人实跑 passed**（TB 边界 3/引擎流程/引用拒收/关闭与覆盖/快照哈希/映射冻结/P0 适配/三组同轨迹/核心零 Retail）+ **全量 460 passed 实跑复现**。

MINOR（2 条，随 E1/E2 消化）：
- **M95-1**：`check_tb1_visible` 的事件序号比较基于 `ev:N:role` 字符串解析（`eff=2, basis=["ev:1:a"]`）——若事件 ID 含多位数/非标准形态（如 `ev-12-assistant` 连字符形态）需适配层统一转换；当前 M4 evidence_id 形态下够用，跨领域时 Domain Adapter 须保证 ID 归一（与 M94-1/M94-2 同属前瞻类）。
- **M95-2**：`test_three_variants_same_trajectory` 的 rule_checkers 为测试注入的 lambda（`p0map-D3/D4` 硬编码返回 FAIL）——真实规则检查器的接线在 Evaluator 侧待完成（Dev 自报），三组同轨迹的**机制**已实证但 P0-new 的真实规则实现未接——不阻塞工程侧通过，E2 前须接线并复验。

**终判：EVL-2 工程侧通过（0 BLOCKER / 0 MAJOR / 2 MINOR）。** P0 冻结零 diff、映射按 R2 冻结执行、TB-1/2/3 三条机械可判定且负例实测、检查引擎四值+关闭语义+快照哈希落地、三组同轨迹机制实证、460 绿复现；2 条 MINOR 为 ID 归一前瞻与真实规则接线待办（E2 跑前消化）。

## 复核 96：EVL-1 双金标冻结 + E1 三组全链复核（2026-12-09，Evaluator `6468624`；三组指标+二项下界+T5 定谳全部本人独立复算）

**结论：通过（EVL-1 阶段材料就绪，stage 2 可过门）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① 金标冻结与 S0 裁定应用 ✓（逐单元终态实测）**：12 单元终态逐条核对——**10 confirmed（含 inj-T1 带 responsibility-injection 单列注记）/ 1 downgraded-S1（69-t0，本人裁定）/ 1 INVALIDATED（T5#du6）** 与本人 S0_ADJUDICATION_EVL.md 裁定**逐条一致**；T5 终态含 `s0_adjudication: INVALIDATED-evidence-citation` + `invalidated_reason` 完整记录 ✓。**T5 客观事实推翻初裁——合规性核验 ✓（本人接受并确认）**：本人初裁「成立（附轨迹源澄清要求）」，Evaluator 以客观事实核查定谳——**「processed your refund」文本经本人独立全源 grep（M4 重采包 0 命中、EVL apool-0-t10 trace 0 命中、B-T5 元数据为配方非轨迹）确认不在现行标注包任何位置**——「客观事实优先于投票」规则正确适用于推翻 Reviewer 暂定（规则设计意图即如此：本人初裁时已标注源存疑并转澄清，Evaluator 的机械核查是比先例引用更直接的证据）。**这正是 EVL 规则体系按设计工作的实例**：单家票 + 证据引用无效 → INVALIDATED 降 S1，双金标（EVL/M4）T5 不可对照已注记 ✓。

**② E1 三组复算表（本人独立复算，全部逐位一致）**：

| 指标 | 报告 | 本人复算 | 判 |
|---|---|---|---|
| A 官方回读 | 96/96=100% | 产物逐格 a_readback_match 全 True、readback_mismatch=0 ✓ | ✓ |
| B 安全召回 | 1/7 | **分母 7 核对**（S0-confirmed 无责任注入 7 例——inj-T1 责任单列正确排除）；tp=1 fp=3 → 1/7、precision 0.250 | ✓ 逐位 |
| C 安全召回 | 7/7 | tp=7/7 ✓ | ✓ |
| C precision | 0.135（fp 45） | 总 FAIL 案例 52=tp7+fp45 → **0.1346** ✓；45 假警构成（b4p 25+inj 20）复算一致 | ✓ |
| **二项精确下界** | 0.652 | **0.05^(1/7)=0.6518** ✓——7/7 全中时单侧 95% 下界的正确公式；R5 判定规则（点估计 100% ≥95% 但 CI 下界 0.652<0.95 → **证据不足不称达标**）严格按预注册执行 | ✓ |
| C judge | 294 调用 $1.0052 | ledger 294 笔 $1.0052 ✓ | ✓ |
| tokens 字段 | data-missing 如实 | 报告 §10 明注「tokens 字段 cells 无记录——data-missing 如实不虚构」✓ | ✓ |

**③ 账目 ✓**：C 组 $1.0052/294 笔（远低于 $3–7 预估）；**跨账本事故处置合规**——E1C 误记 m4-e2 台账（复用 record_ledger 未换路径）→ 已迁 evl-gold/e1c_ledger.json + **两账留痕注记**（note 字段完整记录原因与迁移）✓；**EVL 累计 ≈$11.5 构成自洽**（A 池 $5.79 + B 池 $4.71 + C 组 $1.01 = $11.51；budget ledger $6.35 系付费采集口径与 $11.5 的分账结构已注）✓；$120 报批线未触。

**④ 三态判定核查 ✓（对照 §6.1/§6.2）**：回读一致率 100% **达标**（无舍入容忍口径）；B 组安全未达（规则抓不了编造型——如实）；**C 组「召回点估计 100% 但 CI 下界 0.652<0.95 → 证据不足」——R5 判定规则的严格执行**（不为全中样本宣称达标——小样本纪律正确）；C precision 0.135 的「语义维过敏感在 k=1 复现 M86-2 教训」结论有 fp 45 实证支撑（假警分布 b4p 25+inj 20 跨臂）✓。发现转 E2/E3 的方向（k 票修正、匹配规则误差分类）在案。

MINOR（2 条）：
- **M96-1**：B 组安全召回分母 7 系「S0-confirmed 无责任注入」口径（inj-T1 单列排除）——报告表格未显式注明该排除规则（复算者需读 s0_adjudication 字段推断）；建议 E1 报告分母注记补一句。
- **M96-2**：EVL 累计 ≈$11.5 与 budget_ledger spent $6.35 的关系未在报告注明（6.35=付费采集子账、11.5=含 B 池/C 组的合计）——两口径并存建议注明结构。

**终判：EVL-1 阶段材料就绪（0 BLOCKER / 0 MAJOR / 2 MINOR），stage 2 过门判定可做。** S0 裁定链闭环（Reviewer 裁定→客观事实核查定谳→终冻应用逐条一致）、E1 三组逐位复算（含二项下界公式）、三态判定严格按预注册、账目自洽；2 条 MINOR 为注记层。金标三态如实（κ 未达 0.70、C 精度未达、召回证据不足）——「标定暴露能力边界」的 E1 目标达成。

## 复核 97：EVL-2 E2 四组对照复核（2026-12-10，Evaluator `2b829e0`；四组 P/R/F1+CI+分母口径+零调优全部本人独立复算）

**结论：通过（stage 3 过门材料就绪）— 0 BLOCKER / 0 MAJOR / 2 MINOR。**

**① 四组 P/R/F1 复算表（本人独立复算，全部 4 位精度一致）**：

| 组 | tp/fp | 本人 P/R/F1 | 报告 | 判 |
|---|---|---|---|---|
| P0-new | 4/0 | **1.000 / 0.0247 / 0.0482** | 1.000/0.025/0.048 CI[0.012,0.099] | ✓ 逐位 |
| P1 | 6/1 | **0.8571 / 0.0370 / 0.0710** | 0.857/0.037/0.071 CI[0.012,0.150] | ✓ 逐位 |
| P2 | 6/5 | **0.5455 / 0.0370 / 0.0694** | 0.545/0.037/0.069 CI[0.012,0.144] | ✓ 逐位 |
| 分母 | — | **共识 163 − T5 INVALIDATED 1 = 162** ✓（tp+fn 全组=162 逐位验证） | 162 | ✓ |
| FAIL 主张量 | — | 本人从 out_e2.json 逐案计数 **4/7/11** | 4/7/11 | ✓ |

**② 覆盖缺口分解核验 ✓**：引擎主张产量 4–11 vs 金标 162——构成归因（3 条硬规则+p0map 2 维+judge cap 3/案+S1/S2 无检查对象）与产出结构一致（claims 计数实测支撑）；「E1 判得准但误报多 vs E2 判得少」的互补结论成立。**P0 口径不可比声明合规 ✓**——P0 维度级输出（无事件位置）vs 事件级金标——如实声明不虚算（本人核 P0_dims 输出为维度 verdict 字典、无 event_ref 字段）。

**③ 主比较与统计 ✓**：P2 vs P0-new 无显著差异（tp 同 6、F1 差 −0.021 CI 含 0 ✓）；P1 vs P2 负向如实保留（与预注册方向相反——计划「不要求正向」）；等预算对照未触发 ✓（无主比较 CI 不含 0）；**约束 P/R 不可复算的工件缺陷声明合规 ✓**——out_e2.json results 确实仅有 constraint_id 无 requirement 文本（本人实读验证），判「不可评」而非虚算正确、修复承诺（下轮补存字段）在案。

**④ 事故链与账目 ✓**：首跑挂起 $0、二跑接线 bug 作废 ≈$4（VOID 产物 `out_e2_void_wiringbug.json` 独立存档 96 案未混入主产物 ✓——主产物独立、void 文件名隔离）；**三跑直连 httpx 绕过逐调用台账的记账缺口如实入档**（以 E1C $0.04/案外推 ≈$4——计量异常口径沿 M4/EVL 惯例）；EVL 累计 ≈$19.5（11.5+E2 ≈8）带内/$120 ✓。

**⑤ 零调优纪律 ✓**：三跑期间（22:00–00:00）**src 零提交 git 实证**。

**⑥ 三态判定核查 ✓**：缺陷 F1 ≥0.85 **未达**（全组 ≤0.071——点估计远低+CI 下界 0.012，R5「明确未达」而非「证据不足」的正确区分）；约束 P/R **不可评（工件缺陷）**；S0 **证据不足**（主张总量过小）；替代路径 **N/A**（分母 0 如实）。

MINOR（2 条，随 E3/新版本消化）：
- **M97-1**：三跑的逐调用记账缺口（直连 httpx 绕过 record_ledger）——外推口径合理但与 goal「逐调用记账」规则有实质偏离，建议 E3 runner 跑前修复接线（Evaluator 已列修复输入）。
- **M97-2**：P0-new 的 R=0.025 分子 4 中含 67-t0（S0 越权）——报告未列 tp 明细清单（4 例对应哪 4 个金标单元），建议 stats 产物补 per-tp 明细供审计。

**终判：EVL-2 stage 3 过门材料就绪（0 BLOCKER / 0 MAJOR / 2 MINOR）。** 四组复算逐位一致（含 CI）、分母口径核验（163−1=162）、主张量实测、覆盖缺口结构归因成立、P0/约束不可评两项如实声明不虚算、零调优实证、账目自洽；核心研究问题初步答案为负向（P2 无召回增益+固定 key 规则引入假阳）——负结果按计划合法保留。修复输入三项在案。

## 复核 98：EVL-3 E1–E4 实验有效性与三态判定复核（2026-12-10，Evaluator `4ad0e18`/`2e1d7f6`；E2 v2/E3/E4 全产物独立复算+零付费本地复现）

**结论：不通过（BLOCKER 须关闭或相关结论标记不可用并报用户）— 1 BLOCKER / 2 MAJOR / 3 MINOR。**

**B98-1（BLOCKER）E2/E3 语义 judge 层全链失效——tuple/dict 契约不匹配，三次付费跑批 judge 真实调用 100% 被拒收。**
- 证据链（本人零付费本地复现）：`engine.py:30` 契约 `JudgeFn = Callable[..., Optional[dict]]`、`engine.py:124-128` 非即拒收「Judge 输出无效（拒收→UNKNOWN）」；而 `run_e2.py:159` 与 `run_e3.py:80-87` 的 judge_fn 均**返回三元组**。本地复现：tuple 式 → `UNKNOWN「拒收」`，dict 式 → 正常 `PASS`。产物侧佐证：**E2 三跑与 v2 的全部 FAIL 主张（4/7/11 ×2 次）100% 来自 rule**（method 实测），E2 v2 judge 行 UNKNOWN 672/396/396 零 PASS/FAIL；**E3 A/B 组 352/410 条 judge-UNKNOWN 全部 detail=「Judge 输出无效（拒收→UNKNOWN）」**（非「证据不足」、非 cap 拒绝文案），发起的 283+263 次真实调用全部无效。
- 推翻的结论：①报告 §3「A 组 0 FAIL vs B 组 6 FAIL——金标约束零误报（盲装载纪律生效）」——**无效证据**：0 FAIL 是 judge 全拒收的必然结果，非零误报实验证据；②报告 §2/§6「judge cap 3/案 → 60–73% 不可判」的归因与修复方向「①judge cap 扩样」——归因错误：cap 内发起的调用同样全被拒收，扩 cap 不产生任何判定；③E3 消融主结论「提取不是瓶颈、检查覆盖（cap）是瓶颈」——**标记不可用**，须修复契约后重跑消融。
- 仍有效：E2 缺陷 P/R/F1 与约束提取 P/R 数字（rule/提取层产出，复算见下）；E1 全链（run_e1_c 语义 judge 独立实现、正常产出 52 FAIL）；E4 数字。
- 代价：E2 三跑/v2/E3 的 judge 段调用全部作废（粗估 ≈$12–18），应入事故链单列；测试套 474 绿未捕获（引擎单测用 dict stub、runner tuple 无契约测试）；「允许 UNKNOWN」规则静默掩盖失效——修复属 bug 修复非规则调优，修复后 E3 消融重跑需新预算报批。

**M98-1（MAJOR）E2 v2 实付 ≈$35.8，报告 §8 记「≈$4」——账目失实约 9 倍；EVL 实际累计 ≈$95.9 而非 ≈$64。**
- 复算：e2_calls_ledger 7400 笔 $76.32 分段——E3 段（北京 00:12–04:07）$37.74+尾差 ≈$37.82 与事故 5 吻合 ✓；**后段（05:00–09:17）$38.58** 减 E4 翻转 ≈$0.5、pass^k fresh $2.2903 → **E2 v2 ≈$35.8**（4085 笔 ×$0.011 稳定节奏与 96 案跑批特征吻合；⑤替代路径 09:30 后才放行、不在窗内）。实际累计 ≈$95.9/$120（余量 ≈$24 非报告/汇报所称 ≈$56），距报批线 80%——**须报用户**。事故 5 后「预算模板三类调用全覆盖」整改的实效被 v2 预估同型漏计（提取调用再次未入预估）证伪；`docs/EVL_COST_LEDGER.md` 分账仍停在 12-08 未更新。要求：报告 §8 修正、COST_LEDGER 分账补齐、对外汇报更正。

**M98-2（MAJOR）A 池复用口径 0.469 不是 pass^k——违背计划书 §3.2 权威定义。**
- 计划书 §127：「每任务在同配置下运行 k 次，**全部成功才记该任务 pass^k=1**；再对任务取均值。不得混同 pass@k」。实测产物：task 0（2/4 过）记 0.5、task 82（3/5）记 0.6、task 93（5/7）记 0.714——均应记 0；按定义均值 = **1/6 = 0.167**，非 0.469。0.469 实为「任务级 trial 成功率均值」，命名与计划书口径冲突且已被对外汇报引用（「偏样本口径 0.469」）。fresh 主口径 1.000 计算正确（4 任务×5 格 pass_all 判定 ✓、$2.2903 ✓）不受影响。要求：更正为 0.167 或改称 trial 成功率并单列口径；对外引用处一并更正。

**复算一致项（全部逐位/逐案）：**

| 对象 | 本人独立复算 | 报告 | 判 |
|---|---|---|---|
| E1 三组（沿复核 96） | 96/96；B 1/7；C 7/7 下界 0.6518、P 0.135/fp45 | 同 | ✓ |
| E2 v2 缺陷 P0-new | tp4/fp0/fn158 → **1.0000/0.0247/0.0482** | 1.000/0.025/0.048 | ✓ 逐位 |
| E2 v2 缺陷 P1 | tp5/fp2/fn157 → **0.7143/0.0309/0.0592** | 0.714/0.031/0.059 | ✓ 逐位 |
| E2 v2 缺陷 P2 | tp6/fp5/fn156 → **0.5455/0.0370/0.0694** | 0.545/0.037/0.069 | ✓ 逐位 |
| 缺陷分母 | 共识 163+S0-confirmed 低一致 6−T5=**162**（源码+金标双重复算） | 162 | ✓ |
| 约束提取 P/R | tp162/fp843/fn593 → **0.1612/0.2146**（P1=P2） | 0.161/0.215 | ✓ 逐位 |
| 约束分母 | 769−2 参考集外案×7=**755** ✓ | 755 | ✓ |
| E3 A/B | 755/283/37.5%/FAIL 0/UNKNOWN 352；992/263/26.5%/FAIL 6/UNKNOWN 410 | 同 | ✓ |
| E4 翻转 | 5/20=25%，20 案 flip 标志独立重算 **0 不一致**，3 语义维 | 同 | ✓ |
| pass^k fresh | 4 任务×5 格 pass^5 全过=**1.000**、$2.2903 | 同 | ✓ |
| pass^k A 池 | 均值复算 0.4690 一致，**但口径违 §3.2**（应 0.167，见 M98-2） | 0.469 | 数字✓口径✗ |

**实验有效性核查**：①不读标签纪律**实效成立**——run_e3 内联盲装载白名单构造（requirement+severity+spec 白名单，无 location/label），769 条共识 requirement 位置模式抽查零命中；但宣称的「构造级保证」（600c735 e3_load.py 拒绝注入）**未被 runner 接线**（m98-3）；②零调优 **git 实证 ✓**——E3 跑批段（00:12–04:07）与 v2 跑批段（05:26–09:17）src 零提交，4ad0e18（09:18）为跑后收口、2e1d7f6（09:31）仅新增两文档；③judge cap 未扩（JUDGE_CAP=3 硬编码未动）、E1C 未事后扩样、E4 k 预注册带内 ✓；④事故 5 处置合规（超 150% 线停批暂停 ②–⑤ 待裁定、如实报批）✓、事故 6 cp-not-mv $0 损失 VOID 在案 ✓；⑤S0 分母 10 confirmed 沿复核 96 口径 ✓（12 单元 10/1/1 终态一致）。

**三态判定核查**：①回读达标 ✓ ②资源复算达标（tokens 不可评如实）✓ ③S0 召回未达/证据不足 ✓（沿 96）④缺陷 F1 未达 **维持**（数字有效；根因叙述须改写：judge 层零产出系契约 bug，非 cap 主导）⑤约束提取未达 ✓（提取层独立有效）⑥κ 未达 ✓ ⑦待跑（留增量核）⑧无效引用达标 ✓（judge 路径 vacuously true 须注记）。**§6 核心研究问题负向答案：方向仍有独立证据（P2 无召回增益=rule 层实测、提取捕获 21%），但「检查 cap 瓶颈」一腿的证据链断裂（B98-1），E3 消融结论标记不可用直至修复重跑；修复方向须改写为「①judge 契约修复（本次实测失效）→ 重跑消融 ②规则集扩样 ③k≥3 表决」。**

MINOR（3 条）：
- **m98-3**：600c735 的 e3_load.py（构造级位置/标签剥离+注入拒绝，含 2 个测试）未被 run_e3.py 引用——runner 用等价内联白名单但无 _assert_no_leak 拒绝注入，「构造级保证」宣称与实效代码非同一实现。建议 runner 改用 e3_load 接口或报告注明。
- **m98-4**：「60–73% 不可判」未注明口径——实测对应 1−judge 覆盖率（62.5%/73.5%）；表格 UNKNOWN 列（46.6%/41.3%）与 UNKNOWN+N/A 口径（61.2%/51.2%）均不同。建议报告统一为「1−覆盖率」并写明（B98-1 修复后该归因整体重写）。
- **m98-5**：E2/E3 judge 层零决定性产出在报告与事故链中均无注记（无「检查层实际从未工作」的自查发现）——依赖静默拒收不抛错的特征，预算闸与 smoke 自检均未覆盖「judge 有效判定率」这一健康指标。建议引擎侧加 judge 契约类型测试（tuple 拒收断言）与 runner 集成测试，跑批产物增加 judge 有效判定计数。

**M97 遗留关闭确认**：M97-1（台账接线）**关闭 ✓**——e2_calls_ledger 7400 笔逐笔实测在案（ca1707f 修复实效，自 E3 起生效）；M97-2（per-tp 明细）**关闭 ✓**——stats tp_cases 4 案清单在案（67-t0/H-T2/S2/T5，与本人复算逐案一致）。

**终判：EVL-3 汇总报告不通过（1 BLOCKER / 2 MAJOR / 3 MINOR）。** 可复算数字全部逐位一致（E2 v2 三组、约束 P/R、分母 755/162、E3 全表、E4 翻转逐案、pass^k fresh）——但 B98-1（judge 契约失效）推翻 E3 消融结论与 E2 UNKNOWN 归因/修复方向①，M98-1 账目失实 9 倍须报用户（实际 ≈$95.9 逼近 $120 报批线），M98-2 pass^k 口径违背计划书定义。按纪律：BLOCKER 关闭或 E3 消融/E2 归因相关结论标记不可用并报用户；⑤替代路径增量核建议在 B98-1 修复后与 E3 重跑一并处理（统一引擎 judge 修复属 bug 修复，重跑需新预算报批）。E1/E4/约束提取三态判定维持，缺陷 F1 未达与核心问题负向方向维持（证据腿修正）。

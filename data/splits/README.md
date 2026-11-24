# data/splits — Retail 数据划分（M0-6，FROZEN）

状态：**FROZEN 2026-11-24**。用户拍板 Q4：Test = `retail_50`（n=50）。所有者：Evaluator。
`build_splits.py` 是唯一生成入口，`verify_splits.py` 是唯一校验入口；冻结后改动只能走 `docs/PLAN_CHANGES.md`。

## 1. 上游版本锁定

| 项 | 值 |
|---|---|
| 仓库 | `sierra-research/tau2-bench`（GitHub main） |
| `data/tau2/domains/retail/tasks.json` 最后修改 commit | `01e812d1d1c4df6d8d2299bf175e482527112244`（2026-03-18，τ³-bench 1.0.0 发布提交） |
| `retail/tasks.json` sha256 | `8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8`（114 个任务） |
| `retail/split_tasks.json` sha256 | `ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20`（train 74 / test 40 / base 114） |
| `data/tau2/task_subsets/retail_50.json` sha256 | `dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be`（n=50，`strategy=stratified`，`stratifier=write_profile`，`seed=42`，`created=2026-07-27`） |

实测事实（可复核）：

- Retail 共 **114** 个任务；官方 train **74** / test **40**，严格不相交。
- `retail_50.json` 与官方 train 重叠 **28**、与官方 test 重叠 **22**（28+22=50），既不是官方 test 也不是 train 子集。
- 计划 §8.1「官方冻结的 Retail 50 任务」与官方 split（test=40）不是同一集合：见 `docs/PLAN_CHANGES.md` PC-003 / `docs/QA.md` Q4。
- `retail_50.json` 自带 `frame.digest=f05763b3…` **无法用当前代码复现**（`get_dict_hash` 对 tasks 列表/id 映射/任务列表 JSON 均不匹配），冻结只以**文件 sha256** 为准。
- 已知 issue 任务 `4/5/7`（上游 open issue）全部落在 Dev；原样保留、不剔除、不改金标。

## 2. 冻结划分（frame = `retail50`）

| 集合 | n | 文件 sha256 | 用途 |
|---|---|---|---|
| Test | 50 | `f12fcb92b91c3a5688366cf93062524614d75f70df7a78cc21fb05d091c788b1` | 最终评估，封存 |
| Dev | 30 | `9681a7008d0ba5d45949e78f82bf528271363a2aee51de213e0b9584b80c75cc` | Bad Case 分析/优化 |
| Smoke | 5 | `ec1fc9aa25f4b5af2b02c9fa6724c2d86893e0469e5b3d7612e5b7c04eb53ea1` | 冒烟 + 单任务成本标定 |
| Regression | 16 | `def5df78cf255cfdb3e51cf2f7f74771b0eb8e4c251383518297925173f3d38e` | 回归门禁 |
| Holdout | 18 | `7d510ec2110c3a775b85c92f2883ba50ebe2d1c985e387747d59ee4bf11013ab` | 可选，最终报告才可启用 |

task_ids（冻结值，写死备查）：

```text
test (50): 6,8,11,13,14,16,17,18,19,21,22,23,25,26,30,32,36,38,39,40,42,47,49,50,
           52,53,56,58,59,63,64,65,66,68,70,71,74,78,79,80,83,85,86,89,97,102,104,105,107,112
dev (30):  0,2,3,4,5,7,24,27,31,43,44,46,57,61,67,69,72,76,82,87,90,93,94,96,99,101,106,108,109,111
smoke (5): 3,46,67,76,99                      # ⊂ dev
regression (16): 1,9,12,20,34,35,37,41,54,55,73,75,81,84,91,92
holdout (18):    10,15,28,29,33,45,48,51,60,62,77,88,95,98,100,103,110,113
```

关于 `strata` 字段（重要）：各集合 JSON 里的 `strata`（如 test 的 `multi: 17`、`address_only: 1`、`exchange_only: 10`、`return_only: 9`、`modify_items_only: 6`、`no_write: 4`、`cancel_only: 2`、`payment_only: 1`）是**本地粗分类器**口径，只按金标动作名分 8 类，用于 Dev/Regression/Holdout 的分层抽样与可复现；它与上游 `retail_50.json` 的 `strata`（`stratifier=write_profile`，键形如 `exchange_delivered_order_items/1`，即「动作 / 写操作数」）**不同源、不可互换**。task_ids 未变，冻结口径只认 task_ids 与文件 sha256；不要把本地 `strata` 当上游元数据引用。

`smoke.json` 现带 `status` 字段（2026-11-24 补，此前缺失）；重生成后只有 `smoke.json` 与 `manifest.json` 变化，其余四个集合文件逐字节不变（test `f12fcb92…`、dev `9681a700…`、regression `def5df78…`、holdout `7d510ec2…` 均与冻结值一致）。

互斥与合并规则：

- Test / Dev / Regression / Holdout 两两不相交，并集 = 114 个任务（不重不漏）。
- Smoke 是 Dev 的 5 条子集（用户指定）；若分析时剔除 Smoke，必须在报告中声明，分母随之变化。
- Test 封存：不做任何优化、不用于调参；其余集合不得含 Test 任务。
- Holdout：可选、任何开发/调参/优化不得使用，只在最终报告启用（若启用则报告里写明）。
- 已知 issue 任务 `4/5/7` 全在 Dev，失败归因时人工标注，不计「模型错误」。

## 3. `official40`（BACKUP-ALTERNATIVE）

Test = 官方 test 40，Smoke 5（`46,63,67,76,99`）/ Dev 30 / Regression 39，`manifest.json` 标 `status=BACKUP-ALTERNATIVE`、`frozen=false`。
**只作备份，不参与任何实验、不得删除**；如未来改口径需走 `docs/PLAN_CHANGES.md`。

`official40` 的其余 64 条（其 Dev 30 / Regression 39，以及 Smoke 5）同样是备份语料：**不得用于开发、失败分析、调参或优化**。若确有需要读取/比对（例如做划分口径对照），必须先在本轮记录里说明用途，并在 `docs/PROGRESS.md` 留痕（日期、任务、用途、是否影响结论），且不得因此改动 `retail50` 的冻结结果。

注意：**它不是干净备选**。在 `retail50` 口径下被开发接触的 64 条中，有 18 条属于官方 test（retail50 的 dev 8 条、regression 3 条、holdout 7 条）；且 official40 的 test 含已知 issue 任务 `5`。若未来改用 official40，这 18 条不能再当作「未接触的 Test」。

## 4. 生成与校验（确定性）

```bash
python3 data/splits/build_splits.py --frame retail50 \
  --tasks <upstream>/retail/tasks.json --split <upstream>/retail/split_tasks.json \
  --subset <upstream>/task_subsets/retail_50.json
python3 data/splits/verify_splits.py --tasks <upstream>/retail/tasks.json \
  --split <upstream>/retail/split_tasks.json --subset <upstream>/task_subsets/retail_50.json
```

2026-11-24 实际输出：

```text
retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes
official40 [BACKUP-ALTERNATIVE]: test=40 dev=30 regression=39 smoke=5 union=114 disjoint=yes (0 overlapping pairs)
hashes:
  tasks.json     8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8  (114 tasks)
  split_tasks    ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20
  retail_50      dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be
ALL CHECKS PASSED
```

`verify_splits.py` 额外强校验（2026-11-24 补，任一不满足即非 0 退出）：

- (a) 三个输入文件**实算 sha256** 必须等于 `manifest.source.{tasks_json_sha256, split_tasks_json_sha256, subset_json_sha256}`。`manifest.source` 里的路径只是生成时用的历史路径（当前为 `/tmp/...` 与本地镜像），**路径不构成校验契约，契约是 sha256**（路径只是历史记录）；换机器只需给同哈希的输入文件。
- (b) `retail50` 的 `manifest.decision.approver == "user"` 且 `decided_at == "2026-11-24"`，否则视为未获用户批准、不得当冻结件使用。
- 负向测试（已跑）：改 `decision.approver=pm`/`decided_at=2026-11-23` → FAILED（exit=1）；给 tasks.json 末尾加一个空格 → 哈希不匹配 FAILED（exit=1）；把 test 的 `6` 强行塞进 dev → `disjoint=no (1 overlapping pairs)` + `test ∩ dev = ['6']`，exit=1。

规则（`build_splits.py` v2.0.0）：

1. Test 按口径原样复制，不改 ID。
2. 分层键由**金标动作名**粗分：`exchange_only / return_only / cancel_only / modify_items_only / address_only / payment_only / multi / no_write`；只读动作名，不读动作参数与 expected communicate 文本。
3. Dev / Regression / Holdout：从非 Test 池（64 条）按分层比例用「最大余数法」依次分配 30 / 16 / 18，层内按 `sha256("retail-split-v1:"+id)` 排序。
4. Smoke：从 Dev 的 30 条中按五个类别各取 1 个（exchange/return/modify_items/cancel/no_write），层内 sha256 最小者，排除已知 issue 任务。
5. 重跑时五个集合文件必须**逐字节一致**（已做 diff 校验）；`manifest.json` 含 `generated_at` 与输入绝对路径，跨路径重建会不同，比较时只看其中的集合 sha256。

## 5. 与评估口径的衔接

数据划分只定义分母；三层可复算性（①确定性评估 ②缓存评分复算 ③LLM Judge 重评翻转率）见 `docs/EXPERIMENTS.md`。任何报告数字必须带：frame、集合名、n、是否含已知 issue 任务、是否剔除 Smoke。

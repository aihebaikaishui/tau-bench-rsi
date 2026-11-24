# data/ — 数据集与划分

状态：**FROZEN（2026-11-24，Q4 已拍板：Test = retail_50）**。所有者：Evaluator。
细节与完整证据见 [data/splits/README.md](splits/README.md)；本文件只做入口说明。

## 1. 上游来源与锁定

| 项 | 值 |
|---|---|
| 仓库 | `sierra-research/tau2-bench`（GitHub main） |
| `retail/tasks.json` 最后修改 commit | `01e812d1d1c4df6d8d2299bf175e482527112244`（2026-03-18） |
| `retail/tasks.json` sha256（n=114） | `8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8` |
| `retail/split_tasks.json` sha256 | `ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20` |
| `task_subsets/retail_50.json` sha256 | `dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be`（n=50） |

`retail_50` 与官方 train 重叠 28、与官方 test 重叠 22，因此「官方 50 冻结集」≠ 官方 test 40；
冲突见 `docs/PLAN_CHANGES.md` PC-003、`docs/QA.md` Q4。其自带 `frame.digest` 不可复现，冻结只认文件 sha256。

## 2. 冻结划分（frame = `retail50`，唯一实验口径）

| 集合 | n | 说明 |
|---|---|---|
| Test | 50 | 封存，只做最终评估，不用于优化 |
| Dev | 30 | Bad Case 分析与优化 |
| Smoke | 5 | Dev 的 5 条子集，冒烟 + 单任务成本标定 |
| Regression | 16 | 候选版本回归门禁 |
| Holdout | 18 | 可选，任何开发/调参/优化不得使用，只在最终报告启用 |

official40 为 BACKUP-ALTERNATIVE：其中 18 条官方 test 任务在 retail50 口径下会被开发接触（dev 8 / regression 3 / holdout 7），改口径时不能算未接触。

产物：`data/splits/retail50/{test,dev,smoke,regression,holdout}.json` + `manifest.json`（含各文件 sha256、脚本版本、上游 commit）。
`data/splits/official40/` 保留为 **BACKUP-ALTERNATIVE**（Test=官方 test 40），不参与实验、不得删除。

## 3. 互斥规则（硬约束）

- Test / Dev / Regression / Holdout 两两不相交，并集 = 114 个任务（不重不漏）。
- Smoke ⊂ Dev（用户指定）；分析中剔除 Smoke 必须在报告里声明。
- Test 封存：不做任何优化、不用于调参；其余集合不得包含 Test 任务。
- **禁用 `--num-tasks 5`；冒烟必须 `--task-ids` 从非冻结任务取（当前 `3,46,67,76,99`）。** 原因不是随机取样，而是**确定性取当前列表前 N 条**且跨模式落点不同、不受控：`--benchmark text` 下前 5 条 = `6,8,11,13,14`（**在本 frame 中属 Test**；这 5 条原属官方 train，是 retail_50 与官方 train 重叠的 28 条之一），`--benchmark none` 下前 5 条 = `0,1,2,3,4`（本 frame 中属 Dev/Regression、不落 Test，但含已知 issue 任务 `4`）。注意本 frame 的 Test = retail_50（50 条），**不是**官方 test 40。依据 `runner/helpers.py:97 tasks[:num_tasks]`、`runner/presets.py:297 selected_ids[:template.num_tasks]`。
- 报告数字必须写明 frame、集合名、n、是否含已知 issue 任务（`4/5/7`，均在 Dev）。
- 冻结后改动只能走 `docs/PLAN_CHANGES.md`；`manifest.source` 里的路径只是生成时的历史路径，**路径不构成校验契约，契约是 sha256**。
- `verify_splits.py` 强校验：输入文件实算 sha256 必须等于 `manifest.source.*_sha256`；`retail50` 还要求 `decision.approver=="user"`、`decided_at=="2026-11-24"`；任一不满足即非 0 退出。

## 4. 脚本用法

```bash
# 生成（retail50 唯一口径；集合文件重跑逐字节一致，manifest 的 generated_at/绝对路径会变）
python3 data/splits/build_splits.py --frame retail50 \
  --tasks <upstream>/retail/tasks.json --split <upstream>/retail/split_tasks.json \
  --subset <upstream>/task_subsets/retail_50.json

# 校验（tiling / 互斥 / smoke⊂dev / 冻结 sha256，输出 ALL CHECKS PASSED）
python3 data/splits/verify_splits.py --tasks <upstream>/retail/tasks.json \
  --split <upstream>/retail/split_tasks.json --subset <upstream>/task_subsets/retail_50.json
```

## 5. 目录

- `splits/`：生成/校验脚本、retail50 冻结产物、official40 备份、详细说明。
- `calibration/`：预留，M1 前单任务成本标定产物（暂空）。

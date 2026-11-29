# M3-6 复现材料（Dev 交付，2026-11-29）

零付费整理；全部命令实跑于本仓库，产物哈希以本文件为准。

## 0) 版本锚点

- HEAD（rollout 执行时）：`03a170db03d4cd099161c0451c332b72fdfe4a4b`（Reviewer 复核 65 提交）
- C1 core commit：`50bf8d1`（`experiments/m3-5/run_group.py:83` `C1_CORE_COMMIT="50bf8d1"`；M3-6 跑批期间 src/tests 零改动）
- 当前 HEAD（本文件落笔时）：`b48d6ad`（M3-6 九维入库提交）
- 任务集：`data/splits/retail50/devreg46.json`（FROZEN，sha256 `686e5da420170eb9a831fb3297a88ad958443e6cc8faa84b1f34b30849cbf21a`，46 条，与 B4 devreg rollout 同集同序）

## 1) 产物哈希（shasum -a 256 实跑输出）

```
9761a07db825e4270a255a5b940d904d0625c020dd62e82d1889a63f9bb0f597  experiments/m3-6/20261129T001552Z-m3-6-c-nine-dim.json
6ff9f5185af297b7a59901a28f2a5176dfa4cd3202e46572d462958607044f84  experiments/m3-6/trace.jsonl
38f42529b1c52c72cd1ab9e2aa9fdd4ce1e02530015f936aa6681d420ae7fce9  experiments/m3-6/nine_dim_c.json
4f7fecb04c526f6dd8ca5aa593e0c1ccc513bddc39d2e6dcee6205500625c148  experiments/m3-6/trace_records_export.json
686e5da420170eb9a831fb3297a88ad958443e6cc8faa84b1f34b30849cbf21a  data/splits/retail50/devreg46.json
60cffde809a0ae2084a5639eaa52d819d7d574d4756bab24280062ff670e84c4  cells 目录聚合哈希（46 行清单的 sha256，见 cells_sha256.txt）
```

逐格 cell 哈希清单：`experiments/m3-6/cells_sha256.txt`（46 行，`sha256  cells/<file>` 格式）。
状态目录（bridge per-(task,trial) 持久化）：`experiments/m3-6/state/20261129T001552Z-m3-6-c-nine-dim/`（84 文件；不入库）。
frozen：M3-6 runner 不产 frozen.json；frozen 锚 = 上述 devreg46.json（FROZEN）+ 版本锚点（HEAD/C1 commit）+ run json 内 `head` 字段。

## 2) 复现命令（key 一律走环境变量，不落文件）

```bash
# 46 格 rollout（默认 dry-run 不付费；--paid 才真跑）
env KARE_GATEWAY_KEY="$KARE_GATEWAY_KEY" \
  .venv/bin/python experiments/m3-6/run_nine_dim.py            # dry-run（零付费 preflight/预估）
env KARE_GATEWAY_KEY="$KARE_GATEWAY_KEY" \
  .venv/bin/python experiments/m3-6/run_nine_dim.py --paid      # 付费 46 格（批硬停 $10.2）

# 46 条九维 judge（K3.1/3072、prompt m2-nine-dim-v1）
env KARE_GATEWAY_KEY="$KARE_GATEWAY_KEY" \
  .venv/bin/python experiments/m2-5/nine_dim_m2.py --arm C --dry-run --cap-usd 1.7   # 零成本计划
env KARE_GATEWAY_KEY="$KARE_GATEWAY_KEY" \
  .venv/bin/python experiments/m2-5/nine_dim_m2.py --arm C --execute --resume --cap-usd 1.7  # 付费
```

## 3) (task,trial) 与 B4 46 条逐对一致（核对脚本与结果）

脚本（零成本）：cells/ 46 格 (task_id, trial) 排序后与
`experiments/m2-5-b4-rollout/trace.jsonl` 的 46 条 reward 记录 (task_id, trial) 排序比对：

```
cells pairs: 46 unique: 46
B4 pairs: 46 unique: 46
identical (task,trial) multiset: True
set == devreg46: True
```

（执行顺序另经 log `cell X:0 start` 序列与 trace 首现顺序双重核验，均 == devreg46 spec 序。）

## 4) src/tests 漂移检查

```
$ git diff 03a170d --name-only -- src tests
（空输出，退出码 0）
```

M3-6 跑批期间 src/ 与 tests/ 零改动；HEAD 变化仅为 experiments/docs（`59fe0d5`、`09ae8a3`、`b48d6ad`）。

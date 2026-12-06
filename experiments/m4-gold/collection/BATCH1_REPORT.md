# M4-1 批 1 B4+ 采集报告（30 格，2026-12-06）

- 依据：COLLECTION_PREFLIGHT.md（Chief 过目批准）；正式链路 P4Orchestrator + run_simulation；DEV-DEV 10 任务 × 3 trial。
- **实花 $4.6791（604 笔）**：cells 30 格 $4.6455 + 作废单列 $0.0337（t0-43 中断部分 + 3 条 preflight 探测腿 ≈$0.0001）。批硬停 $8.0 未触（调用前闸全程生效、断点续账）；**零 guard 触闸**（max 单格 $0.2824<0.35、41 调用<80、103.9s<1200s）。

## 逐任务 reward（trial 0/1/2）

| task | t0 | t1 | t2 | 历史 B4（m2-5, trial0） |
|---|---|---|---|---|
| 7 | 1.0 | 1.0 | 1.0 | 0.0（翻覆，与 P4 观察一致） |
| 27 | 0.0 | 0.0 | 0.0 | 0.0（稳定失败） |
| 57 | 1.0 | 1.0 | 1.0 | 0.0（翻覆） |
| 76 | 0.0 | 1.0 | 0.0 | 0.0（任务内方差） |
| 82 | 1.0 | 1.0 | 0.0 | 0.0 |
| 0 | 1.0 | 1.0 | 0.0 | 1.0 |
| 24 | 1.0 | 1.0 | 1.0 | 1.0 |
| 43 | 1.0 | 1.0 | 1.0 | 1.0 |
| 67 | 1.0 | 1.0 | 1.0 | 1.0 |
| 101 | 0.0 | 1.0 | 1.0 | 1.0 |

成功 22/30。任务内 trial 方差与历史翻覆是真实模型非确定性的直接证据（如实报告，不作结论；3 trial 不当独立任务，统计按任务级配对——预注册不变）。

## 验收（COLLECTION_PREFLIGHT §5 全过）

1. 30 格官方 reward + reward_info 全分解逐格在案（cells/）；全部 USER_STOP 正常终止；
2. 联合完整性：30 条在线 trace `--v2-online-only` 全部 **RESULT PARTIAL（10 PASS / 3 GAP / 0 INCONSISTENT）**——3 GAP 均为已知挂账型（④⑤⑥），无新增缺口；
3. ck 30/30 `ckpt_complete`（修复后核验；C0 教训已内建 driver）；
4. 分账/台账闭合（见上行实花拆解）；trace 按 run_id 分文件（重跑零 append，P4 教训生效）。

## 作废与事故单列（全透明，数据零覆盖）

1. **目录层级 bug**：driver 初版 `parents[1]` 误指 m4-gold 根（应 collection/）——批产物先落根目录、跑完后整体搬入 collection/，**数据有效仅层级差一级**；已修（现 `parent`），后续批次不再发生。
2. **t0-43 中断作废 ≈$0.034**：网关 Bedrock 瞬时 SSL EOF 连续 2 次（先 K3 后 GLM-5 路由）→ ABORT_INFRA 停批（停止条件正确执行）；部分 trace `20261206T030255Z39a6-b4plus-43-t0.jsonl` **单列不进任何分析**；网关复常后续跑，t0-43 fresh 重跑完成（$0.2019，reward 1.0）。
3. 本人 11:08 一次独立 preflight 测试向批台账多记 1 条探测腿（≈$0.0001，含在残差中）。
4. 本人首版验收脚本 root 传错一层，在 ck/ 根建了 30 个**空壳**目录（无 marker 无数据）——已全部删除，核验后 30/30 正常。

## 产物

`experiments/m4-gold/collection/`：cells/ 30、traces/ 31（30 有效 + 1 作废单列）、ck/ 30 套 complete、budget_ledger.json、BATCH1_STATUS.json（BATCH1_DONE）、BATCH1_ABORT_t043.json（事故证据）、run_collection.py。

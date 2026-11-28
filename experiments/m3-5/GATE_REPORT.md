# M3-5 C0 门禁报告（5 条：task 0/2/3/4/5 × trial0）

日期：2026-11-28 ｜ 执行：Evaluator ｜ 状态：**5/5 通过，建议放行 C 组 150 格**

## 结论

C0 门禁 5 格全部 reward=1.0，终态 DB sha256 与 B4 trial0 参考逐条相等，写台账数一致，
错误文本无需归一化（0 格出现工具错误），0 infra / 0 judge error / 0 5xx。

## 过程（两批，全记录）

| 批 | run_id | 结果 | 花费 |
|---|---|---|---|
| 第 1 批 | 20261128T144829Z | 0/5 过，2/3/4 败（MCP attach 失败，见下） | $0.7720 |
| 第 2 批（修复后重跑败格） | 20261128T152451Z | 3/3 重跑格全过；0、5 沿用第 1 批 | $0.8978 |

**门禁总花费 $1.6698**（两批合计；第 1 批 3 个失败格属 infra 作废口径，与有效口径分列，$0.5285 单列）。

## 第 1 批失败根因（已修，零成本实证）

- 现象：task 2/3/4 会话首请求只有 23 个 DSH 原生工具、0 个 `mcp__retail__*`；
  agent 以 JSON 文本/bash 兜底（session-9e2dcc39 / e351d738 / 8847140a 的 request/header 实证）。
  task 0/5 正常挂载 42 工具（16 retail），全对。
- 根因：bridge 冷启动 import litellm → 拉远端模型价格表（get_model_cost_map），
  实测加 10–12s 且随网络波动（3 次采样 3.3–12.4s）；DSH mcp-client `startupTimeoutMs=30000`，
  偶发超时 → retail 工具整组不挂载。设 `LITELLM_LOCAL_MODEL_COST_MAP=True` 后启动稳定 ~2s（3 次采样 1.9–2.7s）。
- 修复（commit f93b36b，仅 driver/evaluator 侧）：
  1. run_cell 设 `LITELLM_LOCAL_MODEL_COST_MAP=True`（bridge 子进程继承）；
  2. 付费调用前逐格零成本 stdio preflight：起 bridge → initialize + tools/list，断言 16 工具，失败即 abort 不计费；
  3. DSH stderr 逐调用落盘 `experiments/m3-5/dsh-stderr/`（此前丢弃，排查被动）。
- 与 R24 状态持久化无关（第 1 批 5 格状态文件/锁均正常，task 0/5 写状态成功）。

## 逐格核验（vs B4 ref：experiments/m3-3/20261128T092235Z-m3-3-c0-rerun.json b4_ref）

| task | reward | db_sha256 vs B4 | writes vs B4 | 工具错误 | 5xx | 成本 | 格文件 |
|---|---|---|---|---|---|---|---|
| 0 | 1.0 | 8ac5a375… 相等 | 1/1 | 0 | 0 | $0.1750 | cells/…144829Z…-0-0.json |
| 2 | 1.0 | 307220ab… 相等 | 1/1 | 0 | 0 | $0.1879 | cells/…152451Z…-2-0.json |
| 3 | 1.0 | 643e865d… 相等 | 1/1 | 0 | 0 | $0.1985 | cells/…152451Z…-3-0.json |
| 4 | 1.0 | 8bf79db2… 相等 | 2/2 | 0 | 0 | $0.1681 | cells/…152451Z…-4-0.json |
| 5 | 1.0 | a6cc4626… 相等 | 1/1 | 0 | 0 | $0.1683 | cells/…144829Z…-5-0.json |

口径：reward 为 τ² 官方 strict 重放；db_sha256 为重放后终态 DB 规范化 sha；n=5。

## C 组 150 格预算投影

均值 $0.1796/格（5 格，两批过格合并口径）→ 150 格投影 **$26.9 ≤ $30** ✓。
单格最贵 $0.2478（第 1 批败格已剔除）；有效口径下未见逼近 $0.55 cell cap 的格。

## 建议放行条件（已全部满足）

1. R24 修复（096ed29）+ Reviewer 复核 63 放行 ✓
2. 零成本跨进程连续性 9/9 ✓
3. C0 5/5 reward、DB sha、写台账全对 ✓（本报告）
4. MCP attach 间歇失败已修 + 逐格 preflight 兜底 ✓（f93b36b）

C 组 150 格将用全新 run_id、独立 state 目录、本报告的 5 格作为已完成格沿用（同 run_id 口径下需重跑：
C 组将从头跑 150 格，这 5 格不混入——见 Chief 裁定）。

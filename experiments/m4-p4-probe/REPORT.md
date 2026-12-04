# M4 P4 真实模型探针报告（D2 · Evaluator 执行）

- 日期：2026-12-04；付费已批（$2.4–3.6 区间/硬上限 $5.0），全程调用前预算闸生效。
- 实花：**$2.3711**（283 次调用；含作废 $0.2878 单列，见 VOID_NOTE.md）——低于预估区间下沿，未触任何批量闸。

## 1. 逐格结果（5 任务 × 双臂 × 1 trial，正式链路 P4Orchestrator + run_simulation）

| task | B4 reward | B4+ reward | 历史(m2-5) | 判 |
|---|---|---|---|---|
| 101 | 1.0 | 1.0 | 1.0 | 一致 |
| 27 | 0.0 | 0.0 | 0.0 | 一致 |
| 37 | 1.0 | 1.0 | 1.0 | 一致（judge 各 1 次调用，两臂同） |
| 57 | **1.0** | **1.0** | 0.0 | **偏差→归因 A**（见 §5a） |
| 7 | **1.0** | **1.0** | 0.0 | **偏差→归因 A**（见 §5a） |

单格 guard：b4-27 触 45 调用闸（55 次），Chief 裁定判采样方差、调用闸上调 60 后续批；其余 9 格无触闸（成本 max $0.3362<0.35、墙钟 max 144s<900s）。

## 2. 五项验证重点逐项判定

| # | 重点 | 判定 | 证据 |
|---|---|---|---|
| ① | 正式链路兼容 | **过** | 10/10 格经 build_text_orchestrator+P4Orchestrator+run_simulation 官方评估出 reward（reward_info 全分解逐格在案）；judge 路径实测（37 两臂各 1 次）；最终批 0 infra（2 次作废已单列） |
| ② | B4/B4+ Harness 开销（用户口径） | **过** | 任务内配对 Δh：[+8.64, −28.19, −2.31, +1.06, −4.09]s；**点估计 = −21.3%**（门槛 <+10% 增幅，负值通过）；LLM 耗时已单独分账（llm_traj_s/llm_judge_s）。诚实注记：n=5 无 CI，Δh 方差由采样驱动的轨迹长度主导（尤其 27：55 vs 29 调用），门槛方向成立但精度低——8–12% 边界带规则未触发（点估计远离边界）。成本侧 mean Δ=−$0.039（无结构性增加） |
| ③ | 可观测性 | **过（带 2 条注记）** | 4/5 干净在线 trace 判据 0 INCONSISTENT（①②③④final-sha 全 PASS，GAP 仅限已挂账 ④⑤⑥）；注记 A：**b4plus-101 在线 trace 被作废首跑 append 污染**（两次 run 同文件→call_id 撞键，判据正确抓出，该 trace 单列作废、判 1 INCONSISTENT 归因于探针工件而非实现——emitter 按 run 分文件属 driver 改进项）；注记 B：⑦ evaluation/⑤ verification 在在线路径按 P0 声明为记录级证据边界（evaluation 归 v1 路径），本探针 driver 未捕 v1 trace、全 schema 完整性留待补 v1 落盘后复验 |
| ④ | Checkpoint/Replay/Fork | **过（带 1 条注记）** | replay 从 initial 重放 8 次工具调用 == 终局 ck sha（`a2ddef7b…`）；fork-from-complete 只读通道 + 主线 ck/marker 零写（4 次 fork isolation_ok）；step 级 ck 全程落盘。注记：driver 初版经 run_simulation 未收 `ck.complete()`（marker 停 pending，防重复计费保护未闭环）——5 格事后补 complete、driver 已修；探针期间无 resume、无双重花费 |
| ⑤ | 四类根因验证各一次 | **过** | task 27（唯一在跑真实失败，b4plus 有 ck）：①Oracle 注入进轨迹且前缀=锚点；②无干预 fork 前缀逐条一致；③工具结果替换（通配+once）进 fork 轨迹、主线 trace 无；④模型替换预置输出进 fork 轨迹、主线无。真实模型非确定性下按可判定判据全过 |

## 3. reward 偏差归因（§5a 流程，零成本轨迹对照）

| task | 臂 | 历史 reward/term | 探针 reward/term | 轨迹 diff 要点 | 定性 | 处置 |
|---|---|---|---|---|---|---|
| 57 | b4（b4+ 同） | 0.0/user_stop | 1.0/user_stop | 历史：用户同意整单取消→**执行了 cancel_pending_order**；探针：用户要求退到 gift card→agent 依政策拒绝→**未执行取消**、用户接受。分叉点在 user sim 轮次采样，两臂行为均合法且政策正确 | **A 采样随机性** | 不作架构缺陷；双臂一致（1.0/1.0）排除 B4+ 因果 |
| 7 | b4（b4+ 同） | 0.0/user_stop | 1.0/user_stop | 历史：用户坚持换两件→双件 exchange 后 0 分；探针：用户最终选择只换 desk lamp→单件 exchange→1 分。同为 user sim 轮次分叉 | **A 采样随机性** | 同上 |

边界声明：两任务历史各仅 1 条轨迹（devreg46），A 档判定依据=轨迹内证据（工具序列同构/行为合法/政策正确）+双臂一致，非历史分布。

## 4. 预算与台账

- 实花 **$2.3711**（283 调用）：基线双臂 10 格 $1.67 + causes 4 次 fork $0.30 + judge 2 次（37 两臂）+ preflight 探测腿 ≈$0.0002 + 作废 $0.2878（101-b4 driver 序列化 bug $0.2093、101-b4plus 网关瞬时 BadGateway $0.0785）。
- 调用前闸全程生效（台账断点续账、fork/judge 同账）；无 HARD_STOP。

## 5. 未测与改进项（不阻塞验收，转后续）

1. 探针 driver 未捕 v1 trace → 全 schema completeness（⑤verification/⑦evaluation）本探针未复验；改进：run_cell 增 v1 记录落盘或接 gateway capture。
2. 在线 emitter 按 run 分文件（作废重跑不 append 同文件）。
3. run_cell 收 `ck.complete()`（已修）。
4. M4 正式研究方案由用户与 ChatGPT 讨论后另行启动（本报告不触发）。

## 6. 产物清单

`experiments/m4-p4-probe/`：cells/ 10 份逐格 JSON（reward/termination/分账/成本/调用数/轨迹摘要/reward_info）、traces/ 5 份 b4plus 在线 v2 trace（101 单列作废标注）、ck/ 5 个 b4plus step 级 ck（complete）、budget_ledger.json、PROBE_STATUS.json（BASELINE_DONE）、CAUSES_SUMMARY.json（9 项判定）、VOID_NOTE.md（作废 + guard 口径变更）、run_probe.py / run_causes.py（driver，可复核）。

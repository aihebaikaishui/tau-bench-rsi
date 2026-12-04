# M4 P4 真实模型探针报告（阶段验收版）

- 日期：2026-12-04；执行 Evaluator（付费已批：$2.4–3.6 区间/硬上限 $5.0）；Reviewer 抽查复核 81（0 BLOCKER / 0 MAJOR / 3 MINOR，本报告已处理）。
- 定位回顾：小规模真实模型**工程验收**（非研究对比）；5 代表任务 101/27/37/57/7 × B4/B4+ 双臂 × 1 trial；Test50/Holdout 未碰。
- 完整逐格产物：`experiments/m4-p4-probe/`（REPORT.md、cells/、traces/、ck/、CAUSES_SUMMARY、VOID_NOTE、budget_ledger、driver 脚本）。

## 1. 实花与账目（三方复算一致，复核 81 复核链）

| 项 | 金额 | 依据 |
|---|---|---|
| 基线双臂 10 格 | **$1.7840** | cells/ 逐格求和（复核 81 逐位复核） |
| 作废单列 | **$0.2878** | VOID_NOTE.md：101-b4 driver 序列化 bug $0.2093 + 101-b4plus 网关瞬时 BadGateway $0.0785 |
| causes 4 次 fork + judge 侧 | **$0.2992** | run_causes stdout 四笔：prefix-replay **$0.0448**、oracle **$0.0702**、tool-replace **$0.0713**、model-replace **$0.1128**（合计 $0.2991）+ preflight 探测腿 ≈$0.0001 |
| **总计** | **$2.3711**（283 入账笔） | budget_ledger.json；低于预估下沿 $2.4，$5.0 硬上限未触，无 HARD_STOP |

- **调用数双口径注记（M81-2）**：台账 `n_calls=283` 为**过闸入账笔数**（有 usage 的模型消息 + judge 2 笔）；cells `n_model_calls=300` 为**轨迹消息级**（含 17 条无 usage 的工具回包等边缘消息，未入账不计费）。两口径均保留原值、不改数值；guard 的 60 调用闸用的是轨迹消息级（偏严方向）。
- **causes fork 逐笔明细（M81-1）**：CAUSES_SUMMARY 原只落 1/4 笔，上表四笔以 `run_causes.py` 执行期 stdout（已存群档）为准补齐，合计与台账残差 $0.2992 自洽。

## 2. 一次触闸与裁定链（完整落档 VOID_NOTE.md）

b4-27 触 45 调用闸（55 次；成本 $0.3362<0.35、墙钟 144s<900s 均未触）→ 按停止条件暂停整批报 Chief → **裁定：判采样方差**（正常 USER_STOP、reward 0.0 与历史失败模式一致、每步合法调用、与 M3 型死循环性质不同），该格按自然结果计 0.0 不作废；**调用闸 45→60 仅限 P4、成本/墙钟两闸维持硬性、累计 2 格即停规则不变**（本次计 1 次）。续批后其余格零触闸。

## 3. 五项验证重点逐项证据

| # | 重点 | 判定 | 证据 |
|---|---|---|---|
| ① | 正式链路兼容 | **过** | 10/10 格经 build_text_orchestrator + P4Orchestrator（路线 B）+ run_simulation 官方评估，reward_info 全分解逐格在案；judge 路径实测（task 37 两臂各 1 次）；最终批 0 infra |
| ② | B4/B4+ Harness 开销（用户口径：wall−LLM） | **过** | 任务内配对 Δh = [+8.64, −28.19, −2.31, +1.06, −4.09]s，**点估计 −21.33%**（复核 81 逐位复算吻合；门槛 <+10% 增幅，方向通过且远离 8–12% 边界带）；LLM 耗时已单独分账（llm_traj_s/llm_judge_s）；成本 mean Δ=−$0.039 |
| ③ | 可观测性 | **过（2 注记）** | 4/5 在线 trace 判据 **0 INCONSISTENT**（GAP 仅限已挂账 ④⑤⑥）；注记 A：b4plus-101 在线 trace 被作废首跑 append 污染（两次 run 同文件 → call_id 撞键，**判据正确抓出**，该 trace 单列作废，emitter 按 run 分文件列 driver 改进项）；注记 B：evaluation/verification 按 P0 声明归 v1 路径，本探针未捕 v1 trace、全 schema 完整性留待补落盘后复验 |
| ④ | Checkpoint/Replay/Fork | **过（1 注记）** | replay 从 initial 重放 8 次工具调用 == 终局 ck sha（`a2ddef7b…`）；4 次 fork-from-complete 只读通道、主线 ck/marker 零写（isolation_ok×4）；step 级 ck 全程落盘、5 套 marker 经复核 81 实测全部 ckpt_complete；注记：driver 初版经 run_simulation 未收 `ck.complete()`（marker 停 pending，防重复计费保护未闭环）——5 格事后补 complete、driver 已修、探针期无 resume 无双重花费 |
| ⑤ | 四类根因验证各一次 | **过** | 在本次唯一在跑真实失败 task 27（b4plus 有 ck）：①Oracle 注入进轨迹且前缀=锚点；②无干预 fork 前缀逐条一致；③工具结果替换（通配 `*`+once 显式 opt-in）进 fork 轨迹、主线 trace 无；④模型替换预置输出进 fork 轨迹、主线无——CAUSES_SUMMARY 9 项判定在案 |

## 4. reward 偏差归因（§5a 预注册流程，零成本轨迹对照）

| task | 历史 reward/term | 探针 reward/term（B4 / B4+） | 轨迹 diff 要点 | 定性 | 处置 |
|---|---|---|---|---|---|
| 101 | 1.0/user_stop | 1.0 / 1.0 | — | 一致 | — |
| 27 | 0.0/user_stop | 0.0 / 0.0 | — | 一致 | — |
| 37 | 1.0/user_stop | 1.0 / 1.0（judge 各 1 次） | — | 一致 | — |
| 57 | 0.0/user_stop | **1.0 / 1.0** | 历史：用户同意整单取消 → **cancel 执行**（复核 81 字符串实证「cancel the whole order」）；探针：用户要求退 gift card → agent 依政策拒绝 → **轨迹 18 条无 cancel_pending_order**。分叉在 user sim 轮次采样 | **A 采样随机性** | 双臂一致排除 B4+ 因果；不作架构缺陷 |
| 7 | 0.0/user_stop | **1.0 / 1.0** | 历史：用户坚持换两件；探针：用户最终只换 desk lamp 单件。同为 user sim 轮次分叉，工具序列均合法 | **A 采样随机性** | 同上 |

边界声明：两任务历史各仅 1 条轨迹（devreg46 无多 trial），A 档依据 = 轨迹内证据 + 双臂一致，非历史分布。

## 5. 披露与遗留

- **101-b4 reward 就地修补（M81-3 显式披露）**：该格首跑因 driver 序列化 bug 作废后重跑完成，cell JSON 顶层 `reward` 字段初版误读 `run.reward`（恒 None），已按官方 `reward_info.reward=1.0` **就地修补并留 fix_note**；未重跑、reward_info 原值支撑，探针产物数值未改。
- 工程观察（非结论）：B4+ 臂 harness 开销点估计为**负**（−21%）——n=5、Δh 方差被 27 的轨迹长度差主导（55 vs 29 调用），只作工程观察、不作「B4+ 更快」的宣称。
- 真实模型非确定性：④类判据全用可判定形式（sha/隔离/轨迹断言），未要求输出全等。
- 探针工件类作废 2 笔与 guard 口径变更均已单列；driver 三项改进（v1 落盘、emitter 分文件、收 complete）已修或列档。
- **M4 正式研究（评测与归因）不因本报告启动**——按用户与 ChatGPT 讨论后另行立项；Test50/Holdout 隔离未破。

## 6. 证据链

`experiments/m4-p4-probe/`（cells 10 + traces 5 + ck 5 套 complete + budget_ledger + PROBE_STATUS/CAUSES_SUMMARY/VOID_NOTE/REPORT + run_probe.py/run_causes.py）；复核 81（docs/REVIEW.md，0 BLOCKER/0 MAJOR/3 MINOR——M81-1/2/3 均已在本文处理）；探针设计 docs/M4_P4_DESIGN_EVAL.md（v2 含 §5a/§5b 预注册）；历史对照 m2-5-b4-rollout（trial=0 逐格）。

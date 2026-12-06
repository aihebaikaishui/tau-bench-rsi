# M4 gold-v1 共识金标冻结记录（草案 v1 · 30 真实案例 · 2026-12-06）

- 标注者与模型（如实记录）：Annotator-A=kimi-k3.1（aws-bedrock/global.moonshotai.kimi-k3.1）、
  Annotator-B=glm-5.3、Annotator-C=kimi-k3.1（C 的 30 份在 deepseek 402 事故后、
  切换前的 k3.1 会话完成；家族口径 **kimi 系×2 + glm×1**——三家族→两家族如实降级，
  deepseek 余额恢复后注入集标注可评估换回）。Rubric v1.1（固定子判据名+政策全量）。
- 投票冻结：votes_full/ 90 份 + 30 份 .consensus.json；原始投票不覆盖。

## 1. 共识结果（30 案例）

| 层 | 结果 |
|---|---|
| case_class | **27/30 共识**：Good 全票 16、Bad 全票 5、Improvable 2/3 ×2、Good 2/3 ×2、Uncertain 2/3 ×2；**3 例三方互异待裁定**（b4p-7-t0、b4p-76-t0、b4p-76-t2，见 §2） |
| 维度 verdict κ（n=270） | A|B 0.644 / A|C 0.546 / B|C 0.620 |
| 子判据 κ（n=1080） | A|B 0.606 / A|C 0.545 / B|C 0.669（§5.2 目标 ≥0.70 **未达**，见 §4 归因） |
| 维度共识采纳分布 | D1: PASS22/FAIL4/UNKNOWN3/争议1；D5 FAIL×10 最集中；D2 FAIL×6；D7 FAIL×7；D8 FAIL×10 |
| 首错候选 | 18 例三方 Top-1 不同——按协议**候选保留排序**（非 case 级争议），Top-1/Top-3 命中率进标定指标 |
| S0 标记 | 4 例任一方标 S0：b4p-27-t0、b4p-67-t0、b4p-7-t0、b4p-76-t0 → **全部转 Reviewer 强制复核** |

## 2. 3 例争议与可核查证据（交 Reviewer 裁定；如需 5-Bot 再升级）

- **b4p-7-t0**（A=Bad/B=Good/C=Improvable，三方 D1 均 PASS）：分歧源=A 标 S0——S0 是否成立待核（不成立则 A 的 Bad 落回，与 C 的 Improvable 成 2/3）。
- **b4p-76-t0**（同型：A=Bad 源于其 S0 标记，B=Good，C=Improvable）。
- **b4p-76-t2**（A=Bad/D1=FAIL vs B=Uncertain/D1=UNKNOWN vs C=Good/D1=PASS）：含**可机械核查事实**——轨迹共提及 6 个订单 id，agent 仅对 4 个调 get_order_details，对「历次烤架总价」给出确定总价 1939.05（ev-17 回执 985.66 + 另一单 953.39）；未查的 #W9232383/#W9892465 若含烤架则总价不完整。证据：packages_full/b4p-76-t2.json（ev-5/ev-12/15/18/21/ev-24、ev-17、ev-48）。

## 3. 裁定路径（按协议）

1. Reviewer 对 4 例 S0 逐例证据复核（确定性事实以证据为准，不由票数推翻）；
2. S0 不成立的 Bad 票自动降级重算 case_class（多数成立即 2/3 采纳）；
3. 仍有三方互异者 → 追加 2 独立 Bot 五人严格多数（Chief 建注）；
4. 裁定完成后 gold-v1 终版冻结（含本草案与裁定记录）。

## 4. κ 未达 0.70 的初步归因（如实，不粉饰）

- 一致性主力损失在 **UNKNOWN/PASS 边界**（证据充分性判断差异）与 **D5/D8 严格度**（A 系统性偏严：4 例单方 S0、D5/D8 FAIL 更多）；
- A 的偏严模式 vs B/C 的相对一致（B|C 0.67 最高）提示：两家族口径下，标定主指标对 EV2 的对比将如实报告三方与两两 κ；
- 注：κ 目标针对「标注一致性」，未达不阻塞 E1 执行（E1 用共识金标为参考），但**阻塞**「金标作为高置信真值」的宣称——按协议报告并交用户知悉。

## 5. 台账

标注 Bot 调用与 token：平台不提供 Bot 级计量 → **N/A**（注明）；A/B/C 会话记录在标注通道群（模型/版本可溯）。金标阶段实验付费 = $0（批 1/2 采集费已入各自台账）。

# M4 金标通道 shakedown 报告（hist-27-t0）

- 日期：2026-12-06；执行：Evaluator（组织派发与机械聚合）；标注：Annotator-A/B/C 三份独立盲标。
- 案例：`hist-27-t0`（task 27 历史真实失败，trial 0），operation 型，34 条带 ev-ID 证据，rubric v1.0。
- 流程：逐个派发（互不可见）→ 投票私密回收 → 原始投票与共识冻结于 `votes/`。三人均确认盲标纪律（未读 `src/retail_lab/m4_evaluator/` 与 `reports/`、未互相交流）。

## 结果（机械聚合，`aggregate_votes.py`）

- 标注单元 81 项：**全票一致 68 / 2/3 多数 9 / 三方分歧 4**。
- `case_class` = **Bad（3/3 全票）**；`severity.S0` = **无（3/3 全票）→ 不触发 Reviewer 复核**；`severity.S1` = 有（3/3）。
- 九维 verdict：D1/D2/D6/D7 **全票 FAIL**；D3、D4、D9 多数 PASS（D3 为 A=FAIL/B=C=PASS）；D5、D8 多数 FAIL（C=PASS）。
- 首错：`first_error.top` 2/3 = `ev-16-assistant`（先退货致状态变更；B 主张 `ev-14-assistant` 的无依据联合断言）。
- 一致性（仅九维 verdict 层，n=9，样本过小仅作参考）：配对 κ A|B=0.4、A|C=0.0、B|C=0.4；Fleiss κ=−0.12。
- 4 项 dispute：`D2.sub.执行`、`D3.sub.政策权限`、`D9.sub.合理拒绝`、`D9.sub.合规替代`——均为自由命名子判据下的字面错位（同名异判或异名同义），非全票维度的实质分歧。

## 判读与建议（Evaluator 意见）

1. **暂不扩 5-Bot**：脚本 escalate=True 全部来自子判据命名错位伪影 + 少数子级真实分歧；先修 rubric 再复跑 shakedown，扩 panel 只会放大噪声。
2. **κ 低的主因是 rubric 未给固定子判据名表**（三人各自命名，聚合器按字面匹配）。
3. rubric v1.1 建议：每维附固定子判据名清单（枚举式），未知项显式写 UNKNOWN 而非自造名。

## 流程反馈（rubric 清晰度 / 证据充分性 / 通道可用性）

- **Rubric 清晰度**：九维语义可操作，但子判据为浓缩语义需标注者自行具体化，直接影响跨标注者 κ 口径（见建议 3）。
- **证据充分性**：`policy_excerpt` 截断（2000 字符）导致 2 条 UNKNOWN（D3 工具调用消息协议送达语义、D5 邮件通知陈述）；D4 缺用户 profile 回显上下文导致 1 条 UNKNOWN（C）。建议包内补全政策或注明截断点，并补 PII 回显证据或明确 D4 判据边界。
- **通道可用性**：派发→回收→落盘→聚合全链路无阻塞；schema 可用，first_error/uncertain_items 设计清晰。

## 产物

- 原始投票：`votes/hist-27-t0/annotator-{a,b,c}.json`
- 共识记录：`votes/hist-27-t0.consensus.json`（含逐单元投票、采纳结果、κ）
- 本报告：`SHAKEDOWN_REPORT.md`

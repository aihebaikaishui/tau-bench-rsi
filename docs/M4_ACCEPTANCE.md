# M4 正式研究验收页（PM 落档）

- 日期：2026-12-07 ｜ 状态：**DRAFT（M4-5 综合验收进行中；本页汇总 M4-0…M4-4 过门证据，用户确认栏待 M4 总报告与 ChatGPT 独立验收后签）**
- 依据：计划书 `docs/M4_DEVELOPMENT_PLAN.md`（M4 v1.0，唯一依据）；PC-027；goal rules 2026-12-05。

## 1. 六阶段过门链（group_goal 逐 stage passed + 复核编号全 0 BLOCKER）

| 阶段 | done-when 对照 | 关键证据 | 复核 |
|---|---|---|---|
| M4-0 数据盘点与协议 | 清单/冻结划分/协议/预注册/门禁实现/风险清单齐 | Dev `a4acb76`（M4_DATA_INVENTORY sha 全核、v1/v2 联合完整性+run 级隔离 6 测试）、Evaluator `a532ed3`（协议草案/拆分 10+20 互斥/E1–E4 预注册）、PM `8bdaf6b` | 83（2 MINOR→M4-1 收） |
| M4-1 Evaluator+E1 | 实现+测试+金标投票+新旧对照+标定报告；§5.2 达标或明确阻塞 | 工程 `46bbb47`→round2/3/4（415 绿）、gold-v1/gold-inj/gold-heldout 三集冻结、E1 三臂 EV0 Bad F1 0.500→EV1 0.615→EV2 0.714（EV2 Bad recall 1.000，复核 84 口径）、held-out 无调优（src 零提交实证）；§5.2 三态=1 达标+4 阻塞+处理意见+1 移交 | 84/85/86（M84-A1/M86-1/2 落实 `6492b19`；M86-3 转 M4-2） |
| M4-2 Attributor+E2 | 实现+标定达 §5.2 或明确阻塞+处理意见 | 工程 `d68cb83`+收口；E2 R0/R1/R2——R1_dev Top-1 63.0%/Top-3 70.4%（未达 80%/90%，明确阻塞口径）；负结果三条如实；GOLD_FE 三集冻结、R1_dev 33 例单文件可复算 | 87/88（M87-1/M88-1/2/3 落实 `07c0dcf`） |
| M4-3 Validator+E3 | 付费门禁关闭+E3 受控实验+四态判定 | 付费前门禁三项工程关闭+**真实 LLM 替换门禁①关闭**（MR 3/3 非预置生成）；E3 44 有效格 ARMS_FINAL_V2（$9.1117、delivered 全 True）；四态：RC-1 **Refuted**、RC-2/3/4 Inconclusive、RC-5 Supported-partial | 89/90（M89-1 关闭/M90-1/2 落实 `c4f7ee9`） |
| M4-4 Failure Bank+E4 | Case Bank/Cluster+Schema+索引+M5 准入约束+E4 对照 | Dev `7c9b08e`（两级 JSONL+hash 链 append-only+冻结集硬断言+M5 过滤门，437 绿）；E4 两臂对照预注册命中（L1 过度合并实证）、52 案例+4 簇、validation dist=refuted 7/inconclusive 6/unverified 39、**supported=0 → M5 自动队列空（准入约束如实）** | 91（M91-1/2 落实 `dd8ed38`/`45f9ccd`） |
| M4-5 综合验收 | 总报告+可复算脚本+GitHub+验收包交用户与 ChatGPT | **进行中**：Evaluator 起草总报告（五层结论区分+E1–E4 汇总+M5 输入+复算清单）；本页为验收材料 | 待复核 |

复核链索引：`docs/REVIEW.md` 复核 83–91（全 0 BLOCKER；MINOR 均随下一阶段落实）。

## 2. M4 费用总账（效果优先口径，逐调用记账；作废/事故全保留）

| 段 | 金额 | 备注 |
|---|---|---|
| 批 1 金标采集 | $4.6791/604 笔 | 30/30 格 0 触闸 |
| E1 真实臂 | $3.0806 | EV0 $1.1772（含 tool-timeout race 浪费 ~$0.4 如实记录）+EV1+EV2 $0.9638 |
| 恢复链（注入 S1/T5 重采） | $3.9891 | (host,trial) 撞对 4 组鉴证、12 票作废重标、S1 行为漂移如实 |
| 批 3 held-out | ≈$8.8 | 真实 20 格 $3.0262+注入 10 格 $1.594+judge k-vote（2 次 voided 计量异常如实） |
| E2 | $2.8635 | LEDGER 171 笔 status_schema 五类口径 |
| E3 | ≈$9.7 | 运行 $8.2818（含 preflight $0.3087；BudgetLedger $9.92 口径差 0.81 注记）+扩样 $0.83+RC-4 $0.579 |
| **M4 累计** | **≈$33** | 作废单列：t0-43 $0.034（网关抖动）、EV2 400-cap run1 $0.9396、EV0-inj $0.8854、E3 重建 $7.9731 段、$1.84 触闸格（自然方差尾部取证成立）；取不到的记 N/A |

效率（Dashboard §8）：15 分钟巡检实测（Annotator-B 故障→D 接替 ~10 分钟收齐；终检链无 >15min 空转）；标注批量并行开销 1/8；主要空转 11.7h（调度侧，已由依赖驱动机制消除）。

## 3. 六项目标三态总表

| 目标 | 结果 | 状态 |
|---|---|---|
| 工程机制 | 评测器 437 绿、四态 Validator、失败库 hash 链可校验三证 | **建成** |
| 共识一致性 | κ 0.38–0.66 未达 0.70、两家族降级如实记档；多 Bot 共识参考金标不作真值宣称 | 明确阻塞+处理意见 |
| 注入准确性 | 零漏检 FAIL 6/10 双轮；配方→行为映射不稳定=方法学发现；命中断言制度化 | 明确阻塞（方法学限制） |
| 真实案例支持 | 真实臂 S0 召回 1/1（67-t0）、RC-1 Refuted 指向规划层、假 Bad 6/20 结构性披露 | 部分支持+移交改进 |
| 泛化边界 | held-out 三集对照、小样本限制、官方 reward 未入 fork runner 披露（Dev 挂账） | 如实披露 |
| M5 输入 | 自动队列空（supported=0）；人工输入=规划层假设、六项 post-hoc 待用户决策 | 交付（负结果同为 M5 输入） |

## 4. 遵守与已披露偏差

Test50/Holdout18 全程未用于 M4 任何用途（失败库冻结集硬断言实测；official40 误列事故纠正留痕）；历史原始结果零覆盖（旧版 nine_dim.py 冻结）；作废/负结果/失败全保留；金标口径=kimi 系×2+glm（第三家族 ACCOUNT_QUOTA 402，恢复后可评估回补）；每阶段回执已交付（群档+commit 链：`81555f0`→`45f9ccd`）。

## 5. 用户确认栏

（待 M4 总报告（Evaluator 起草中）+ Reviewer 0 BLOCKER + GitHub 同步后，交用户与 ChatGPT 独立验收签认；不自动进 M5。）

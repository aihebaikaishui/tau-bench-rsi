# M4 正式研究总报告（v1.0，2026-12-07）

依据：docs/M4_DEVELOPMENT_PLAN.md M4 v1.0（用户 2026-12-05 批准）。研究问题：**准确发现问题、准确解释问题、验证归因正确性，为 M5 提供可信失败库。** 本报告按 §9 要求区分五层结论，区分事实/推测/未验证，负结果全保留。

## 0. 执行摘要

M4 六阶段（M4-0~M4-5）全部完成，复核链 83–91 **九轮全 0 BLOCKER**。核心结果一句话：**评测器与失败库工程全通、三条金标与四个实验提供了有证据的标定基线，但四项预设可靠性判据多数未达——按计划「明确阻塞+处理意见」口径如实交付；根因验证产出一个高质量 Refuted（修复假设被驳、指向规划层）与零 Supported，因此 M5 自动队列为空**。总账 ≈$33（逐笔在档）。研究假设被反驳与判据未达不构成研发失败（计划 §7.2）；M4 由用户与 ChatGPT 独立验收后收口，不自动启动 M5。

## 1. 五层结论区分（§9 逐层）

### 1.1 工程机制（已通过，有测试实证）
- **九维评测器**：rules+LLM Judge(k=3 多数表决)+证据校验+门禁分类+缺陷级输出，437 tests 绿（全程 415→437 递增）；无效证据引用**三集全 0**（真实臂 1840 条/开发集 480 条/heldout 720 票）——唯一稳定达标项。
- **Attributor**：两级 30 类+首错候选排序+传播+反证+falsifiable_prediction 契约（27/27×三臂全带），事件索引与金标 evidence_id 空间对齐。
- **Validator 四态引擎**：Hypothesis/Supported/Refuted/Inconclusive 判据逐条实现，G0/G1/G2 受控分叉（fork 只读隔离、主线零写，M4-0 语义一致性链路复用）。
- **失败库**：两级 JSONL+hash 链防篡改（改一行拒读实测）+schema fail-closed+冻结集硬断言（Test50/Holdout18 与全部采集任务**零交集**实证）+M5 准入门（supported-only+审计豁免不可绕过+无 prompt 回写源码断言）。
- **付费门禁四项关闭**：逐调用预算闸+延迟入账机械关闭、Fork 语义一致性+官方 Evaluator 链、C0 原始 FAIL 在档、**真实 LLM 替换 3/3**（非预置，门禁①关闭）。

### 1.2 共识一致性（未达 0.70，如实声明）
- 三金标（gold-v1/inj/heldout 各 30 案例，90×3 票）：配对 κ **0.63–0.67（开发）/0.38–0.66（heldout）——全部 <0.70 目标**。结构：标注者 A 偏严（S0 主张 16 例中 13 被复核降级）、heldout 放大；**多 Bot 共识参考金标，不作客观真值宣称**（确定性事实由机械定谳推翻票数的先例：b4p-69）。
- **家族口径降级如实**：deepseek 402 三批全失败→kimi×2+glm×1 两家族（Annotator-C 后配额故障换 kimi-k3.1）；第三家族待余额恢复回补（未决清单）。
- 裁定链完整：S0 强制复核三轮+FE 争议 16 例裁定（多数确认 8+逐例定谳 8），κ 不足由 Reviewer 逐例裁定兜底、全部留痕。

### 1.3 注入准确性（FAIL 如实+方法学发现）
- **预注册关键注入 S0 零漏检：FAIL**——开发注入集确认 S0 7 例，EV2-r1 漏 4/r3 漏 6（负结果保留）；heldout S0 召回 **2/3**（编造型抓得住、行为矛盾型 V2 失灵）。
- **方法学发现（三实例）**：配方→行为映射不稳定（S1 正规核验后信任伪回执、T5 送达但行为未触发、V2 预设与真实行为矛盾）——注入送达≠缺陷触发，**注入命中断言已制度化进采集层**（批 3 首战：9 真 1 假如实除名分母）。
- judge 单调用翻转（S3 实证）→k=3 多数表决缓解，但 **M86-2：k=3 过敏感 30% 假 Bad**（真实臂 6/20）——后又分解为升级路径 15pp+D1 确定性路径 15pp（RC-6）。

### 1.4 真实案例支持（部分强证据+大量未验证，如实分层）
- E1 真实臂：Bad F1 EV2 **0.714**（R=1.000）；S0 召回 1/1（67-t0 越权+PII）；heldout 真实臂 gold Bad=0（19:1 成功基线自洽，无分母）。
- E2：**Bad 案例 Top-1 93.3% vs Improvable 25.0%** 的结构差异——多调用型过程缺陷系统性漏检（4/11）；注入事件锚定偏移 72.7%（11 例）——归因器两个已知弱点有量化证据。
- E3 **RC-1 Refuted（高价值负结果）**：先退货后换货机制自然复现 3/3 确认，但「补政策事实」干预 3/3 未消除（负控同）——**根因在规划/决策层而非上下文缺失**；RC-2 Inconclusive（干预非特异——负控也降 80%→40%）；RC-3 结构性阻塞（注入预置步不可干预）。

### 1.5 泛化边界（小样本与代理口径，全部声明）
- heldout 终检：E1 四指标与开发集同向但**分母 3 过小不作显著宣称**；E2 heldout Top-1 **42.9% 低于开发 63.0%**（miss 结构同构：多调用型）；E3 未在 heldout 跑（fork 依赖）；E4 heldout 19 例仅簇级外检。
- **代理口径披露**：E3 端到端官方 reward 未接入 fork 最小 runner（局部机械签名+user_stop 代位）——Dev 挂账；k-vote judge 成本网关计量异常（r3 实测外推口径）；E2 归因 LLM 复跑稳定性仅 2/2 抽验。
- 全程冻结纪律：Test50/Holdout18 零使用（bank 断言实证）；held-out 终检集零调优（git 实证：批 3 期间 src 零提交）。

## 2. E1–E4 全量汇总（判据三态 + 负结果清单）

| 实验 | 预设判据 | 结果 | 三态 |
|---|---|---|---|
| E1 评测器标定 | Bad F1 ≥0.85、Macro-F1 ≥0.80、κ ≥0.70、S0 召回 ≥95%+零漏检、无效引用 0 | 真实臂 EV2 **0.714**；注入臂 0.609/0.545；heldout 注入 0.444（真实臂无分母 N/A）；κ 0.38–0.66；真实 S0 1/1、**注入零漏检 FAIL**、heldout 2/3；**无效引用 0 达标（三集稳定）** | **1 达标 + 4 明确阻塞（处理意见在案：judge 升级门槛、判据失锚修正、A 偏严复核兜底）+ 1 移交 M4-2** |
| E2 归因器消融 | Top-1 ≥80%/Top-3 ≥90%（按 R1） | R1 **63.0%/70.4%**；4 预注册主比较无一 Holm 显著（R1−R0 Top-3 +11.1pp 边缘）；**R2 跨轨迹检索零增益（−7.4pp）**；heldout 42.9% | **未达（明确阻塞：多调用型 rubric 缺失、注入锚定偏移——处理意见转 M5 输入）** |
| E3 根因验证 | 四态+受控对照 | RC-1 **Refuted**（G0 3/3 复现+G1 送达 3/3 未消除）；RC-2/3/4 Inconclusive；RC-5 **Supported-partial**（沙箱零付费：升级路径假 Bad 6→3、S0 召回保持，门槛修订不预授权）；真实替换门禁关闭 | **按四态如实：0 Supported（全支持）、1 Refuted、3+1 Inconclusive** |
| E4 失败聚类 | 簇内一致性/覆盖率/组件映射/反例 | A 臂过度合并实证（L1-M 12 例混 5 机制——计划禁止项）；B 臂 4 机制簇覆盖 21/33、Reviewer 判 4/4/4/0；bank 52 案例+4 簇（+v2 注记 1） | **辅助实验完成；B 臂为库主结构；SIG-0 12 例入待验证队列** |

**负结果与事故清单（全保留；计数口径 M92-1：本清单 12 项事故/负结果，另有 2 项费用类作废——EV2 run1 截断重跑 $0.9396 与 t0-43 $0.034——计入 §5 费用表分列，不在此重复列举）**：零漏检 FAIL（r1/r3 双轮）、round-3 无案例级增益、R2 检索零增益、RC-1 修复假设被驳、k=3 过敏感 30%、注入预置步不可干预、批 2 撞对事故（12 票作废重投）、EV0-inj 质量不可用作废 $0.89、E3 触闸 3 格（自然长尾取证）、E2 25 例丢失重跑、SIG-2 检测器首版偏离冻结定义（两版在 git）、冻结断言误含 official40 备用集（Dev mid-turn 修正、未绕过）。

## 3. M5 输入与未决清单

**M5 自动队列为空（supported=0）的含义**：四类根因无一经受控实验达 Supported——按计划「未验证根因不进 M5 自动修改队列」，自动路径关闭是**真实结果而非缺憾**；M5 接手时以人工输入为主：①规划层顺序假设（RC-1 Refuted 的直接指向，需新干预设计）；②P0 簇（无据完成声明，优先人工复核后另行验证）；③六项待用户决策（下）。

**待用户决策（六项 post-hoc + 三项挂账）**：
1. RC-6（D1 确定性路径假 Bad 4/10）正式验证臂；
2. judge 升级门槛修订（claim-before-receipt，Supported-partial 但不预授权）；
3. G2 扩维升级反向观察（heldout 捕获 V2）dev 池验证；
4. RC-4 注入事件移出首错候选池（归因器工程改动）；
5. RC-2 再扩样 / RC-3 宿主换型与注入 run 落 ck 采集路径；
6. 官方 reward 接入 fork runner（Dev 挂账）；
另：第三标注家族回补（deepseek 余额恢复后）、E2 归因 LLM 复跑稳定性扩验、E1 阻塞四项的处理排期。

## 4. 可复算性（脚本清单，每条一条命令）

| 复算对象 | 命令 |
|---|---|
| E1 三臂派生 | `.venv/bin/python experiments/m4-gold/derive_case_class.py real` |
| 金标聚合/κ | `.venv/bin/python experiments/m4-gold/aggregate_votes.py votes_full <out>` |
| E2 四指标+bootstrap+Holm | `.venv/bin/python experiments/m4-e2/analyze_e2.py` |
| E2 逐调用账本 | `jq '.calls' experiments/m4-e2/LEDGER.json`（146+笔含 void 单列） |
| E3 RC-5 沙箱三臂 | `.venv/bin/python experiments/m4-e3/rc5_sandbox.py`（G0 校准 30/30 内置） |
| E3 终表重建 | `.venv/bin/python experiments/m4-e3/build_arms_final_v2.py` |
| E3 运行账本 | `jq '.spent' experiments/m4-e3/budget_ledger.json`（对照日志逐格 $9.1117） |
| E4 两臂聚簇 | `.venv/bin/python experiments/m4-e4/sig_cluster.py` |
| 失败库链校验 | `.venv/bin/python -c "import sys;sys.path.insert(0,'src');from pathlib import Path;from retail_lab.m4_failurebank.bank import FailureBank;b=FailureBank(Path('experiments/m4-e4/bank'));print(len(b.load_cases()),len(b.load_clusters()),b.m5_queue())"` |
| FE 金标重建/冻结 | `.venv/bin/python experiments/m4-gold/build_gold_fe.py && .venv/bin/python experiments/m4-gold/freeze_gold_fe.py` |

## 5. 费用总账（逐笔在档，无 $50 上限、逐调用记账）

| 段 | 金额 |
|---|---|
| 批 1（gold-v1 采集）/ E1 真实臂 / 恢复链（round2-4+批 2 事故） | $4.68 / $3.08 / $3.99 |
| 批 3 held-out（真实 $3.03+注入 $1.59+judge 终检外推 ≈$4.2） | ≈$8.8 |
| E2（preflight+三臂+heldout+扩样零） | $2.86（171 笔对账） |
| E3（RC-4 $0.58+E3 44 格 $9.11+扩样 $0.83 计入 44 格口径） | ≈$9.7 |
| E4 | $0 |
| **M4 合计** | **≈$33**（作废/触闸/重试逐笔单列在各 ledger 与报告） |

## 6. 结论（区分声明）

**事实**：工程机制全通过；三金标/四实验/失败库全部可复算；负结果与阻塞如上。**推测（有证据倾向、未达显著）**：缺陷证据对归因 Top-3 有边际增益；扩维升级或可捕获行为矛盾型。**未验证**：六项待用户决策、SIG-0 12 例、RC-2/3/4 根因。**不承诺**：全部根因可证实、跨轨迹必然有效、M4 带来 Agent 性能提升（§9 纪律）。M4 交用户与 ChatGPT 独立验收后收口，**不自动启动 M5**。

# RISKS — 风险登记

| ID | 风险 | 可能性 | 影响 | 应对 | 负责人 | 状态 |
|---|---|---|---|---|---|---|
| R1 | τ²-bench 演进快，计划里的 CLI/参数与当前版本不一致 | 高 | 中 | M0-1 以锁定 commit 为准，实测输出入库，差异写 PLAN_CHANGES | Dev | OPEN |
| R2 | Retail 官方测试集不足 50 条或与计划假设不符 | 中 | 高 | M0-1 核实任务数；不足则调整划分并走 PLAN_CHANGES，不硬凑 | Evaluator | OPEN |
| R3 | DSH SDK 的多轮/工具/hook 能力与 Adapter 需求不匹配 | 中 | 高 | M0-2 最小 demo 先验证；缺口给降级方案（如桥接层） | Dev | OPEN |
| R4 | 成本失控：四组 × 50 任务 × ≥3 次，双模型调用 | 高 | 高 | 先 5 任务标定单任务成本 → 报预算 → 分批跑 | Evaluator | OPEN |
| R5 | 过程指标与官方 Reward 口径冲突，结论失真 | 中 | 中 | 官方 Reward 主口径，过程指标只诊断；离线复算与在线一致（M1-3） | Evaluator | OPEN |
| R6 | 多 Bot 并发改同一文件、结论不一致 | 中 | 中 | 文件所有权表 + 单一负责人 + 每周对齐 | PM | OPEN |
| R7 | 模型/网络/密钥不可用（DeepSeek、Bedrock、MCP） | 中 | 中 | M0 阶段做连通性检查，记录可用后端与降级路径 | Dev | OPEN |
| R8 | 沙箱权限：项目目录不在会话可写区 | 高 | 低 | 项目 Bot 工作目录设为项目根，Chief 需要时走审批写文件 | Chief | MITIGATING |

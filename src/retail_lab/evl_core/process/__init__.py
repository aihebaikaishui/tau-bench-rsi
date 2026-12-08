"""EVL-2 过程评测器三组（计划 §3.4/§3.5/§3.6；R2/R3 整改落地）。

- constraint    约束数据模型（§3.5 八字段 + TB-2 版本）
- engine        统一检查引擎 check_constraints（§3.6 流程：来源→适用→
                确定性→规则/Judge→证据校验→四值）+ evaluate_process
- extract       动态约束生成（初始提取→按需补充→校验/规范化/去重/冲突）
                + TB-1/2/3 三硬规则（可机械判定）
- p0map         P0-new 冻结映射（p0map- 前缀、来源固定、原 applicability）
- p0_adapter    P0 外层适配（M4 EV2 原文件不动：装载→调用→包装）

核心零 Retail 语义（适配器注入领域规则/工具语义）。
"""

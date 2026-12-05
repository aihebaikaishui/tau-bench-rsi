"""M4-1 评测器包（计划 §2 唯一依据；版本 m4-eval-v1）。

结构：
- schema        九维子判据数据模型（D1–D9、verdict 四值、severity、缺陷级）
- deterministic 确定性检查层（§2.2-2：可机械判定事实，无充分证据不强判）
- judge         LLM Judge 层（rubric/证据 ID/版本化 prompt，可插拔零付费）
- fusion        融合（客观证据优先、Judge 补语义、冲突转独立复核、缺证 UNKNOWN）
- classification 门禁分类（§2.3：Bad/Uncertain/Improvable/Good + S0/S1/S2）
- d7            D7 专项四指标（Detection P/R、Correction Success、
                Over-correction、Error Escape，含分母定义）
- cache         缓存复算一致 + 重评翻转率（不覆盖原结果）
"""

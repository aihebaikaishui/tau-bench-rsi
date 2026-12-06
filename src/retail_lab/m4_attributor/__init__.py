"""M4-2 Attributor 包（计划 §3 唯一依据；版本 m4-attr-v1）。

- event_index 确定性事件索引（首错按预定义事件 ID 对齐）
- codes     两级 30 类编码（C1–C6/T1–T6/V1–V6/M1–M6/O1–O6）+ 组件映射
- output    §3.4 归因输出协议
- llm_layer LLM 归因层（版本化 prompt/证据 ID 引用/不可观察内部推理不作证据）
- retrieval 跨轨迹检索接口（优先级 + 访问范围控制在接口层）
"""

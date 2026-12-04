# 公开轨迹格式（候选 v1）

每条记录为一个 JSON 对象，所有字段必须存在；确实未知用 null，必须在 missing 字段说明原因。文本经脱敏及人工复核，不得提交未经审核的原始内容。完整链路以 event 顺序表示，因缺失或筛选的事件须明确记入 missing。事件和任务 ID 可用稳定的匿名映射，但映射表只保留本地。

必需字段：schema_version（字符串 retail-trace-v1）、trace_id、task_id、experiment_group、code_commit（40 位 Git SHA）、model、events（非空数组）、evaluation、usage、missing（对象）。事件必需 seq（从 1 连续）、kind、content；kind 为 input、model_output、tool_call、tool_result、state_change、decision、error、evaluation 之一。usage 至少包括 input_tokens、output_tokens、cost_usd、latency_ms，未知可为 null 并说明。evaluation 为对象；内容、状态变化与结果在安全和来源许可允许时保留。若未覆盖完整输入、工具返回、状态或评价依据，应明确局限，不能将结构校验通过称为分析充分。

自动检查对凭据、邮箱、绝对路径和私网地址等仅作有限探测；误报/漏报均可能。运行脚本仅检查指定候选 JSON，发布前还需检查全部可达历史、其他文件、压缩内容、许可与人工审查。

# M3.1 P1 同钟测量报告（SAME_CLOCK）

- run_id: `20261203T111849Z-m3-5-c-group`（mode `m31-same-clock`）
- 数据文件: `experiments/m31-rework/same-clock-20261203T111849Z-m3-5-c-group.json`（逐 invocation 原始 ns 时间戳在内）
- 日期: 2026-12-03；执行: Dev；零付费（假模型 + 假用户，无任何网关调用，驱动强制清除 `KARE_GATEWAY_KEY`）

## 1. 口径

- 样本: Dev/Reg 任务 3/5/24/31/44（devreg46 内），各 1 trial；假用户三步剧本（2 条正常消息 + STOP），每格恰好 2 次 DSH invocation（1 fresh + 1 resume），共 n=10。
- 时钟: driver 与 bridge markers 统一 `time.time_ns()` 墙钟（同一时钟）。
- 打点（报告 v1.3 §3.3）: t0/t4=Popen、t1=DSH 首条 stdout JSON 事件到达（type=session）、t2=bridge 子进程启动 marker、t3=bridge `tools/list` 完成 marker、t7=DSH 进程退出。
- **t5（session seeded）: 10/10 观测不到，记 null + measured=false**。DSH 事件流无该观测点；按 Chief 指令不作推断。
- 假模型: 本地 openai-completions 兼容服务器（127.0.0.1:18731），固定文本回复；假用户不调 τ² user LLM。

## 2. 结果（同一 invocation 内，单位秒，线性插值百分位）

| 区间 | n | mean | p50 | p90 | min | max |
|---|---|---|---|---|---|---|
| node [t0,t1] fresh | 5 | 3.546 | 3.424 | 3.920 | 3.297 | 4.180 |
| node [t0,t1] resume | 5 | 3.458 | 3.452 | 3.611 | 3.312 | 3.704 |
| bridge [t2,t3] fresh | 5 | 1.278 | 1.282 | 1.311 | 1.245 | 1.320 |
| bridge [t2,t3] resume | 5 | 1.335 | 1.314 | 1.442 | 1.248 | 1.526 |
| invocation 端到端 [t0,t7] | 10 | 3.930 | 3.877 | 4.258 | 3.679 | 4.680 |
| [t0,t1]∩[t2,t3] 交集 | 10 | 1.306 | 1.290 | 1.341 | 1.245 | 1.526 |

## 3. 结论（只基于本表口径）

1. **30.5s 可以按同钟拆出 Node 与 bridge 两段；「回灌」段未测**（t5 无观测点）。每次 DSH invocation 端到端 p50 3.88s；其中 bridge 段 p50 ≈1.29–1.31s，**且 bridge 段几乎全部落在 Node 段内部**（交集 p50 1.29s ≈ bridge 段本身）——即 bridge 与 Node 启动并发执行，**两段不可相加**，同钟证据支持 v1.2 撤回的「不可拼接」判断，并给出重叠实测。
2. **resume 不省启动**：node resume 段 p50 3.45s ≈ fresh 3.42s，bridge resume 1.31s ≈ fresh 1.28s；DSH 每次 invocation 重新 spawn bridge（与 C 组方案 A 一致）。session 回灌本身因 t5 缺观测点未单独测出，标**未测**。
3. **常驻收益只能给区间，不给确定值**（本口径）：
   - bridge 常驻（复用进程）: 每 invocation 至多省 bridge 段 p50≈1.29s（未测真实 tools/call 热路径下的复用收益）；
   - DSH 进程常驻: 每 invocation 至多省端到端 p50≈3.88s 中除去真实 turn 处理的部分（本测量含假模型响应，真实 turn 时间未测）。
   - 外推到整格需要每格 invocation 数（历史口径 8.51 次/格来自不同样本，不可与本表直接相乘）；G2 需在同一 46 条受控 run 上以 baseline/candidate 配对实测。

## 4. 证据与配置（可复核）

- profile: `/tmp/dsh-home-m31-clock/profiles/headless/cordis.patch.yml`（由 `run_group.py --m31-same-clock` 自动生成；`dsh-base`+`dsh-headless`，mcp-client 直指 kare_harness 本地 `dsh-mcp-client@0.2.2-rc.5/lib/index.js`，与 C 组 frozen 同版本）。
- bridge markers: `experiments/m31-rework/clock-markers/20261203T111849Z-*-24-0.jsonl`、`…-44-0.jsonl`（bridge_start/initialize_ok/tools_list_ok，带 time_ns+pid）；3/5/31 的 marker 文件在工作目录清理时误删，**但全部 10 个 invocation 的 t2/t3 时间戳逐条保存在 JSON `invocations` 数组中**，证据不缺失。DSH 每次 invocation 均发起 initialize+tools/list（10/10）。
- DSH stderr: `experiments/m31-rework/dsh-stderr/20261203T111849Z-*.log`（无 plugin 报错；对照失败运行 stderr 有 `entry mcp-retail not found` / 目录导入报错，本次为空/正常）。

## 5. Caveats（不得越界引用）

- **原 C 组 profile（sha 22b64db）已不存在且不可恢复**：本 profile 无 @kare/* 插件栈，Node 段绝对值与 C 组历史运行**非同配置**，不得与 30.5s 直接相减或对账。
- t1 是 driver 观测的首条 stdout 事件到达，边界偏宽（含 Popen→事件间的全部启动开销）；不是 DSH 内部 ready 日志。
- 假模型固定回复，invocation 内无 turn 级细分；guard 计 calls=2/格、cost $0。
- 样本 n=10 invocation（5 任务 × 2），只作 P1 口径，不进任何正式账本。

## 6. 工具与测试

- 打点实现: `experiments/m3-5/run_group.py`（`--m31-same-clock`，默认关；正式 150 格路径行为不变）。
- bridge 侧: `src/retail_lab/mcp_bridge/server.py::clock_marker` + `__main__.py`（env `RETAIL_MCP_CLOCK_MARKERS` 未设时零行为）。
- 单测: `tests/test_m31_clock_markers.py` 4 passed；`tests/test_mcp_bridge.py` 37 passed。

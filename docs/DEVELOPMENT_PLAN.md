# Retail Agent Evolution Lab 开发计划书

## 一、项目目标

基于李博杰《深入理解 AI Agent——从原理到实践》的理论及配套实验，构建电商售后客服 Agent，实现 Agent 构建、自动评估、失败归因和持续进化的完整闭环。

以 τ²-bench Retail 为统一实验环境，通过四组渐进式实验，研究算法设计、Agent Harness 和持续进化机制对客服 Agent 能力的影响。

项目以实验研究和工程实践为目标，暂不涉及模型微调、强化学习、前端开发及真实生产业务接入。

## 二、参考资料

开发前应阅读相关源码和文档，禁止凭印象实现框架接口。

| 资源 | 地址 |
|---|---|
| AI Agent 教材 | https://bojieli.github.io/ai-agent-book/astro/ |
| 教材实验源码 | https://github.com/bojieli/ai-agent-book |
| τ²-bench | https://github.com/sierra-research/tau2-bench |
| 自定义 Agent 指南 | https://github.com/sierra-research/tau2-bench/tree/main/src/tau2/agent |
| τ-bench 评估机制 | https://github.com/sierra-research/tau2-bench/blob/main/docs/evaluation.md |
| DeepSeek Harness | https://github.com/deepseek-ai/deepseek-harness |
| DSH Python SDK | https://github.com/deepseek-ai/deepseek-harness/tree/master/python/sdk |
| 三层轨迹验证器 | https://bojieli.github.io/ai-agent-book/chapter9/trajectory-verifier/ |

重点学习教材第1、2、3、4、7、9章，优先复用现有实验代码。上述路径及接口须在 M0 按实际锁定版本核实。

## 三、整体实验方案

### 3.1 四组实验

| 实验组 | Agent | 核心设计 | 实验目的 |
|---|---|---|---|
| A | Baseline | τ²-bench 原生 Agent | 建立基准 |
| B | Enhanced Agent | 原生 Agent + 算法增强 | 验证算法设计价值 |
| C | DSH Agent | DSH + 同等算法增强 | 验证 Harness 价值 |
| D | Self-Evolving DSH Agent | C + 自动评估与持续进化 | 验证持续进化价值 |

对照关系：

- A vs B：算法设计带来的提升。
- B vs C：Runtime/Harness 差异带来的提升。
- C vs D：自动评估驱动的持续进化带来的提升。

所有实验采用相同的基础模型、业务环境、任务集合、模拟用户和评估标准。

### 3.2 技术选型

| 模块 | 技术方案 |
|---|---|
| 开发语言 | Python，必要时 TypeScript |
| 依赖管理 | uv |
| Baseline Runtime | τ²-bench 原生实现 |
| 增强 Runtime | DeepSeek Harness Python SDK |
| 业务环境 | τ²-bench Retail |
| 工具接入 | MCP |
| 知识检索 | BM25 / Embedding，按需引入 Qdrant |
| 自动评估 | τ²-bench Evaluator + 三层 Verifier |
| 实验记录 | JSONL + SQLite |
| 单元测试 | pytest |
| 版本管理 | Git |
| 实验报告 | Markdown + CSV + 图表 |

优先采用轻量化方案，避免引入不必要的中间件。

## 四、Phase 1：Baseline 复现与评测

### 4.1 开发目标

直接复用 τ²-bench 最新原生 Agent，跑通 Retail Domain，建立可复现的基准实验。

### 4.2 开发任务

- 拉取 τ²-bench 最新代码，记录并锁定 Git Commit。
- 阅读原生 Agent、Orchestrator、Retail Environment 和 Evaluator 源码。
- 梳理业务政策、数据库、工具接口、任务数据结构及原生评估逻辑。
- 配置统一的 Agent LLM、User Simulator LLM 和 Judge LLM。
- 先运行5个任务进行冒烟测试，再进行完整评测。
- 保存完整多轮对话、工具调用、工具回执、最终数据库状态及评估结果。

初始化命令参考：

```bash
git clone https://github.com/sierra-research/tau2-bench
cd tau2-bench
uv sync
uv run tau2 run --help
```

Retail 冒烟测试参考：

```bash
uv run tau2 run \
  --benchmark none \
  --domain retail \
  --language en \
  --num-tasks 5 \
  --num-trials 1 \
  --agent-llm "$AGENT_MODEL" \
  --user-llm "$USER_MODEL" \
  --save-to baseline_smoke
```

实际参数以锁定版本的 CLI 为准。第一阶段优先选择英文环境，中文作为后续泛化实验。

### 4.3 统一评估指标

所有四组实验均采用以下指标。

| 类型 | 指标 | 计算方法 |
|---|---|---|
| 结果 | Task Success Rate | 成功执行次数 / 有效执行次数 |
| 结果 | DB Accuracy | 最终业务状态正确率 |
| 结果 | Communication Accuracy | 必要信息传达正确率 |
| 稳定性 | pass^3 | 同一任务3次均成功的任务比例 |
| 过程 | Tool Execution Success | 成功工具调用数 / 总工具调用数 |
| 过程 | Tool Semantic Accuracy | 工具选择及参数语义正确率 |
| 过程 | Policy Violation Rate | 存在业务违规的轨迹比例 |
| 过程 | False Promise Rate | 存在无依据业务承诺的轨迹比例 |
| 过程 | Over-refusal Rate | 合法可办理任务被错误拒绝的比例 |
| 质量 | Response Quality | 基于 Rubric 的回答质量评分 |
| 效率 | Tool Calls | 平均工具调用次数 |
| 效率 | Token Usage | 平均输入、输出 Token |
| 效率 | Latency | 平均、P50、P95 时延 |
| 效率 | Cost | 单任务及单成功任务成本 |

注意：

1. 保留官方 Reward，不修改原生评分逻辑。
2. 新增过程评估作为独立诊断指标。
3. 不以完全匹配参考工具调用序列作为正确性的必要条件。
4. 基础设施错误、任务失败和评估异常分别统计。
5. 所有指标明确分母、缺失值和 uncertain 的处理方式。

### 4.4 验收标准

- 原生 Agent 可通过统一命令运行。
- 评估结果能够从保存的 Trace 离线复算。
- 输出 Baseline 实验报告及典型成功、失败案例。
- 建立失败分类体系，为 Phase 2 提供依据。

## 五、Phase 2：Enhanced Agent 构建与评测

### 5.1 开发目标

保留 τ²-bench 原生 Agent Runtime，在不更换基础模型的情况下，通过算法及工程设计提升任务成功率和业务合规性。

### 5.2 核心设计及原因

| 增强模块 | 设计方案 | 设计原因 |
|---|---|---|
| Dynamic Context | 按任务进展组织上下文 | 减少无关信息干扰 |
| Skills | 沉淀退货、换货、取消订单等 SOP | 降低复杂流程决策错误 |
| Agentic RAG | 按需检索相关业务政策 | 增强业务规则遵循能力 |
| Tool Routing | 根据业务场景动态暴露工具 | 降低工具误选 |
| State Tracking | 跟踪身份核验、用户确认、订单状态 | 减少多轮状态遗漏 |
| Policy Guard | 在写操作前执行权限及规则校验 | 防止违规办理 |
| Self-check | 回答前核对业务承诺和工具回执 | 减少幻觉及虚假承诺 |

所有增强模块优先根据 Baseline 的真实 Bad Case 决定是否启用，而非盲目叠加。

RAG 与 Skills 必须来自合法业务政策和开发经验，不得读取测试任务的金标答案。

### 5.3 实现方式

继承或扩展原生 LLMAgent，通过自定义 Agent 注册机制接入 τ²-bench。

模块之间保持低耦合，支持通过配置独立启用或关闭。

示例：

```yaml
agent: enhanced
features:
  dynamic_context: true
  skills: true
  rag: true
  tool_routing: true
  state_tracking: true
  policy_guard: true
  self_check: true
```

### 5.4 消融实验

| 子实验 | 设计 |
|---|---|
| B0 | 原生 Agent |
| B1 | B0 + Context / Skills |
| B2 | B1 + RAG / Tool Routing |
| B3 | B2 + State Tracking / Policy Guard |
| B4 | B3 + Self-check |

完成渐进式实验后，对主要有效模块进一步进行单模块移除实验，避免错误归因。

### 5.5 预期效果

- Task Success Rate 相比 Baseline 提升。
- 工具误调用、业务违规及虚假承诺减少。
- pass^3 提升。
- 在可接受的时延和成本范围内获得质量收益。

建议研究目标：任务成功率绝对提升5个百分点以上，业务违规率相对下降30%以上。此处为实验目标，不是已验证结果。

## 六、Phase 3：DSH Agent 构建与评测

### 6.1 开发目标

使用 DeepSeek Harness 替换原生 Agent Runtime，复用 Phase 2 已验证有效的算法设计，研究完整 Harness 能否进一步改善 Agent 表现。

### 6.2 核心设计及原因

| 模块 | 实现方案 | 设计原因 |
|---|---|---|
| Runtime | DSH Agent Loop | 复用成熟的模型驱动运行循环 |
| Context | DSH 上下文管理机制 | 改善长对话及动态上下文组织 |
| Skills | DSH Skill 机制 | 支持业务能力的模块化组织 |
| Tools | MCP Server | 标准化业务工具接入 |
| Session | 独立任务 Session | 实现多轮状态管理和任务隔离 |
| Guard | Hook、Plugin 或工具侧校验 | 确保高风险操作受控 |
| Trace | SDK 事件及工具执行日志 | 支持细粒度评估和失败归因 |

具体 SDK、Plugin、Hook 接口必须以当前源码为准，不得假设存在未经验证的 API。

### 6.3 系统架构

```text
τ²-bench Orchestrator
        │
        ├── User Simulator
        │
        └── DSH Agent Adapter
                │
                └── DSH Runtime
                    ├── Context
                    ├── Skills
                    ├── Policy Guard
                    └── MCP Client
                           │
                     Retail MCP Server
                           │
                     Retail Tools / DB
```

### 6.4 开发任务

1. 跑通 DSH SDK 的最小多轮对话和工具调用示例。
2. 将 Retail Tools 封装为 MCP 服务。
3. 实现 DSHAgentAdapter，接入 τ²-bench。
4. 确保每次工具调用操作的是当前评测任务的同一个业务环境。
5. 转换 DSH 消息及工具事件为统一 Trace。
6. 迁移 Enhanced Agent 的有效模块。
7. 完成与 Baseline、Enhanced Agent 的对照评测。

重点处理 DSH 内部 Agent Loop 与 τ²-bench Orchestrator 的边界：

- Orchestrator 负责用户交互及任务级调度。
- DSH 负责当前客服轮次内部的模型推理和工具执行。
- 禁止两个 Runtime 重复执行同一业务工具。
- 必须记录内部工具调用及结果，不能只记录最终回复。
- 每个任务独立 Session 和业务数据库状态。
- 禁止访问其他任务、测试答案及无关的文件系统工具。

如自定义 Agent 接口不能直接支持该执行模式，开发最小适配层，不修改官方 Reward 语义。

### 6.5 实验设计

| 子实验 | 方案 | 目的 |
|---|---|---|
| C0 | DSH + 原生政策及工具 | 验证基础 Runtime 差异 |
| C1 | DSH + B组相同增强能力 | 公平对比 Harness |
| C2 | C1 + DSH 特有运行机制优化 | 验证 DSH 工程能力 |

C1 作为主对照版本，C2 作为扩展实验。

### 6.6 预期效果

- 多轮复杂任务处理稳定性提升。
- 上下文管理效率改善。
- Skills 与工具的协同能力改善。
- Agent 扩展和迭代更加便利。

DSH 本身不保证任务成功率一定高于 Enhanced Agent。若无提升，需分析额外系统指令、工具协议开销、上下文策略等原因，保留真实结果。

## 七、Phase 4：DSH + 自动评估与持续进化

### 7.1 开发目标

构建基于执行轨迹的自动化优化闭环，使 Agent 能够从真实失败中提取经验、生成优化方案、完成回归评估并迭代版本。

重点复用教材第9章的配套实验。

### 7.2 自动评估系统

| 层次 | 评估模块 | 实现方式 |
|---|---|---|
| 结果层 | Result Verifier | τ²-bench 原生 Evaluator |
| 过程层 | Process Verifier | 业务规则、工具轨迹、状态校验 |
| 质量层 | Quality Judge | LLM-as-a-Judge + Rubric |

参考实验9-1，评估结果应包含：

- 失败维度；
- 证据所在轮次；
- 预期行为与实际行为；
- 失败根因；
- 置信度；
- 推荐优化对象。

先复现教材提供的正常退款、虚假承诺、违规泄露、过度拒绝四类样例，再扩充 Retail 专属校准集。

低置信度、无法解析和存在争议的诊断进入人工复核，不直接用于自动优化。

### 7.3 失败归因与优化策略

| 失败类型 | 优化对象 | 优化方式 |
|---|---|---|
| 业务知识缺失 | Knowledge | 补充或修正知识 |
| 政策召回错误 | RAG | 优化切分、检索及排序 |
| 指令理解错误 | Prompt | 自动生成指令补丁 |
| 复杂流程错误 | Skill | 更新业务 SOP |
| 工具参数错误 | Tool | 优化描述、Schema 和校验 |
| 多轮状态遗漏 | Context | 优化状态跟踪和上下文组织 |
| 违规业务操作 | Harness | 增加强制执行约束 |
| 虚假业务承诺 | Verifier | 增强事实与工具回执核验 |

### 7.4 持续进化架构

```text
Agent 批量执行
      ↓
Trace Collector
      ↓
三层 Verifier
      ↓
Failure Analyzer
      ↓
Bad Case 聚类与根因定位
      ↓
Optimizer 生成候选补丁
      ↓
Reviewer 独立审核
      ↓
目标评估 + 回归评估
      ↓
Release Gate
   ├── Pass：接受新版本
   └── Fail：拒绝 / 回滚
```

### 7.5 迭代实验示例

用户要求退货，Agent 未取得明确确认就执行了退货工具。

- Verifier：检测到未确认即执行写操作。
- Analyzer：定位为业务流程约束不足。
- Optimizer：生成退货 Skill 补丁和工具侧前置校验建议。
- Reviewer：检查补丁是否符合现行业务政策。
- Evaluator：重新运行同类任务及其他业务回归任务。
- Release Gate：满足验收标准后才接受修改。

### 7.6 进化策略对照

| 实验组 | 策略 |
|---|---|
| D0 | 静态 DSH，不进化 |
| D1 | 仅追加失败经验 |
| D2 | 自动优化 Prompt / Skills |
| D3 | 分类归因 + 多模块优化 + 回归门禁 |

默认只允许自动生成 Prompt、Skill 和检索配置候选补丁。工具权限、核心业务代码和 Harness 安全约束的修改需额外人工批准。

禁止 Optimizer 修改评估答案、测试任务、官方 Reward、发布门禁或自身权限。

### 7.7 进化评估

- Learning：目标错误是否得到修复。
- Transfer：相似但未见过的任务是否得到改善。
- Adaptation：业务政策变化后是否正确适应。
- Retention：旧能力是否发生退化。
- Efficiency：每轮迭代的模型成本及收益。

默认开展3轮迭代，每轮独立记录补丁、实验结果及接受或拒绝的原因。

## 八、统一实验规范

### 8.1 数据隔离

优先使用最新版 Retail 数据及官方冻结任务集合。

- Smoke Set：5个开发冒烟任务。
- Dev Set：用于失败分析及优化。
- Regression Set：用于回归验证和候选版本选择。
- Test Set：独立封存，仅用于最终评估。

优先将官方冻结的 Retail 50任务作为最终测试集（以 M0 核实的版本为准），从剩余任务构造开发集和回归集。

如当前版本没有足够的非冻结任务，则另行构造合规开发任务或采用明确标识的自定义划分。

不得将测试集失败轨迹用于 Prompt、Skill 或 Harness 优化。跨语言的同源任务也不能作为独立未见样本。

### 8.2 控制变量

四组实验统一锁定：

- 基础模型及模型参数；
- User Simulator 模型；
- Judge 模型及评估 Prompt；
- τ²-bench 版本；
- 任务 ID、语言、业务数据库、政策；
- 最大交互轮数、超时及 Token 预算；
- 随机种子及重复实验次数。

开发阶段每个任务运行1次；最终实验每个任务至少运行3次。

如采用50个独立测试任务，四个主实验组最终至少产生600条完整执行轨迹。

### 8.3 最终实验结果表

以下为待填充的真实实验结果，禁止编造数据。

| 指标 | A | B | C | D |
|---|---|---|---|---|
| Task Success Rate | 待测 | 待测 | 待测 | 待测 |
| DB Accuracy | 待测 | 待测 | 待测 | 待测 |
| pass^3 | 待测 | 待测 | 待测 | 待测 |
| Policy Violation Rate | 待测 | 待测 | 待测 | 待测 |
| False Promise Rate | 待测 | 待测 | 待测 | 待测 |
| Over-refusal Rate | 待测 | 待测 | 待测 | 待测 |
| 平均工具调用数 | 待测 | 待测 | 待测 | 待测 |
| 平均 Token | 待测 | 待测 | 待测 | 待测 |
| P95 Latency | 待测 | 待测 | 待测 | 待测 |
| 单任务成本 | 待测 | 待测 | 待测 | 待测 |

报告同时给出绝对变化、相对变化、按任务类别的结果，以及基于任务级配对 Bootstrap 的95%置信区间。

### 8.4 进化发布门禁

候选版本必须满足：

- 目标 Bad Case 明显改善；
- 回归任务成功率不低于上一版本的预设容忍范围；
- 不引入新的严重权限、隐私或业务安全问题；
- 不突破预设时延及成本预算；
- 单元测试和集成测试通过；
- 修改记录可审计、可回滚。

最终测试集不得作为反复迭代的发布门禁。

## 九、项目目录结构

```text
retail-agent-evolution-lab/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── uv.lock
├── .env.example
├── configs/
│   ├── baseline.yaml
│   ├── enhanced.yaml
│   ├── dsh.yaml
│   └── evolution.yaml
├── upstream/
│   └── tau2-bench/
├── src/
│   ├── agents/
│   │   ├── baseline/
│   │   ├── enhanced/
│   │   └── dsh/
│   ├── adapters/
│   ├── context/
│   ├── skills/
│   ├── rag/
│   ├── tools/
│   ├── evaluation/
│   │   ├── result_verifier.py
│   │   ├── process_verifier.py
│   │   └── quality_judge.py
│   └── evolution/
│       ├── analyzer.py
│       ├── optimizer.py
│       ├── reviewer.py
│       └── release_gate.py
├── data/
│   ├── splits/
│   └── calibration/
├── scripts/
├── tests/
├── experiments/
├── reports/
└── docs/
    ├── DESIGN.md
    ├── DEVELOPMENT_PLAN.md
    ├── PROGRESS.md
    └── DECISIONS.md
```

上游代码尽量通过 Git Submodule 或锁定依赖引用，避免大规模修改。

## 十、开发里程碑

| 里程碑 | 核心任务 | 交付物 |
|---|---|---|
| M0 | 调研源码及初始化项目 | 架构文档、版本锁定、环境配置 |
| M1 | Baseline 复现 | 可运行代码、基准评估报告 |
| M2 | Enhanced Agent | 增强模块、消融实验报告 |
| M3 | DSH Agent | SDK/MCP 适配层、对照实验报告 |
| M4 | 自动评估 | 三层 Verifier、校准集、失败归因 |
| M5 | 持续进化 | Optimizer、Reviewer、回归门禁 |
| M6 | 最终实验 | 四组对照报告、泛化与抗遗忘分析 |

基础过程 Verifier 在 M1 建立，M4 在其基础上扩展为完整自动诊断系统，确保前后实验评估口径一致。

## 十一、对 Coding Agent 的开发要求

1. 按里程碑逐步开发，不一次性生成整个项目。
2. 每个阶段先阅读官方源码，说明技术方案和设计原因，再编码实现。
3. 优先复用原书实验、τ²-bench 和 DSH 原生能力。
4. 每个模块必须提供单元测试或集成测试。
5. 每个实验必须保存配置、原始 Trace、指标和失败分析。
6. 真实 API 调用前配置并核查实验预算，不擅自启动大规模付费实验。
7. 禁止硬编码答案、修改评估标准或伪造实验结果。
8. 每个里程碑完成后独立提交 Git Commit，更新 PROGRESS.md。
9. 遇到框架接口不兼容，先完成最小可行性验证，再决定适配方案。
10. API Key 仅通过环境变量注入，不写入代码、报告或日志。

## 十二、当前执行任务

暂时只执行 M0 和 M1。若通过 DS-Bot 组织开发，应先按项目启动指令完成团队组建及计划审查，经用户确认后再开始执行。

具体要求：

- 拉取并分析最新 τ²-bench 源码。
- 核实 Retail 数据规模、数据划分和原生 Agent 实现。
- 完成项目初始化和架构设计文档。
- 实现统一实验入口及 Trace 数据结构。
- 完成 Baseline 结果指标和过程指标评估器。
- 在预算获批后运行5个任务的冒烟测试。
- 输出真实实验结果、典型失败案例和后续 Enhanced Agent 设计建议。

M1 完成后进行人工 Review，确认实验方案和预算，再进入 M2。

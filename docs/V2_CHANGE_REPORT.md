# V2 开发计划变更报告（2026-11-25）

- 依据：用户《retail-agent-evolution-lab V2 开发计划变更指令》（504 行，2026-11-25）；四份影响分析 `docs/reviews/V2-{PM,Dev,Evaluator,Reviewer}.md`；基线 HEAD `cc551ea`。
- 状态：**分析完成，未进入实施**；本轮 0 次付费模型调用；M1-3 档③仍为 BLOCKED（0 判定、$0），不标 DONE。
- 结论：方向可保留，但当前不能直接开跑。最优先是把 8787 网关的“模型可见性 + reasoning_effort 到达最终请求”做成可验证能力；在此之前，模型迁移、九维评测和预算都只能算提案。

## 一、当前最值得优先执行的调整

**P0：先做网关能力扩展与零成本 wire 验证，不先改模型栈。** 现有网关只实现 Anthropic Messages 协议，`/v1/chat/completions` 返回 404；`reasoning_effort` 在 LiteLLM 与网关两层都被丢弃，“设 none”和“没传”在协议层同形。若直接开跑，拿到的会是“不知道模型有没有思考”的轨迹，事后无法复核。

第二优先是 Model Profile 与三角色绑定；第三是九维协议冻结与 Dev 30 标定。完整归因、跨轨迹分析和自动进化留到 M4/M5，不在 M1 一次性铺开。

## 二、已有成果：保留、暂停、重新验收

| 对象 | 处置 | 说明 |
|---|---|---|
| M0 全部验收记录 | **保留** | M0 ACCEPTED 不回炉；M0-2 DSH Spike 继续跟踪，最迟 M2-1 前重决 |
| M1-1 五条 smoke | **保留，标 legacy** | n=5 只证明链路，不作新基线 |
| M1-2 `m1-A-001` | **保留 DONE，冻结为 `legacy-glm5`** | 150 trials、TSR 76.67%、pass³ 60.0%、$14.9218；只作历史基线，禁止与新栈横比 |
| M1-3 档③ | **暂停，保留 BLOCKED** | 0 判定/$0；GLM-5 judge 重跑不再恢复；新 Judge 复评另立任务、另批预算 |
| M1-4 / M1-5 | **改名并重设验收** | M1-4 改为“新基线报告 + 基础失败分类”，M1-5 改为“M1 V2 验收”；旧基线只作附录 |
| Q7 十二组配置 | **保留配置，暂不启动** | 按新模型重报价、重排依赖；不继承旧 $232.78 估价 |
| 旧 `DEVELOPMENT_PLAN_V2.md` | **保留原件** | 已过 PLAN-004；新变更建议升 V2.1，不能直接覆盖 |

## 三、新旧计划差异

| 维度 | 既有批准口径 | V2 变更 | 影响 |
|---|---|---|---|
| 角色模型 | Agent/User/Judge 均 GLM-5 | User `zai.glm-5`、Agent `moonshotai.kimi-k3`、Judge `moonshotai.kimi-k3.1`，均 effort=none | 旧 run 全部降为历史；需 Model Profile + 请求级核验 |
| 基线 | M1-2 为当前基线 | 新 K3 栈另立 baseline | 必须新 run_id；旧 A 只归档 |
| Judge | GLM-5，M1-3 BLOCKED | K3.1 配对复评 48/81 | 同时换模型和 effort，只能叫组合敏感性，不是纯模型消融 |
| 指标 | 原生 TSR/reward/pass^k + 三层 | 原生保留；新增 D1–D9、Gate Case 分类、分账 | 扩展指标不得替换原生指标或改分母 |
| Trace | model/tool/DB/judge 证据 | 新增 Context/Skill/Verification/Correction/Evaluation | schema v2；旧 trace 只读，不覆盖 frozen |
| 归因 | 失败分类较粗 | C/T/V/M/O 两级 + 四阶段验证 | M1 只做 Stage1/2 原型；准确率验收留 M4 |
| 里程碑 | M1 基线、M4 自动评估、M5 进化 | M1 变重、M2 扩容、M4/M5 依赖后移 | 见下节任务重排 |
| 预算/Q7 | M1 ≤$21；Q7 $232.78 暂缓 | 新模型价未知；Q7 重估、不启动 | 旧额度不自动继承，全部另批 |

## 四、调整后的里程碑、任务依赖与验收

**M1 建议任务（编号待 PM 落 TASKS）：**

| ID | 任务 | 负责人 | 依赖 | 验收要点 |
|---|---|---|---|---|
| M1-6 | Model Profile + 三角色兼容性 | Dev | 用户批准 | 三角色实际请求带 model/provider/region/api/effort/temp/max_tokens；none 到达 wire；无静默 fallback；先零成本，付费探针另批 |
| M1-7 | Trace v2 + 九维契约 | Dev | M1-6 | 覆盖 Model Call/Context/Tools/Environment/Verification/Correction/Evaluation；evidence_refs + 哈希；旧 trace 可读 |
| M1-8 | 九维协议 + 小标定集 | Evaluator | M1-7 | D1–D9、Gate、人工金标、κ/P/R/F1；D7 无模块记 N/A；只用 Dev/Regression，不碰 Test/Holdout |
| M1-9 | Judge 配对复评 | Evaluator | M1-6、M1-2 | 48 calls/81 assertions；报翻转数/率+CI+FP/FN 抽检+人工复核+成本；不改 M1-2 数字 |
| M1-10 | K3 新 Baseline 50×3 | Dev | M1-6/7、预算 | 独立 run_id；TSR/pass³/CI/成本/异常；不与旧基线混合 |
| M1-4 | 新基线报告 + 基础失败分类 | Evaluator | M1-8/9/10 | 原生与九维分栏；失败分 Agent/环境/UserSim/Evaluator |
| M1-5 | M1 V2 验收 | Reviewer | M1-4 | 0 BLOCKER；可独立复算；旧 M1-2 只作历史 |

关键路径：**M1-6 → M1-7 → M1-10 → M1-4 → M1-5**；M1-8 与 M1-9 可并行。**新 A 基线冻结前，不允许启动 B/C/D 正式对比。**

**M2–M6：** M2 先关 M0-2 DSH Spike，再做 B 组 Context/Tool/Skill + 在线 verifier/corrector；M3 DSH 接入并与 B 同能力；M4 完整九维 + 归因 Stage1–4 + 归因器标定；M5 Root Cause Validator→Planner→Optimizer→Reviewer→Regression→Release Gate；M6 A/B/C/D、Q7、Holdout 最终一次。D 组进化只能用授权开发数据。

## 五、模型接入可行性、阻塞与解决方案

| 项 | 实测/证据 | 判断 |
|---|---|---|
| 网关协议 | 只有 `/v1/messages`；`/v1/chat/completions` 404；`/v1/models` 只返回硬编码 `zai.glm-5` | V2“优先 OpenAI-compatible”当前不成立；不建议为 V2 重写第二套协议 |
| reasoning_effort | LiteLLM 将 `none` 映射为 `thinking=None` 后丢弃；网关 `to_converse` 不转发 reasoning/thinking | “none”不可表达、不可证实；需扩网关显式写 `additionalModelRequestFields` 并回显 wire 哈希 |
| 凭据 | `KARE_GATEWAY_KEY` 缺失；现有 `OPENAI_API_KEY` 对 8787 为 401 | 硬阻塞；需用户通过安全机制补 key |
| 模型 ID/Region | K3 建议 `global.moonshotai.kimi-k3`，K3.1 建议 `global.moonshotai.kimi-k3.1`；网关 region 固定 us-west-2，`body.model` 透传 | 账户权限、Inference Profile、单价均未实测，不能写成已通过 |
| 缓存/结构化输出 | 网关不转 `cache_control`，usage 无 cache token；只支持 toolUse，不走 `response_format` | 缓存与结构化输出能力暂报“不支持/未测” |
| Judge 同源 | K3.1 判 K3 属同厂 | 只能做一致性/翻转分析，需 10% GLM-5 交叉判 + 人工盲评 |

**建议方案：**
1. 扩展现有网关：`additionalModelRequestFields` 直通 + `cachePoint` 映射 + 响应头 `x-kare-wire-sha256`；单测断言 `reasoning_effort:"none"` 出现在 wire body。
2. 三级验证：L1 wire body 单测；L2 客户端比对 `x-kare-wire-sha256`；L3 每模型 1 次极小付费探针（另批预算）。
3. Model Profile 版本化：`configs/models/<role>.<model>.vN.yaml`，frozen 记三份 profile sha256 + 每次调用 wire 哈希；`--model-profile` 三件套缺一拒绝开跑。
4. 价目表升版：补 K3/K3.1 与 cache 单价； roles 按 profile 引用，不写死模型名。

## 六、分项预算（估算，未执行、未批准）

Evaluator 按“token 量与 M1-A-001 相同”假设给出的区间，Kimi 单价未确认：

| 项 | 估算（USD） |
|---|---|
| M1-6/8/9/10 之外的 M1.5 小项（Smoke 5×1、Judge 复评、Dev 30×1、九维 240 calls、归因 35 条） | **$5.28 / $10.36 / $15.85**（GLM 等价 / $2/$8 / $3/$15 三档） |
| 新模型 Baseline Test 50×3 | **$14.92 / $28.47 / $42.47** |
| Test 九维 150×7（仅最终报告） | **$5.49 / $10.25 / $17.40** |

- 旧 M1 ≤$21、M1-3 ≤$0.54 **不自动继承**；M1-6 付费探针、M1-9 Judge 复评、M1-10 Baseline 必须分项报批。
- 本轮 0 支出；M1-3 档③仍为 0 判定/$0。
- 建议先批“网关扩展 + 零成本单测”，再批“≤$2 的 wire 探针 + 5 条 smoke”，最后按实际单价报 Baseline。

## 七、需要用户决策

1. **版本名**：建议 **V2.1**（保留已批 V2 原件，增量修订）；若认为模型栈变化足够大，用 V3。需确认是否重走 Full Review。
2. **旧基线定位**：建议 M1-1/M1-2 保留 DONE，标 `legacy-glm5`，不重验收、不横比；新 K3 基线另立 run_id。
3. **网关路线**：建议扩展现有 Anthropic Messages 网关，不重写 OpenAI-compatible 第二套协议；若必须 OpenAI-compatible，需要单独立项和预算。
4. **付费探针**：是否批准“网关扩展后 ≤$2 的 wire 探针 + 5 条 smoke”；Baseline 预算待 Kimi 单价和 smoke 结果后再报。
5. **D7 组别冲突**：PM 写“A/C 无在线质检 → N/A”，Evaluator 写“A/B → N/A”，两份分析冲突；必须在 M1-8 前钉死，否则九维分母不可比。
6. **Q7**：保留 12 组配置，按新模型重报价、重排依赖，**本轮不启动**。

## 八、接下来最优先执行的 3 项

1. **网关扩展 + wire 哈希单测**（Dev，零成本）：先证明 `none` 能写进最终请求；不成立就停，不静默 fallback。
2. **Model Profile + 三角色能力 Spike**（Dev，先零成本检查；付费探针待批）：模型 ID/Region/工具调用/结构化输出/usage/成本逐项取证。
3. **EVAL-PROTOCOL v1 + Dev 30 标定方案**（Evaluator）：冻结 D1–D9、Gate、D7 适用组别、κ/P/R/F1 与人工复核；不碰 Test/Holdout。

M1-9 Judge 复评在网关与 key 就绪后启动，按新预算、组合敏感性实验命名；M1-10 新 Baseline 在 M1-6/7 通过后报批。

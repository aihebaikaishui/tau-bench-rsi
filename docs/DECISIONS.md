# DECISIONS — 技术决策记录（ADR）

格式：编号 / 日期 / 决策 / 背景 / 备选 / 理由 / 影响 / 状态

## ADR-0001 文档所有权与单一事实来源

- 日期：2026-11-24
- 决策：Git 文档是唯一共享事实来源；每个文件只有一名 Owner（见 AGENTS.md 第 3 节）。
- 备选：Bot 各自私有记忆 + 口头同步。
- 理由：多 Bot 并发工作时，私有记忆不可审计、无法合并、容易互相覆盖。
- 影响：Bot 的重大结论必须落文件；非 Owner 只读。
- 状态：ACCEPTED

## ADR-0002 官方 Reward 为主口径，过程指标只做诊断

- 日期：2026-11-24
- 决策：不改官方 Reward / 金标 / Test Set；自研过程指标只用于定位问题。
- 备选：自定义综合评分作为主指标。
- 理由：自定义评分不可比、易被优化，会破坏四组实验的可比性。
- 影响：报告同时给官方结果与过程诊断，但不混算。
- 状态：ACCEPTED

## ADR-0003 Git 分支模型

- 日期：2026-11-24
- 决策：`main` 保护，开发在 `feat/<task-id>` 分支或独立 worktree；Chief/PM 合并。
- 备选：全员直接推 main。
- 理由：避免同时改同一文件、便于回滚与审核留痕。
- 影响：Dev 每任务一个分支，Reviewer 按分支审。
- 状态：ACCEPTED

## ADR-0004 上游 τ²-bench 以「本地克隆 + gitignore 排除」引用，不用 submodule

- 日期：2026-11-24
- 背景：M0-1 需要在 `upstream/tau2-bench` 有可读源码与可跑 CLI 的锁定版本；实测该克隆 1.4G（含 `.uv-cache`、数据与示例），不可能进主仓。M0-3a 需明确「上游怎么引用」。
- 决策：`upstream/` 整体写入 `.gitignore`，永不提交；上游版本只通过 40 位 commit SHA 锁定，SHA + clone 日期 + 复现命令记录在 `docs/M0-UPSTREAM.md`（M0-1 产出），并作为 `pyproject.toml` 的 uv path 依赖目标。`data/` 只提交我们自己的 `splits/`、`manifest`、`README`，官方原始数据集（`data/raw/`、`data/datasets/`、`data/tau2/`）一律忽略。
- 备选：① git submodule（只提交 gitlink）；② 直接把上游 vendored 进主仓。
- 理由：① 本项目明确不改上游业务代码（见 `docs/reviews/Dev.md` B2：只做包装脚本注册自定义 Agent，不 patch `registry.py`），锁一个 SHA 已足够审计；submodule 会把 `--recursive` 拉取、1.4G 克隆和 `.uv-cache` 污染成本加到每个 clone/CI 上，收益只是「gitlink 可见」，不划算。② vendored 会把 1.4G 和上游历史塞进我们的仓库，且每次同步产生巨大 diff。
- 影响：新机器 / CI 首次使用需执行 README 里的 `git clone https://github.com/sierra-research/tau2-bench upstream/tau2-bench && git -C upstream/tau2-bench checkout <SHA>`；若 SHA 记录缺失，视为 M0-1 未完成。上游目录不参与 `git status`，不会误提交。
- 状态：ACCEPTED

## ADR-0005 成本记账：单价表外置 + 版本冻结 + judge 调用级补记

- 日期：2026-11-24
- 背景：PC-004/PC-010 要求成本 = Σ(角色 token × 单价) + judge 调用。上游 `get_cost` 只汇总 agent + user（`src/tau2/utils/llm_utils.py:778`），judge 的 token/调用不进 `SimulationRun.reward_info`；若单价写死在代码里，换价/换模型无法追溯旧 run 成本。
- 决策：
  1. 单价表外置为 `configs/pricing.yaml`，带 `version`、`effective_date`、`source.url` + `source.queried_at`，按角色（agent / user_simulator / judge）与 input/output 分列；代码只读表，不写死单价。
  2. 每个 run 把 price table 的 version 与文件 sha256 写进 `experiments/<id>/frozen.json`；`trace.jsonl` 每条 agent / user / judge 调用事件记 `price_table_version`。
  3. 口径：`cost = tokens_in/1e6*price_in + tokens_out/1e6*price_out`，按角色分别汇总到 run 与配置后相加；judge 单列，不与 agent/user 混算。缺失 token 记 `N/A`，不补 0、不估算。
  4. 网关实际计费与价目表不一致时以账单为准，并在 run 目录留 `prices_reconciliation`（差额、采用哪份、日期），不得静默改口径；改价/改口径升 `version` 并同步本节。
- 备选：① 单价硬编码在常量模块（被否：不可追溯、换价即污染历史）；② 直接信上游 `get_cost`（被否：缺 judge 侧，成本系统性低估）；③ 用网关账单做唯一来源（被否：M0/M1 期间拿不到逐调用账单，只能做事后对账）。
- 理由：实验可比性依赖成本口径可复现；外置 + 版本号是同时满足「可审计」与「不改上游」的最小方案。
- 影响：M0-4 的 `frozen.json` / trace schema 必须落 `price_table_version` 与 judge 调用级字段（模型 / prompt hash / tokens / 单价版本）；首次付费前须核对 AWS 官方价目页一次。
- 状态：ACCEPTED（PM 2026-11-24 确认口径；字段表随 M0-4 落地）

## ADR-0006 根项目用 uv path 依赖 + 显式 commit 断言锁上游；结果回拷 `experiments/`

- 日期：2026-11-24（M0-3b）
- 背景：M0-3b 要求「pyproject/uv.lock 用 path 依赖锁 commit」「`save_to` 默认落 `upstream/tau2-bench/data/simulations/`（clone 不入库），入口必须显式设 `TAU2_DATA_DIR` 或把结果拷进 `experiments/`，并验证一次真实路径」。同时 `src/tau2/cli.py:79-83` 的 `--agent` `choices` 在 parser 构造时求值，外部 agent 必须早于 parser 注册。
- 决策：
  1. `pyproject.toml` 以 `[tool.uv.sources] tau2 = { path = "upstream/tau2-bench", editable = true }` 引用上游；`uv.lock` 记录 `tau2 2.0.0` + `editable = "upstream/tau2-bench"`。
  2. **uv.lock 对 path 依赖只锁版本、不锁 commit**，所以 commit 单独记在 `[tool.retail-lab.upstream] commit`，由 `src/retail_lab/upstream.py:ensure_locked()` 在每次入口启动时断言「HEAD == 锁定 commit 且工作树干净」，并配 `scripts/check_upstream.py` 与 `tests/test_entrypoint.py` 双重校验（测试里另写死一份 SHA 与 `docs/M0-UPSTREAM.md` 交叉）。
  3. `TAU2_DATA_DIR` **不能**指向 `experiments/`：`src/tau2/utils/utils.py:17-25` 用它同时定位输入（`tau2/domains/...`）与输出（`data/simulations/`，`src/tau2/runner/batch.py:1226`）。故入口把它钉到 `upstream/tau2-bench/data` 绝对路径，run 结束后把新增 run 目录回拷 `experiments/<run_name>/`。
  4. 自定义 Agent 注册集中在 `src/retail_lab/agents/__init__.py:register_all()`（幂等，先查后注册，避免 `src/tau2/registry.py:112` 起的重名 `ValueError`），由 `scripts/run_tau2.py` 在 `tau2.cli.main()` 之前调用；工厂签名按 `src/tau2/runner/build.py:166` 的调用方式接受 `tools`/`domain_policy`/`**kwargs`。
- 备选：① 上游用 git submodule（ADR-0004 已否，1.4G）；② 只在 README 里写「记得用某个 commit」（被否：无法机检，漂移静默）；③ 把 `TAU2_DATA_DIR` 指到 `experiments/` 并复制一份数据进去（被否：33MB 数据入库、与冻结 sha 校验双份维护）；④ 用 `--save-to` 指向绝对路径（被否：`batch.py:1226` 是 `DATA_DIR / "simulations" / run_name`，绝对路径会被拼进 simulations 下，行为不可控）。
- 影响：新机器需先 clone+checkout 上游才能 `uv sync`（README 第 1 步）；上游一旦被改入口直接拒跑；judge 换模型**不再走文件 patch**（ADR-0008 运行时覆盖），`configs/patches/` 只留档。`uv.lock` 的 registry 指向 `mirrors.aliyun.com`（锁定时 pypi.org 不可达），换网络可用 `UV_DEFAULT_INDEX` 覆盖，哈希不变。
- 锁定时的实际索引（`uv sync` 环境变量，2026-11-24）：`UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple`、`UV_CACHE_DIR=$PWD/upstream/tau2-bench/.uv-cache`；生成的 `uv.lock` 中 `registry = "https://mirrors.aliyun.com/pypi/simple"` 共 82 处、包文件 URL 前缀 `https://mirrors.aliyun.com/pypi/packages` 共 1703 处，`pypi.org` 出现 0 次。复原到官方源需在可访问 pypi.org 的机器上 `uv lock --default-index https://pypi.org/simple` 重生成并复核 sha。
- 状态：ACCEPTED

## ADR-0007 写 trace 的唯一入口是 `scripts/run_trace.py`（in-process 直调 `run_simulation`）

- 日期：2026-11-24（M0-4 ④，与 DESIGN §5.11 同步）
- 背景：`tau2 run --benchmark text` 在 benchmark 模式下强制 `workers>=1`（`src/tau2/runner/cli.py:284-296`，`DEFAULT_BENCHMARK_WORKERS=1`、`src/tau2/config.py:319`），`batch.py:1074-1078` 走 `drive_batches()` → `controller.py:375-389 _spawn_worker` 起独立子进程。我们的 `judge_calls()`、成本记账、`Environment` 引用都是**父进程内存状态**，子进程里产出的消息回不来，`judge_call` 记录与 `cost_by_role.judge` 会静默为空；`--save-to` 也只落上游 `data/simulations/<run>/results.json`（`batch.py:1226-1227`），不是可校验的 trace。
- 决策：产出 trace 只允许 `scripts/run_trace.py`——进程内直接构造 `build_text_orchestrator()`（`src/tau2/runner/build.py:570`）并调 `run_simulation()`（`src/tau2/runner/simulation.py:20`），一进程一 run；`--benchmark` 路径明确**不产 trace**，只用于人工探索。脚本启动即校验 `task_ids ⊆ 冻结划分`（`data/splits/retail50/`）且 Test 必须是整份 50 条，不符 exit 2。
- 备选：① 继续用 `--benchmark` + 事后从 `results.json` 反推 trace（被否：无 judge 记账、无逐消息成本、无 DB 快照）；② 改成 `--workers 0` 让上游跑单进程（被否：`cli.py:284-296` 强制 ≥1，要改上游）；③ 在 worker 内部自己写 trace（被否：多进程并发追加同一 JSONL，行序与 `trace_sha256` 不可复现）。
- 影响：`docs/DEVELOPMENT_PLAN_V2.md` §4.2 的 Test 命令需由 PM 走 PC 改成 `scripts/run_trace.py`（跨文件，Dev 不改）；`tau2 run` 仍保留给人工探索，但其输出不得进报告当证据。
- 状态：ACCEPTED（M0-4 ④ 已按此实现）

## ADR-0008：judge 换 GLM-5 用运行时覆盖，不改上游文件

- 日期：2026-11-24（M0-3b 返工）
- 背景：Reviewer 的 BLOCKER——`ensure_locked()` 要求上游工作树干净，而换 judge 的唯一办法曾被写成「apply `configs/patches/0001-judge-glm5.patch`」，patch 一 apply 工作树就脏，门禁要么失效要么永远拒跑。
- 决策：**不打文件 patch，改运行时覆盖**。`src/tau2/evaluator/evaluator_nl_assertions.py:3` 按值导入常量，但 `:118`/`:121` 是调用时查模块全局，所以覆盖 `tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS(_ARGS)` 即生效，`tau2.config` 同名常量同步改。实现集中在 `src/retail_lab/judge.py`，`scripts/run_tau2.py` 在 `tau2.cli.main()` 之前调用 `apply_judge_override()` 并 `require_judge_override()` 兜底。
- 默认值：model `anthropic/zai.glm-5`、`api_base=http://127.0.0.1:8787`、args 沿用上游 `{"reasoning_effort": "low"}`（上游默认 `gpt-5.4-mini-2026-03-17` + 同 args，`config.py:49-50`）⇒ `is_upstream_default=false`；密钥依次读 `RETAIL_LAB_JUDGE_API_KEY` / `KARE_GATEWAY_KEY` / `RETAIL_LAB_JUDGE_API_KEY_FILE`。
- 2026-11-24 修订（Reviewer B1）：benchmark 模式强制 `workers>=1`（`src/tau2/runner/cli.py:284-296`），`controller.py:375-389` 用 `subprocess.Popen([sys.executable, "-m", "tau2.runner.worker"], env=os.environ.copy())` 起独立解释器，父进程覆盖传不过去。补 `scripts/judge_boot/sitecustomize.py`：`run_tau2.py` 把该目录前插 `PYTHONPATH` 并设 `KARE_JUDGE_CONFIG`，子进程启动时自动 `apply_judge_override()`；配置非法/`retail_lab` 不可导入时写 stderr 后 `os._exit(78)`（`raise` 会被 `site.execsitecustomize()` 吞掉，实测 rc=0 照跑）。备选「改上游 controller 加启动器」被否（要动上游代码，违背门禁纪律）。
- 2026-11-24 实测修正：8787 网关是 **Anthropic Messages 协议**（`/v1/messages` 200、`/v1/chat/completions` 404），故前缀用 `anthropic/`；GLM-5 输出带 ```json 围栏，需在 `generate` 包装里剥离，否则上游 `json.loads` 崩。
- 备选：① 继续用文件 patch + 给门禁加「已登记 patch」豁免（被否：豁免条件靠人维护，等于自己削门禁）；② 用 `TAU2_*` 环境变量（被否：该版本没有 judge 相关环境变量，全仓 grep 为空）；③ fork 上游仓库并改常量（被否：违背「不修改上游」纪律，两份源码无法用 commit sha 对齐）。
- 影响：`frozen.json` 的 judge 块必须来自 `judge_record()`（`model`/`args`/`source`/`is_upstream_default`/`upstream_original`/`applied_at`/`code_commit`/`api_key_source`）；`configs/patches/0001-judge-glm5.patch` 标记「不采用」只留档；Judge 行为与上游默认不同，M1 报告不得与官方榜单分数直接横比。
- 状态：ACCEPTED

## ADR-0009：实验产物入库只放 `frozen.json`，trace 不入库

- 日期：2026-11-24（M0-4 ④ 标定收口）
- 背景：5 条 smoke 标定产出两份 `trace.jsonl`，合计 7.4MB（`m0-calib/task3` 约 1.5MB/36 条、`m0-calib/rest` 约 5.9MB/121 条）；`frozen.json` 各约 3.3KB。trace 会随任务数线性膨胀（M1 的 50 条 × 多 trial 是几十 MB 级），直接入库会让仓库迅速不可用，且 Git 对行式 JSONL 的 diff 没有价值。
- 决策：**入库只放 `frozen.json`，`experiments/**/trace.jsonl` 进 `.gitignore`**。
  - `frozen.json` 记录 run 的全部「配置侧」事实：上游 commit/版本、`pricing`（版本 + 文件 sha256）、`task_ids` + `task_ids_sha256` + `tasks_sha256`、`seed`/`num_trials`/`max_steps`、`budget`、`judges.nl_assertions`（`judge_record()` 原样嵌入），以及 `finish.trace_sha256` + `finish.verdicts_sha256`。
  - 因此**证据 = 配置 + hash + 可重跑命令**：任何人按同一 `frozen.json` 重跑，得到同一个 `trace_sha256`；要复核具体记录时按需重跑或让产出方临时提供 trace。
  - 需要贴具体记录做证据时，把**局部记录片段**（几行 JSON）写进文档，不整份入库。
- 备选：① 整份 trace 入库（被否：几十 MB 级、行式 diff 无信息、会把仓库变成数据盘）；② 用 Git LFS 存 trace（被否：M0 阶段引入额外基础设施与配额依赖，且 LFS 指针本身不可读）；③ 只存压缩包 `trace.jsonl.gz`（被否：二进制 blob 同样不可 review，压缩后仍有 MB 级）。
- 影响：`docs/DESIGN.md §5.10` 的证据计划改以 `frozen.json` + `finish.trace_sha256` 为准；`experiments/` 下只提交 `frozen.json`（以及将来少量汇总 `report.md`/`metrics.json`）。已提交的标定产物：`experiments/m0-calib/task3/frozen.json`、`experiments/m0-calib/rest/frozen.json`。
- 状态：ACCEPTED

## ADR-0010：汇率、预算上限与 run 参数外部化；`is_upstream_default` 三处同义

- 日期：2026-11-24（M0-4 ④ 评审 MAJOR/MINOR 收口）
- 背景：① `frozen.agent.is_upstream_default=true` 同时 `model="anthropic/zai.glm-5"`，而 judge 侧同名字段因「只换模型」是 `false` —— 同一个键两套语义，M1 报告会自相矛盾；② 预算上限、汇率被写进脚本常量，等于脚本替用户设限，且汇率变动会与 `docs/EXPERIMENTS.md` 的 ¥ 口径冲突；③ 本批标定的两个 run 没把 argv 落盘，证据只能引文档里的「命令模板」，不能逐字重放。
- 决策：
  1. `is_upstream_default` **保留键名，语义统一成「该角色的实现、模型与参数是否全部沿用上游默认」**，agent / user_simulator / judge 三处同名同义；换模型的角色一律 `false`，并补 `upstream_original` 记上游默认值（agent/user 取 `tau2/config.py:30-35` 的 `DEFAULT_LLM_AGENT`/`DEFAULT_LLM_USER`，judge 取 `config.py:49-50`）。
  2. 汇率只从 `configs/fx.yaml` 读（`version` / `as_of` / `fx_cny_per_usd=7.25` / `source`），`frozen.budget.fx` 嵌它的版本号与文件 sha256；与 EXPERIMENTS 的 ¥0.75/任务、¥3.41、累计 ¥5.5 同一汇率。改汇率只升 `version`，不回溯改已冻结的 frozen。
  3. 预算上限**不由脚本常量决定**：`run_trace.py --budget-cap-cny`（用户批准的 run 配置）传入，未传则 `cap_amount=null`、`cap_usd=null`，脚本不替用户设限。
  4. `frozen.run` 记 `argv` / `command` / `cwd` / `python`，每条证据都能逐字重放；argv 不含密钥（key 只在环境变量里）。
  5. `code` 块补 `project_status_sha256` / `project_status_excluded=["experiments/**"]` / `project_status_n`，让「只动了未跟踪文档」与「跑了未提交代码」可区分；`upstream.clone_date` 改名 `commit_committed_at`（它存的是上游 HEAD 的提交时间）。
- 备选：① 把 `is_upstream_default` 拆成两个键（如 `model_is_default` + `impl_is_default`）（被否：M0 已入库的证据 schema 与 Reviewer 已复核的字段表要重构，收益不足以抵消改动面）；② 汇率留在 `pricing.yaml`（被否：价目表管 token 单价，汇率是另一类外部事实，混在一起会让 `price_table_version` 语义变宽）；③ 预算上限写默认 `20`（被否：默认值会让未来别的 run 继承一个用户没批过的上限）。
- 影响：`docs/DESIGN.md §5.6` 已同步字段与语义；两份已入库的标定 `frozen.json` 是不可变证据，**不按新语义改写**，差异由 Evaluator 在 `docs/EXPERIMENTS.md` 加更正注记；`configs/fx.yaml` 成为汇率唯一来源。
- 状态：ACCEPTED

## ADR-0011：业务工具由 Orchestrator 独占执行，Adapter 只产消息

- 日期：2026-11-24（M0-7）
- 背景：M0 的 B2 BLOCKER——τ²-bench 的 Agent 只接收/产出消息，工具统一由 Orchestrator 执行（`src/tau2/orchestrator/orchestrator.py:931` 调 `_execute_tool_calls`，实现在 `:327`；中间还有一跳——`_execute_tool_calls` 先调 `self.environment.get_response(tool_call)`（`orchestrator.py:339`，`Environment.get_response` 在 `src/tau2/environment/environment.py:473`），由它在 `environment.py:483` 转成 `make_tool_call(message.name, requestor=…, **arguments)`（`environment.py:158`）并 `sync_tools()`，异常被吞成 `resp="Error: …"`；所以「写了 DB 的执行」发生在 Orchestrator 的这一次调用里，Adapter 侧无任何执行入口）。而带内建 loop 的 Runtime（DSH、Cursor 类 agent）默认自己执行工具，两者叠加会让同一业务工具跑两次：DB 双写、`env_assertions` 与 `reward_breakdown` 全错，成本也翻倍。
- 决策：**Orchestrator 是唯一业务工具执行点**。任何 Adapter（A/B/C/D 组）只允许：读 `tools` + `domain_policy` 构造自己的上下文、返回 `AssistantMessage`（可带 `tool_calls`）、维护自己的状态。Adapter 内不得调用 `Environment.make_tool_call`、不得直接改任务 DB；需要「看到工具回执」时，只能等 Orchestrator 把 `ToolMessage` 作为下一条输入喂回来（`base_agent.py:52` 的 `HalfDuplexAgent` 就是这么定义的）。
- 备选：① 让 DSH 接管执行、把 MCP 工具绑到同一个 task `Environment`（被否：DSH 的 `generate_next_message` 是同步单轮调用，执行循环在 Runtime 内不可中断，回执无法回到 Orchestrator；且双执行风险不可控）；② 双轨（DSH 执行后把结果回灌成 `ToolMessage` 再让 Orchestrator 跳过执行）（被否：要改上游 `_execute_tool_calls`，违背零改动纪律）；③ 给 Adapter 一份只读 DB 直连做「事实核对」（被否：等于绕过工具与政策层，判分与轨迹不一致）。
- 影响：C 组 DSH Adapter 必须以「纯决策器」模式接入（DESIGN §4.2 的待验证假设第 1 条）；Retail MCP Server 即使引入，也只用于让 Runtime 发现工具清单，工具实现应为只读或空实现，不得写 DB；`tests/` 与单测里任何 Adapter 都不允许引用 `Environment`。
- 状态：ACCEPTED

## ADR-0012：M0 不实现 DSH Adapter，M1 只用原生 Runtime；DSH 相关一律标「待验证假设」

- 日期：2026-11-24（M0-7）
- 背景：M0-2（DSH 接入调研）仍是 TODO，而 M0 关键路径是 M0-3a → M0-1 → M0-3b → M0-4 → M0-5b → M0-8（`docs/TASKS.md:64`）。若为了「架构图完整」先写一个未经运行验证的 DSH Adapter，会把平台假设当成事实写进 DESIGN，M1/M2 返工成本更高。
- 决策：M0 的交付范围只含 A 组（原生 `llm_agent`）与 B 组（`enhanced`）骨架；C/D 组在 DESIGN 里保留**接口位置**与**待验证假设表**（§4.2），每条假设标注验证方式与目标时点（M1-1 前），不写实现细节、不写「已支持」。
- 备选：① M0 内做完 DSH 最小可用 Adapter（被否：M0-2 未启动，DSH 会话/hook/工具接口均未核实，写出来的代码只能靠 mock 测，等于自欺）；② 干脆从架构图里删掉 C/D 分支（被否：D 组是本项目「自进化」主张的核心，删掉会让架构图与项目目标脱节）；③ 用「DSH 官方文档」当依据写死接口（被否：文档版本与运行版本可能不一致，违反「接口以锁定版本源码 file:line 为证」）。
- 影响：`docs/DESIGN.md §4.2` 的四个假设在 M1-1 前必须关闭（或降级为不采用）；M1 的规模与预算只按 **A 组**算（分阶段口径：M1=A 组 Baseline、M2=B 组 Enhanced、M3=C 组 DSH、M4=D 组自进化；PC-004 与 `docs/EXPERIMENTS.md §3` 一致：M1 = 50×3 = 150 条 ≈ $18.4 ≈ ¥133，M2/M3/M4 各同额，四组全量 600 条 ≈ $73.5 ≈ ¥533 属完整对比、不是 M1 的数），B/C/D 分别属 M2/M3/M4，不占 M1 预算；M0-8 启动报告需写明「C/D 组方案待 M1 验证」。
- 状态：ACCEPTED

## ADR-0013：指标层只读 trace、复用官方判定函数，不复制也不整管线调用

- 日期：2026-11-24（M0-7，与 M0-5b 实现一致）
- 背景：M0-5a 定版口径要求 TSR ≡ 官方 `pass_hat_1` 任务 macro；上游有两条现成路径：直接 `from tau2.metrics.agent_metrics import is_successful, pass_hat_k`，或调 `AgentMetrics.compute_metrics` 整管线。后者入参是上游 `Results`（`data/simulations/<run>/results.json` 的模型），而本项目的 trace 记录结构自建，且我们需要单列 infra-error、成本自算、显式未测项。
- 决策：指标层**只读 trace**，直接复用官方两个纯函数——`is_successful(reward)`（`src/tau2/metrics/agent_metrics.py:12`）与 `pass_hat_k(num_trials, success_count, k)`（`:113`）——不复制公式、不改容差；不调 `AgentMetrics.compute_metrics` 整管线。等价性用单测对拍（`TSR == mean(pass_hat_k(n_trials, success_count, 1))`）。
- 备选：① 自己重写 `is_successful`/`pass_hat_k`（被否：两份公式必然漂移，且官方口径改动时我们不会知道）；② 直接调 `compute_metrics` 并把 trace 转成上游 `Results`（被否：要为 trace→Results 写一层易错的适配，且官方管线会替我们决定缺失值与 infra 处理方式，违背「不可测记 null 不记 0」）；③ 只报过程指标、不报 TSR（被否：TSR 是官方 gate）。
- 影响：`src/retail_lab/metrics.py` 的入参固定为已校验的 trace 记录；官方 `pass_hat_k` 升级导致签名变化时，`tests/test_metrics.py` 的对拍用例立即失败（这是有意设计）；报告里引用官方榜单数字时必须声明「我们用 trace 复算，口径见 M0-5a」。
- 状态：ACCEPTED

## ADR-0014：M1-2 两个 judge 哈希用「旁证文件 + 零成本复算」补齐，不重跑、不改 frozen

- 日期：2026-11-25（M1-2 收口）
- 背景：M1-2 验收时发现 `experiments/m1-A-001/frozen.json` 的 `judges.nl_assertions.prompt_sha256` 与 `finish.verdicts_sha256` 都是 `null`，而 M1-3 档③（缓存复算 0 差异、judge 翻转率）需要能证明「同一 judge 口径」。查代码：`judge_record()` 的 `prompt_sha256` 取**第一次 judge 调用**的 system prompt 摘要（`src/retail_lab/judge.py:319`），frozen 在首次调用前写；`finish.verdicts_sha256` 按 DESIGN §5.5.1 只有复用 verdict 缓存时才有缓存文件身份，本 run 无缓存。两者都是**时序使然，不是算错**。M1-2 已验收、已花钱（$14.9218），重跑会破坏不可变证据且未经批准。
- 决策：① **不重跑、不改 frozen/trace**；② 从已有 trace 零成本复算旁证 `experiments/<id>/judge_evidence.json`（`scripts/derive_judge_evidence.py`），并注明「旁证、非 frozen 字段」；③ judge 模板 hash 用 system-only 口径，把锁定上游 `evaluator_nl_assertions.py` 的 `generate` 换成捕获器、用真实轨迹与断言走一遍构造，取 system 段摘要（与 `_prompt_digest(system_only=True)` 同口径）；并用**同一重建**对 48 次 `judge_call` 的完整 prompt 对拍 trace 记录的 `prompt_sha256`（M1-2：48/48 命中），以此证明模板与轨迹重建可信，而不是只跑一次「看起来一样」；④ 新增 `retail_lab.trace.verdicts_sha256()` 定义判定内容索引：只含判定事实（task/trial/assertion 序号/断言原文 sha/met/verdict_source/prompt_sha/judge 三元组），排除 `justification` 与 `call_id`/`run_id`，排序后逐行 canonical JSON、末尾补 `\n`。
- 备选：① 用 `--resume` 重跑到首次 judge 调用只为拿 hash（被否：破坏已验收产物、再花钱、且与「同一份证据」相悖）；② 直接把 hash patch 进 `frozen.json`（被否：篡改已验收证据，`frozen_sha256` 立刻对不上）；③ 只把 48 个 `judge_call.prompt_sha256` 列出来（被否：那是含轨迹与断言的**完整 prompt**，48 次互不相同，无法证明「同一个 judge 模板」）；④ 凭源码常量手写 hash（被否：手抄模板字符串容易差一个缩进，且没有证据链）。
- 影响：M1-3 的缓存复算比对 `judge_evidence.verdicts.canonical_sha256`，不得与 `finish.verdicts_sha256` 混用；M2+ 若做 verdict 缓存 replay，须在阶段一就把缓存文件 sha 写进 `frozen.finish.verdicts_sha256`（DESIGN §5.5.1 的 M0-4 ⑧ 本意），不要再产生 null；M1-2 的旁证文件由 Evaluator 在 `docs/EXPERIMENTS.md` 引用（`experiments/**` 归 Evaluator，trace 不入库，见 ADR-0009）。
- 状态：ACCEPTED

## ADR-0015：价目表启动前 fail-closed，Kimi K3/K3.1 按 AWS 官方 Global CRIS 单价入表

- 日期：2026-11-26（M1-6 成本口径返工）
- 背景：A1 smoke（`experiments/m1-smoke-a1`）agent 实际是 `global.moonshotai.kimi-k3`，但 `configs/pricing.yaml` 的 `roles.agent.model` 仍是 `zai.glm-5`；`price_of()` 只按角色映射取价、不校验实际模型，于是把 K3 的 token 按 GLM-5 单价算出 `$0.5323374`。算术没错，是**角色映射过期 + 静默凑价**，这种数字不能进预算。官方价目已核：K3 Standard Global CRIS `$3.00 in / $15.00 out / $0.30 cache read / $3.75 cache write(30min)` per 1M；K3.1 Pro Highspeed Global CRIS `$4.00 / $20.00 / $0.20 / $5.00`；US/IN CRIS 另价。
- 决策：① 新增 `enforce_pricing_coverage()`，run 启动时（创建 run 目录/写 frozen 前）校验每个角色「实际模型 == `roles.<role>.model`」且该模型在 `models` 有 in/out 单价；不一致或缺价直接 `SystemExit`，不做任何回退或代理价。② `pricing.yaml` 升 `version: 2026-11-26.2`，只录入上述两个 Global CRIS 模型条目（含 `cache_read_per_1m`/`cache_write_per_1m` 与官方 model card URL、`queried_at`）；`roles` 对齐 M1-6/V2 的实际三角色配置：`agent=global.moonshotai.kimi-k3`、`user_simulator`/`judge` 仍 `zai.glm-5`——否则 guard 会拒绝 M1-6 自己的配置。旧 run 的 `frozen.json` 内嵌当时的 pricing 快照（含 roles），不受后续 roles 变更影响；换 judge 到 K3.1 时必须同步改 roles 并再升 version。③ 缓存单价字段先入表备查，当前 `formula` 仍把全部 input token 按 `input_per_1m` 计（上界估计），缓存分账未接入前预算按上界报，且不得声称已享缓存折扣。
- 备选：① 继续用 GLM-5 代理价并把差额留到对账（被否：预算与 TSR 成本分析都会拿错数，且错误不可见）；② 没有价目就记 null 并继续跑（被否：null 成本无法支撑 M1-9/M1-10 预算门禁，且 run 会白花钱）；③ 用 Kimi 官方 API 价（被否：Bedrock 与 Kimi API 是两套计价，必须用 AWS Bedrock 官方价）。
- 影响：M1-6 的 smoke 成本仍为代理价、按 Chief 指示由 Evaluator 补 `prices_reconciliation`，不重跑不改 frozen；M1-9/M1-10 启动前须先把 `roles` 切到实际模型（否则 fail-closed 会直接拒跑）；`us.`/`in.` 推理 profile 未录入，切换即被拒；judge 切 `openai/*` 时 `judge.py` 的 `JUDGE_ARGS_DEFAULT` 仍需补 `allowed_openai_params`（另项）。
- 状态：ACCEPTED


## ADR-0016：trace 记录网关 wire 证据、frozen 记录 region/max_tokens、结构化输出探针

- 日期：2026-11-26
- 背景：M1-6 复审两条 MAJOR：① 结构化输出无代码/测试证据；② `m1-smoke-a1/frozen.json` 的 agent/user `region`、`max_tokens` 为 `null`，trace 没有 `x-kare-wire-sha256`，只有直连 HTTP 探针有 wire hash，不能证明 run_trace 链路。
- 决策：
  1. `message` / `judge_call` 记录新增 `gateway` 字段：从 LiteLLM 响应的 `_response_headers` 取 `x-kare-model`/`x-kare-reasoning-effort`/`x-kare-wire-sha256`/`x-kare-stripped-params`；只在有头时落值，无头为 `null`。
  2. `frozen.agent`/`user_simulator` 新增 `region`/`region_source`/`max_tokens`/`max_tokens_source`；`judges.nl_assertions` 由 `build_frozen` 补充同组字段。region 读网关 `/health`（零成本）；max_tokens 由新 CLI `--agent-max-tokens`/`--user-max-tokens` 显式写入 `llm_args`。
  3. 新增 `src/retail_lab/gateway_probe.py` 与 `scripts/probe_structured_output.py`，用 `json_schema` 探针验证结构化输出；单测走本地假网关（$0）。
- 备选：① 只信直连探针的 wire hash（被否：不是 run_trace 链路）；② 把 region/max_tokens 记在文档而不是 frozen（被否：frozen 才是不可变证据）；③ 用 GLM-5 替 K3 做结构化输出（被否：验证对象错）。
- 理由：证据必须来自被验收的那条链路；缺失值语义保持「不猜、不补 0」，但要把「没采到」与「没记」分开。
- 影响：trace schema 扩展两个字段（旧 trace 不受影响，`validate_trace` 不禁止额外字段）；新 run 的 frozen 哈希随新字段变化；旧 frozen 内嵌快照不复算。包装依赖 LiteLLM 1.82.6 的 `_response_headers` 私有属性，升级 LiteLLM 需回归该字段。**修正（Reviewer m01205）**：上游 `tau2/utils/llm_utils.py:15` 按值导入 `completion`，必须同时替换 `tau2.utils.llm_utils.completion`；集成测试走真实 `LLMAgent.generate_next_message` 断言 `message.gateway` 非 null（只 patch `litellm.completion` 的旧测试覆盖不到上游路径）。**追加（Reviewer m01235）**：`message_records` 只让带 `usage` 的真实模型消息消费 gateway，静态开场 user 不消费；否则同模型（A/B 组 GLM-5）时整段错位。**追加（Evaluator m01250 证据）**：judge 的 generate 返回 `AssistantMessage`，不含 `_response_headers`，因此 `judge.set_gateway_lookup()` 由 run_trace 注入捕获器的 `last_gateway`；`judge_call.gateway` 不再为 null。**追加（Reviewer m01569，M1-6 最后一个 MAJOR）**：LiteLLM 1.82.6 的 Anthropic 非流式分支把响应头改名后放进 `ModelResponse._hidden_params["additional_headers"]`，从不写 `_response_headers`，所以 `/v1/messages`（user_simulator/judge）即使网关发了头也取不到。`_GatewayHeaderCapture.install()` 现同时包装 `litellm.llms.anthropic.chat.transformation.AnthropicConfig.transform_response`：调用原实现后，若 `reply._response_headers` 为空，把 `dict(raw_response.headers)`（原名）补回；`uninstall()` 恢复类方法。新增 agent(openai)/user(anthropic)/judge(anthropic) 三条真实非流式 HTTP 集成测试（本地假网关，$0），断言 capture / `reply._response_headers` / `judge_call.gateway` 都拿到 `x-kare-*`。**MINOR 收口**：补头按 allowlist 合并（保留已有头）；`uninstall()` 恢复 `transform_response` 并补嵌套测试；judge 端到端改为真实 HTTP + `AssistantMessage`。
- 状态：ACCEPTED

## ADR-0017：成本按缓存分账、Anthropic 路由头归一化、judge max_tokens 显式可记

- 日期：2026-11-26（M1-6 复审 3 MAJOR 修复）
- 背景：Reviewer 指出 ① `message_cost` 只按 input/output 计价，`m1-smoke-a2` 的 agent input 106,926、cached 101,470，trace 记 $0.3567，按官方缓存价重算是 $0.0827（4.31× 高估），预算门禁会被计价口径误触发；② `judge_call.gateway` 与 user_simulator 的 6 条真实消息 `gateway` 全为 null；③ judge frozen `max_tokens` 为 null。
- 调查：`litellm/llms/anthropic/common_utils.py:661-666` 的 `process_anthropic_headers` 把响应头改名为 `llm_provider-<name>`，而 OpenAI 兼容路由保留原名；`_gateway_headers` 只查原名，所以 `/v1/messages` 路由（user/judge）全部丢头——不是网关没发头（`kare_ai/llm_gateway.py:538` 对 `/v1/messages` 也设了 `x-kare-*`）。
- 决策：
  1. `message_cost(pricing, role, input, output, cached_input_tokens=None, cache_write_input_tokens=None)` 把 input 拆三段：`(input-cached-write)×input_per_1m + cached×cache_read_per_1m + write×cache_write_per_1m + output×output_per_1m`；cached+write 超过 input 时先保 cached、write 按剩余截断（不允许负 uncached）；对应 cache 单价缺失时该项退回该模型已知单价的最大值（保守近似，不保证严格上界；真实 write 单价更高会低估，须补价目，不静默当 0）。`_usage_of`/`judge._record_call` 从 `usage.prompt_tokens_details` 同时取 `cached_tokens` 与 `cache_write_tokens`。`price_of()` 保留两个 cache 单价字段；`pricing.yaml` 升 `2026-11-26.4`（公式说明与版本；单价数值未变）。
  2. `_gateway_headers()`（run_trace/judge/gateway_probe）同时接受原名与 `llm_provider-` 前缀；`judge` 仍保留 `set_gateway_lookup()` 兜底。
  3. judge 新增 `--judge-max-tokens`；传入时写进 `judge args`，frozen 记 `max_tokens` + `max_tokens_source="cli:--judge-max-tokens"`；不传仍记 `provider_default`（不猜值）。`judge_call` 记录 `max_tokens`。
  4. 结构化探针 artifact 增加 `request`（完整请求体，不含 key）与 `schema`/`schema_name`，`request_sha256` 可由 artifact 复算。
- 备选：① 继续按 input 全价记、把差额留给对账（被否：预算门禁与成本表都会错，且 4.31× 不是小误差）；② 在网关侧给 Anthropic 路由复制一份原名头（被否：属 Kare 代码、且 LiteLLM 改名行为是客户端问题）；③ 用上游默认 max_tokens 并只记 null（被否：验收要求可核查的 max_tokens；显式上限对 judge 短判定无实质影响，但须在 frozen 标来源）。
- 影响：旧 trace 的 `cost_usd` 不重写（不可变证据），新增 `scripts/recompute_costs.py --exp-id <id> [--pricing-file <快照>]` 零成本按新公式重算并给出差额；脚本会校验 `frozen.pricing.file_sha256`，不一致即拒绝（用 `git show <commit>:configs/pricing.yaml` 取当时快照），避免「用新价目重算旧 run」；m1-smoke-a2 用 2026-11-26.2 快照复算仍为 $0.3566796 → $0.0827106，ratio 4.3124（该 run cache_write=0）。假设待验：`prompt_tokens` 是否含 `cache_write_tokens`（本 run write=0，未实测；首次 write>0 时须与真实账单对账，公式可能在 uncached 段重复计 write）。M1-9/M1-10 预算须按新公式（含 read/write 分账）报。`pricing.yaml` 版本升至 `2026-11-26.4`，旧 frozen 快照不受影响。
- 状态：ACCEPTED


## ADR-0018：Trace v2 采用 sidecar + 单记录哈希，不改写 v1 与 frozen

- 日期：2026-11-26（M1-7）
- 背景：M1-7 要求 Trace 覆盖 Model Call/Context/Tools/Environment/Verification/Correction/Evaluation，带 evidence_refs 与哈希，同时旧 trace 必须仍可读、不得覆盖 frozen。
- 备选：① 直接把 v1 记录原地扩字段（被否：已冻结的 trace 是不可变证据，改写会让 M1-2 的 `trace_sha256` 与对账全部失效）；② 另起一套完全独立的 trace 文件与校验器（被否：重复实现 V1–V14，且消费方要写两套读取逻辑）；③ 在 v1 上新增记录类型、用 `schema_version` 分支校验、以 sidecar 落盘（采用）。
- 决策：
  1. `trace.py` 增加 `TRACE_V2_SCHEMA_VERSION="m1-7/2"`、`V2_RECORD_KINDS` 七类、`FIELD_TABLE_V2`、`check_v15`/`check_v16`；`validate_records` 只看 `run_meta.schema_version` 选分支，旧 trace 走原 V1–V14。
  2. 每条 v2 记录带 `record_sha256 = sha256(canonical_json(record−record_sha256))`；`evidence_refs` 只允许指向更早记录，引用含 hash/kind/locator，不含正文。
  3. `trace_v2.py` 提供 `TraceV2Recorder`（一次性 finish/write，保证 trace_sha 覆盖全部记录）与 `export_from_v1`；`scripts/export_trace_v2.py` 只读导出，拒绝覆盖 trace/frozen。
  4. 内部推理只落 `reasoning_sha256`/`reasoning_chars`；出现推理正文报 E-V16。
  5. V17 对 verification 按 `evaluation.native.assertion_count > 0` 条件要求（a1 task 99 纯 DB reward 合法缺省）；tool_event 仍要求全 run 至少 1 条。
- 影响：v1 与 frozen 不变；v2 是新增 sidecar，frozen 不记录其哈希（如需固定，由 Evaluator 在 EXPERIMENTS 引用其 sha）。导出物中 `context.system_prompt_sha256`、`correction`、`tool_event.candidates` 可能为 null/缺省，因为 v1 没有对应可观察字段——这是「只记可观察输入输出」的直接结果，不允许从记忆或推断补值。新增校验 E-V15/E-V16/E-V17；旧 trace 的 `metrics` 与 `validate_trace` 行为不变。
- 状态：ACCEPTED

## ADR-0019：judge 非法 JSON 只重试一次；trace 逐 cell 落盘并支持 aborted

- 日期：2026-11-26（M1-10 熔断事件，Reviewer `ceb6941` 裁定）
- 背景：M1-10 跑到约 21 分钟时因 judge 输出非法 JSON 抛 `JSONDecodeError` 中止；`scripts/run_trace.py` 只在全部 simulation 结束后 `write_trace`，导致已完成 cell 与逐条成本全部丢失。M1-8 dev 也因同一问题在第 7 个任务崩掉。
- 决策：
  1. `judge.install_generate_hook()` 对**只由 JSON 解析失败**的响应用同一 `kwargs` 重试 1 次；`judge_call` 记 `attempt`、`judge_retry`、`retry_reason="invalid_json"`、`json_valid`、两次 `response_sha256`。第二次仍非法则原样返回，由上游 `json.loads` 抛错，不伪造 verdict、不判 PASS。
  2. `scripts/run_trace.py` 捕获该 `JSONDecodeError`（先断言本 cell 最后一次 `judge_calls()` 的 `json_valid is False`，否则按普通异常中止）：该 cell 记 `error.kind=judge_error`、`termination_reason=judge_json_invalid`，不写 reward、不计 `n_scored`，run 继续。V3 增加 `judge_error` 枚举、V11 把它计入覆盖集合与 `n_not_evaluated`、`n_infra_error` 只算真 infra（Reviewer 复核 18 MAJOR-1）；这样 M1-10 的「0 infra」不会被 judge 未评估污染。
  3. 每条 simulation 结束立即追加 `trace.partial.jsonl`（flush+fsync）；SIGTERM/SIGINT 转 `KeyboardInterrupt`，`finally` 中写 `run_end(aborted=true, abort_reason=...)`、seal 并落 `trace.jsonl`/`frozen.json`，另写 `ABORTED.txt`，退出码 4。aborted run 是证据不是可评估结果，不做 V11 严格校验。失败 cell 已发生的 agent/user 调用由 `_GatewayHeaderCapture` 记 `reply.usage`，异常时按模型归到对应 role 计入 tokens/cost 与预算（复核 18 MINOR-1）。
  4. `judge.retry_policy()`（max_retries=1、retry_on、本文件 sha256、`is_upstream_default=false`）写入 frozen 的 judge block。
  5. `run_end` 增加 `n_judge_errors` / `n_judge_retries` / `n_judge_calls` / `aborted` / `abort_reason`；judge 重试率 >5% 写 `RETRY_RATE_EXCEEDED.txt`，需停跑复审。
- 备选：① 不重试、直接把非法 JSON 当 FAIL（被否：把「没产生判定」误记成「判错」，污染分数）；② 新增 `judge_error` kind 并放宽 V11（被否：改动面更大，且与现有 infra 语义重叠）；③ 只在内存里继续、结束时一次写盘（被否：SIGKILL/OOM 仍全丢）。
- 影响：重试只发生在「无 verdict」的解析失败上，不改官方评分语义；M1-10 需用新 run_id `m1-k3-A-002` 重跑，旧目录保留为 aborted 证据，已花成本按网关 usage 计入 `$42`/`$60`。
- 状态：ACCEPTED

## ADR-0020：M2-0 工具执行归属 — DSH 作纯决策者 NO-GO，C/D 需独立 bridge spike

- 日期：2026-11-26（M2-0，零成本）
- 背景：M2 要决定 C（DSH）/D（自进化）能否把 DSH 直接嵌进 τ² 的原生 loop。`docs/M2_CHARTER.md` M2-0 要求写清两个 Runtime 各自的工具执行路径、冲突处置与负向测试，再 no-go/go。
- 事实（以锁定源码 file:line 为证）：
  1. τ² 侧：`upstream/tau2-bench/src/tau2/agent/llm_agent.py:115-123` 的 `generate_next_message` 只拿模型返回的 `AssistantMessage`；`orchestrator.py:931` 调 `self._execute_tool_calls(self.message.tool_calls)`，`:327-339` 再走 `environment.get_response(tool_call)`，`environment.py:473/483` 执行并同步 DB。执行权在 **orchestrator**，Agent 只产出调用意图。
  2. DSH 侧：`dsh-agent-loop/src/agent.ts:592-599` 在 assistant 消息后直接 `this.loopCtx.tools.execute({ calls: toolCalls, ... })`；`dsh-agent-loop/README.zh.md:75` 明确「循环把完整的原始调用批次传给 `ctx.tools.execute()`」；`dsh-tool-executor-native/README.zh.md:28,44` 说明执行器在 DSH 作用域内解析/调度/执行并返回结果。执行权在 **DSH loop**。
  3. 两者都把「模型返回 tool-call → 执行 → 把 tool result 回填」当成自己 loop 的一步。没有现成的「只返回 tool-call、不执行」模式；`dsh-tool-executor-native` 是可替换的执行器，但替换品仍必须把结果交回 DSH loop，DSH 不会把控制权交还给 τ² orchestrator。
- 决策：**NO-GO（M2 内）**：不把 DSH 作为 τ² 原生 loop 里的“纯决策 Agent”，也不让两个 Runtime 同时执行同一业务工具。M2 的 B 组继续用 τ² 原生 `LLMAgent` + `EnhancedLLMAgent`，不受影响。若 M3 仍要做 C/D，另立 **bridge spike**，二选一并只选一个执行者：
  - 方案 A（推荐）：DSH 拥有完整 loop 与工具执行，通过 MCP 把 τ² retail environment 暴露成工具，DB 只在 τ² environment 侧执行一次；τ² 只提供 task/DB/user-sim，评估器读 DSH 侧 trace，另写消息/评估适配层。
  - 方案 B：DSH 只做决策、不执行。需要自定义 DSH executor 捕获 tool-call 后**不执行**并提前结束 DSH turn，再由 τ² orchestrator 执行；这实际上要改/绕 DSH loop 的控制流，证据不足，列为待验证，不作为默认路线。
- 负向测试（bridge spike 必做）：① 同一业务写操作只产生 1 次 DB 变更（对比单 Runtime 基线）；② DSH 只能看到 Retail MCP 工具，尝试读 `data/`/shell/file 必须失败并留证据；③ agent 试图直接调用环境函数被拒；④ 两个 Runtime 的 trace 能按 task/trial 对齐，且不重复计费；⑤ DSH 不执行时方案 B 的 tool-call 不得被 DSH 当成已执行回填。
- 备选：① 让 DSH 执行、τ² orchestrator 也执行（被否：同一写操作双写，评分与 DB 状态都不可信）；② 把 τ² 工具结果 replay 进 orchestrator（ADR-0011 已否：replay 的 `ToolMessage` 会走 `environment.get_response` 再执行一次）；③ 为 M2 直接改造 DSH loop 暴露「不执行」钩子（被否：属修改 DSH 内部，超出 M2 范围且无上游支持）。
- 影响：M2-1 不实现 DSH 适配；M2-4 的 B 组只跑 τ² 原生 loop。M3 开工前必须先用 bridge spike 证明「单执行者 + 单次 DB 写 + 隔离白名单」，否则 C/D 不启动；M0-2 的 go/no-go 结论以本 ADR 为准，不改写 M1 已验收产物。
- 状态：**ACCEPTED（2026-11-27，用户拍板方案 A）**。M2 内「DSH 作纯决策者 NO-GO」不变；M3 的 C/D 按方案 A 走 bridge spike（DSH 拥有完整 loop，τ² 零售环境经 MCP 暴露为工具，DB 只在一边执行）；方案 B 保留为待验证备选，不作为默认路线。
- **M0-2 终决证据（2026-11-28，G1/G2）**：方案 A 的 bridge spike 已全部落地并实测——G1 `9c511bc`（复核 54 机制可行）+ `7291d5e`（0/0/0）+ `1c9109e`（0/0/0）；M3-2 smoke 五判据全过（$0.1200）；M3-3 重跑 `20261128T092235Z-m3-3-c0-rerun` 5/5 三级判定 PASS（$0.6433、$0.1287/cell、cache 86.2–94.7%、0 触闸）。完整证据链与残余风险见 **`docs/M0-2_FINAL.md`**。结论建议：**M0-2 CLOSED（方案 A 成立，C 组可进 G3）**。**用户 2026-11-28 已确认（「1 确认」），M0-2 正式结案 CLOSED**（PC-024 定的 G2 终决时点）；judge 稳定性探针 $1.4 同日获批（48 calls，排 M3-5 后跑，不预支）。

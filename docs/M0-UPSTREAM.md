# M0-UPSTREAM — τ²-bench 版本锁定与 Retail 事实核实

> 任务：M0-3a（环境可跑）+ M0-1（版本锁定与事实核实）
> 负责人：Dev　分支：`feat/M0-4`　最后更新：2026-11-28（§6 磁盘复核）
> 原则：本文件所有数字与行号均来自**实际执行命令**或**锁定 commit 的源码读取**；未执行的写「未测」。

## 0. 结论摘要

| 项目 | 值 |
|---|---|
| 上游仓库 | `https://github.com/sierra-research/tau2-bench` |
| 锁定 commit | `768f3d8fe8528b4f32a5096f9ed008ae50f48ead`（40 位） |
| commit 日期 | 2026-11-20 23:12:57 -0800 |
| 上游版本号 | `tau2` pyproject `version = "2.0.0"`，`requires-python = ">=3.12,<3.14"` |
| 本地路径 | `upstream/tau2-bench/`（`.gitignore` 已排除，不入主库，见 ADR-0004） |
| Retail 任务总数 | **114**（`tasks.json`，114 个 unique id） |
| 官方 split | base 114 / train **74** / test **40**（train ∩ test = 0） |
| `retail_50.json` | n=50，sha256 `dc7490f0…8f2be`；**不等于**官方 test（与 test 重叠 22、与 train 重叠 28，分层抽样） |
| reward_basis 实测 | `DB+NL_ASSERTION` 112 条；`DB` 2 条；**无 `COMMUNICATE`** |
| 环境 | `uv sync` exit 0（187 解析 / 75 校验，`All installed packages are compatible`）；`uv run tau2 run --help` exit 0，300 行 |
| judge | **运行时覆盖**（ADR-0008）换 `anthropic/zai.glm-5`（经 8787 网关，响应 `zai.glm-5`；`api_base=http://127.0.0.1:8787`）；上游默认 `gpt-5.4-mini-2026-03-17`，`is_upstream_default=false`；`configs/patches/0001-judge-glm5.patch`（sha256 `9838658d…e48f`）**只留档、不 apply**，见 §1.4 |

三条与计划假设不符、必须让下游任务知道的事实：

1. **`retail_50` 不是官方 test split**：官方 test 只有 40 条；我们的 Test 50 是从 114 条里分层抽的（22 条来自官方 test、28 条来自 train，`seed=42`）。报告里不能写「retail_50 与官方 test 一致」。
2. **Retail 不支持 solo mode**：`src/tau2/domains/retail/environment.py:25-26` 直接 `raise ValueError("Retail domain does not support solo mode")`。
3. **`--num-tasks 5` 不可用于冒烟**：它是有序前缀切片（不是随机抽样，见 §1.3 注），取到哪 5 条随加载路径漂移；冒烟必须用 `--task-ids`（PC-007 已定 `3,46,67,76,99`，且仅 `--language en` 下有效）。

## 1. 锁定版本（M0-3a）

### 1.1 clone 与 commit

```bash
git clone https://github.com/sierra-research/tau2-bench upstream/tau2-bench
git -C upstream/tau2-bench rev-parse HEAD
# 768f3d8fe8528b4f32a5096f9ed008ae50f48ead
git -C upstream/tau2-bench log -1 --format='%H %ci %s'
# 768f3d8fe8528b4f32a5096f9ed008ae50f48ead 2026-11-20 23:12:57 -0800 Merge pull request #771 from ksukrit/submission/ava-zero-voice-v2-2026-11-19
```

后续所有 `file:line` 均以此 commit 为准；升级版本 = 重新核实本文件。

### 1.2 `uv sync` 与 `uv run tau2 run --help`

环境约束（本机实测）：

- 沙箱不能写 `~/.cache/uv`：`Failed to initialize cache at '/Users/ghhe/.cache/uv' ... Operation not permitted (os error 1)`，缓存必须放到工作区内；
- PyPI 直连不可达，只能走镜像 `https://mirrors.aliyun.com/pypi/simple`（2026-11-24 实测可达）。

正式命令（`upstream/tau2-bench` 下）：

```bash
UV_CACHE_DIR="$PWD/.uv-cache" uv sync
# Resolved 187 packages in 3ms
# Checked 75 packages in 2ms
# exit=0
```

过程说明（如实记录）：首次尝试时 `.venv` 被其它并发 uv 进程持锁（`lsof .venv/.lock` 当时显示 4 个 PID：54185 / 54211 / 54265 / 54539），`uv sync` 等锁期间被 SIGKILL、日志为空；为了不空转，先用独立环境 `.venv-dev`（`uv pip install -e .`，exit 0）跑通 `--help`。锁释放后重跑正式 `uv sync` 成功，`.venv-dev` 保留作对照（两套环境的 `--help` 正文逐行相同）。

**副作用（已处理，必须知道）**：带 `UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple` 的那次 sync 会重写上游 `uv.lock` 的 registry 地址——`git diff --stat uv.lock` 为 **1614 行增删**，全部是 `pypi.org`/`files.pythonhosted.org` → `mirrors.aliyun.com` 的 `source`/`sdist`/`wheels` URL 改写（hash 不变）。已 `git checkout -- uv.lock` 复原，`upstream/tau2-bench` 工作树干净（`git status` 空），已装好的 `.venv` 不受影响。**纪律**：之后触发 sync 一律用 `uv run --no-sync`（或直接 `.venv/bin/tau2`），不要带镜像索引重跑 sync；每次实验前 `git -C upstream/tau2-bench status --short` 必须为空。

`.venv` 完整性核验：

```bash
UV_CACHE_DIR="$PWD/.uv-cache" uv run --no-sync python -c "import tau2, litellm, pandas, pydantic, importlib.metadata as m; print('tau2', m.version('tau2'), '| litellm', m.version('litellm'), '| pandas', m.version('pandas'), '| pydantic', m.version('pydantic'))"
# tau2 2.0.0 | litellm 1.81.11 | pandas 2.3.3 | pydantic 2.13.5
UV_CACHE_DIR="$PWD/.uv-cache" uv pip check
# Checked 75 packages in 1ms
# All installed packages are compatible
```

`tau2 run --help` 原始输出（`UV_CACHE_DIR="$PWD/.uv-cache" uv run tau2 run --help > /tmp/help_canonical.txt 2>&1`，exit=0，300 行，md5 `8103379d6f429bba737f6c3ae35d582b`）：

```text
2026-11-24 19:12:20.474 | DEBUG    | tau2.registry:<module>:297 - Voice dependencies not installed, skipping voice user registration
usage: tau2 run [-h] [--communicate-scorer {semantic,substring}]
                [--communicate-judge JSON] [--no-localize-db]
                [--language LANGUAGE] [--benchmark BENCHMARK] [--dry-run]
                [--json] [--global-limit GLOBAL_LIMIT] [--voice VOICE]
                [--domain {mock,airline,retail,telecom,telecom-workflow,banking_knowledge,intake}]
                [--num-trials NUM_TRIALS]
                [--agent {llm_agent,llm_agent_gt,llm_agent_solo,discrete_time_audio_native_agent}]
                [--agent-llm AGENT_LLM] [--agent-llm-args AGENT_LLM_ARGS]
                [--user {user_simulator,dummy_user}] [--user-llm USER_LLM]
                [--user-llm-args USER_LLM_ARGS]
                [--task-set-name {mock,airline,retail,telecom_full,telecom_small,telecom,telecom-workflow,banking_knowledge,intake}]
                [--task-split-name TASK_SPLIT_NAME]
                [--task-ids TASK_IDS [TASK_IDS ...]] [--num-tasks NUM_TASKS]
                [--max-steps MAX_STEPS] [--max-errors MAX_ERRORS]
                [--timeout TIMEOUT] [--save-to SAVE_TO]
                [--max-concurrency MAX_CONCURRENCY] [--workers WORKERS]
                [--provider-limit PROVIDER_LIMIT] [--seed SEED]
                [--log-level LOG_LEVEL] [--verbose-logs] [--audio-debug]
                [--audio-taps] [--llm-log-mode {all,latest}]
                [--max-retries MAX_RETRIES] [--retry-delay RETRY_DELAY]
                [--enforce-communication-protocol]
                [--user-persona USER_PERSONA] [--audio-native]
                [--audio-native-provider {openai,openai_live,gemini,xai,nova,qwen,avartha_pipecat,phonic,livekit,launa}]
                [--cascaded-config CASCADED_CONFIG]
                [--audio-native-model AUDIO_NATIVE_MODEL]
                [--avartha-base-url AVARTHA_BASE_URL]
                [--live-config LIVE_CONFIG]
                [--realtime-generation | --no-realtime-generation]
                [--reasoning-effort {minimal,low,medium,high,xhigh}]
                [--tick-duration TICK_DURATION]
                [--max-steps-seconds MAX_STEPS_SECONDS]
                [--speech-complexity {control,regular,control_audio,control_accents,control_behavior,control_audio_accents,control_audio_behavior,control_accents_behavior}]
                [--channel-effects-mode {light,regular,heavy}]
                [--speech-effects-mode {light,regular,heavy}]
                [--pcm-sample-rate PCM_SAMPLE_RATE]
                [--telephony-rate TELEPHONY_RATE]
                [--wait-to-respond-other WAIT_TO_RESPOND_OTHER]
                [--wait-to-respond-self WAIT_TO_RESPOND_SELF]
                [--yield-when-interrupted YIELD_WHEN_INTERRUPTED]
                [--yield-when-interrupting YIELD_WHEN_INTERRUPTING]
                [--interruption-check-interval INTERRUPTION_CHECK_INTERVAL]
                [--integration-duration INTEGRATION_DURATION]
                [--silence-annotation-threshold SILENCE_ANNOTATION_THRESHOLD]
                [--xml-prompt | --no-xml-prompt]
                [--elicitation-strategy {agent_directed,scaffolded}]
                [--complication-rate COMPLICATION_RATE]
                [--retrieval-config {alltools,alltools-qwen,bm25,bm25_grep,bm25_reranker,bm25_reranker_grep,full_kb,golden_retrieval,grep_only,no_knowledge,openai_embeddings,openai_embeddings_grep,openai_embeddings_reranker,openai_embeddings_reranker_grep,qwen_embeddings,qwen_embeddings_grep,qwen_embeddings_reranker,qwen_embeddings_reranker_grep,terminal_use,terminal_use_write}]
                [--retrieval-config-kwargs RETRIEVAL_CONFIG_KWARGS]
                [--auto-resume] [--auto-review] [--review-mode {full,user}]
                [--review-model REVIEW_MODEL]
                [--hallucination-retries HALLUCINATION_RETRIES]

options:
  -h, --help            show this help message and exit
  --communicate-scorer {semantic,substring}
                        Communicate-info scorer: the pinned semantic LLM judge
                        (default) or the original substring matching (custom
                        runs only).
  --communicate-judge JSON
                        Semantic judge overrides, e.g. {"model": "...",
                        "model_args": {...}}.
  --no-localize-db      Keep canonical databases, tasks and policies while
                        speaking the selected language; voice runs require
                        --benchmark none.
  --language LANGUAGE   Language pack (default: English). Repeatable for
                        released voice runs; omit there to run all released
                        languages.
  --benchmark BENCHMARK
                        Released benchmark manifest: voice runs default to
                        'voice' (τ-i18n, V2); use 'voice-v1' for the English
                        current-leaderboard frame. Text runs are custom
                        single-domain runs unless you select 'text'. Use
                        'none' for a custom single-domain run.
  --dry-run             Resolve and display the run without provider calls or
                        output writes.
  --json                Released benchmarks: print the full resolved plan
                        (with --dry-run) and the full score summary as JSON
                        instead of compact tables.
  --global-limit GLOBAL_LIMIT
                        Total concurrent calls across the benchmark worker
                        fleet.
  --voice VOICE         OpenAI Realtime agent voice override; the released
                        default is marin.
  --domain {mock,airline,retail,telecom,telecom-workflow,banking_knowledge,intake}, -d {mock,airline,retail,telecom,telecom-workflow,banking_knowledge,intake}
                        Domain filter; repeatable for released voice runs.
                        Omit to run all released voice domains.
  --num-trials NUM_TRIALS
                        The number of times each task is run. Default is 1.
  --agent {llm_agent,llm_agent_gt,llm_agent_solo,discrete_time_audio_native_agent}
                        The agent implementation to use. Default is llm_agent.
  --agent-llm AGENT_LLM
                        The LLM to use for the agent. Default is
                        gpt-4.1-2025-04-14.
  --agent-llm-args AGENT_LLM_ARGS
                        The arguments to pass to the LLM for the agent.
                        Default is '{"temperature": 0.0}'.
  --user {user_simulator,dummy_user}
                        The user implementation to use. Default is
                        user_simulator.
  --user-llm USER_LLM   The LLM to use for the user. Default is
                        gpt-4.1-2025-04-14; τ-Entity uses gpt-5.5.
  --user-llm-args USER_LLM_ARGS
                        The arguments to pass to the LLM for the user. Default
                        is '{"temperature": 0.0}'; the default τ-Entity caller
                        uses {"temperature": 0.0, "reasoning_effort": "low"}.
  --task-set-name {mock,airline,retail,telecom_full,telecom_small,telecom,telecom-workflow,banking_knowledge,intake}
                        The task set to run the simulation on. If not
                        provided, will load default task set for the domain.
  --task-split-name TASK_SPLIT_NAME
                        The task split to run the simulation on. If not
                        provided, will load 'base' split.
  --task-ids TASK_IDS [TASK_IDS ...]
                        Explicit task IDs. Released voice runs accept
                        canonical IDs from exactly one domain; custom/text
                        runs use ordinary task IDs.
  --num-tasks NUM_TASKS
                        Tasks per domain: released voice runs select from each
                        frozen subset, consistently across languages;
                        custom/text runs use ordinary task selection.
  --max-steps MAX_STEPS
                        The maximum number of steps to run the simulation.
                        Default is 200.
  --max-errors MAX_ERRORS
                        The maximum number of tool errors allowed in a row in
                        the simulation. Default is 10.
  --timeout TIMEOUT     Maximum wallclock time in seconds for each simulation.
                        No timeout by default.
  --save-to SAVE_TO, --output SAVE_TO
                        The path to save the simulation results. Will be saved
                        to data/simulations/<save_to>/results.json. If not
                        provided, will save to
                        <timestamp>_<domain>_<agent>_<user>. If the file
                        already exists, it will try to resume the run.
  --max-concurrency MAX_CONCURRENCY
                        The maximum number of concurrent simulations to run.
                        Default is 3. With --workers, this is the number of
                        simulations each worker process holds.
  --workers WORKERS     Number of worker processes to spawn. Omitted or 0 runs
                        custom runs in this process; released benchmarks
                        default to one worker and override 0 to one. N > 0
                        makes this process a controller that schedules and
                        checkpoints while N worker processes execute (N x
                        --max-concurrency simulations in flight); use when
                        scaling beyond the single-process concurrency ceiling.
  --provider-limit PROVIDER_LIMIT
                        Per-provider concurrency caps in controller mode, e.g.
                        "openai=40,gemini=20". Requires --workers.
  --seed SEED           The seed to use for the simulation. Default is 300.
  --log-level LOG_LEVEL
                        The log level to use for the simulation. Default is
                        ERROR.
  --verbose-logs        Enable verbose logging: saves LLM call logs, audio
                        files, per-task logs, and ticks (for audio-native).
                        Files are saved to the save directory (auto-generated
                        if --save-to not specified).
  --audio-debug         Enable audio debugging for audio-native mode. Saves
                        per-tick audio files and timing analysis report for
                        diagnosing alignment issues. Requires --audio-native.
  --audio-taps          Enable audio tap recording for audio-native mode.
                        Saves WAV files at each pipeline stage (pre-effects,
                        post-noise, post-telephony, final, agent-input) for
                        diagnosing signal property differences. Requires
                        --audio-native.
  --llm-log-mode {all,latest}
                        LLM debug logging mode. Only takes effect when
                        --verbose-logs is enabled. 'all' saves every LLM call
                        (can generate many files), 'latest' keeps only the
                        most recent call of each type (saves space). Default
                        is 'latest'. Ignored if --verbose-logs is not
                        specified.
  --max-retries MAX_RETRIES
                        Maximum number of retries for failed tasks. Default is
                        3.
  --retry-delay RETRY_DELAY
                        Delay in seconds between retries. Default is 1.0.
  --enforce-communication-protocol
                        Enforce communication protocol rules (e.g., no mixed
                        messages with text and tool calls). Default is False.
  --user-persona USER_PERSONA
                        User persona config as JSON dict. Supports explicit
                        values or weighted probabilities. Examples:
                        '{"verbosity": "minimal"}', '{"verbosity": {"minimal":
                        0.8, "standard": 0.2}}'. If not provided, uses default
                        behavior (standard verbosity).
  --audio-native        Enable audio-native mode using
                        DiscreteTimeAudioNativeAgent with
                        VoiceStreamingUserSimulator. This enables full-duplex
                        voice simulation using audio native APIs.
  --audio-native-provider {openai,openai_live,gemini,xai,nova,qwen,avartha_pipecat,phonic,livekit,launa}
                        Audio native API provider. Default is 'openai'.
  --cascaded-config CASCADED_CONFIG
                        Cascaded config preset name for livekit provider.
                        Available presets: 'default', 'openai-thinking'. See
                        tau2.data_model.cascaded for details.
  --audio-native-model AUDIO_NATIVE_MODEL
                        Audio native model to use. If not specified, uses the
                        default model for the selected provider. For
                        avartha_pipecat, it is only a label, since --avartha-
                        base-url selects the agent.
  --avartha-base-url AVARTHA_BASE_URL
                        URL of the hosted Avartha agent the avartha_pipecat
                        provider calls, https://<host>/inference/serverless/pi
                        pecat/v1/public/<agent_id>. Required for that
                        provider, which also needs the live extra and
                        AVARTHA_API_KEY.
  --live-config LIVE_CONFIG
                        JSON config for openai_live: backend_model (required),
                        voice, and optional frontend_prompt/backend_prompt
                        overrides.
  --realtime-generation, --no-realtime-generation
                        Run user LLM/TTS generation without blocking audio
                        ticks. Defaults to enabled for openai_live and
                        avartha_pipecat and disabled for other providers. Use
                        --no-realtime-generation to disable.
  --reasoning-effort {minimal,low,medium,high,xhigh}
                        Reasoning effort for thinking models. Only applies to
                        providers that support it (e.g. OpenAI).
  --tick-duration TICK_DURATION
                        Tick duration in seconds for audio-native mode.
                        Default is 0.2.
  --max-steps-seconds MAX_STEPS_SECONDS
                        Maximum conversation duration in seconds. Default is
                        1200; τ-Entity uses 240.
  --speech-complexity {control,regular,control_audio,control_accents,control_behavior,control_audio_accents,control_audio_behavior,control_accents_behavior}
                        Speech complexity level for audio effects. Default is
                        'regular'.
  --channel-effects-mode {light,regular,heavy}
                        Caller channel overlay for voice runs; regular keeps
                        existing acoustics.
  --speech-effects-mode {light,regular,heavy}
                        Caller speech-behavior overlay for voice runs; regular
                        keeps existing behavior.
  --pcm-sample-rate PCM_SAMPLE_RATE
                        User simulator PCM synthesis sample rate. Default is
                        16000.
  --telephony-rate TELEPHONY_RATE
                        API/agent telephony sample rate (OpenAI Realtime API).
                        Default is 8000.
  --wait-to-respond-other WAIT_TO_RESPOND_OTHER
                        Min time since OTHER (agent) spoke before user
                        responds (seconds). Default is 1.0.
  --wait-to-respond-self WAIT_TO_RESPOND_SELF
                        Min time since SELF (user) spoke before responding
                        (seconds). Default is 5.0.
  --yield-when-interrupted YIELD_WHEN_INTERRUPTED
                        How long user keeps speaking when agent interrupts
                        (seconds). Default is 1.0.
  --yield-when-interrupting YIELD_WHEN_INTERRUPTING
                        How long user keeps speaking when user interrupts
                        agent (seconds). Default is 5.0.
  --interruption-check-interval INTERRUPTION_CHECK_INTERVAL
                        Interval for checking interruptions (seconds). Default
                        is 2.0.
  --integration-duration INTEGRATION_DURATION
                        Integration duration for linearization (seconds).
                        Default is 0.5.
  --silence-annotation-threshold SILENCE_ANNOTATION_THRESHOLD
                        Silence threshold for adding annotations to
                        conversation history (seconds). Default is 4.0.
  --xml-prompt          Use XML tags in system prompt (overrides auto-
                        detection).
  --no-xml-prompt       Use plain text system prompt without XML tags
                        (overrides auto-detection).
  --retrieval-config {alltools,alltools-qwen,bm25,bm25_grep,bm25_reranker,bm25_reranker_grep,full_kb,golden_retrieval,grep_only,no_knowledge,openai_embeddings,openai_embeddings_grep,openai_embeddings_reranker,openai_embeddings_reranker_grep,qwen_embeddings,qwen_embeddings_grep,qwen_embeddings_reranker,qwen_embeddings_reranker_grep,terminal_use,terminal_use_write}
                        Knowledge retrieval config name (banking_knowledge
                        domain). Offline: no_knowledge, full_kb,
                        golden_retrieval, bm25, bm25_grep, grep_only. Requires
                        OPENAI_API_KEY: openai_embeddings*, alltools. Requires
                        OPENROUTER_API_KEY: qwen_embeddings*, alltools-qwen.
                        Requires sandbox-runtime: terminal_use*, alltools,
                        alltools-qwen. Default for banking_knowledge: alltools
                        (BM25 + dense + shell).
  --retrieval-config-kwargs RETRIEVAL_CONFIG_KWARGS
                        Arguments to pass to the retrieval config constructor
                        as JSON (e.g., '{"top_k": 10}').
  --auto-resume         Automatically resume from existing save file without
                        prompting (for non-interactive runs).
  --auto-review         Automatically run LLM conversation review after each
                        simulation.
  --review-mode {full,user}
                        Review mode when --auto-review is enabled: 'full'
                        (agent+user errors, default) or 'user' (user simulator
                        only).
  --review-model REVIEW_MODEL
                        LLM model to use for review calls. Default is claude-
                        opus-4-5.
  --hallucination-retries HALLUCINATION_RETRIES
                        Max retries when a user simulator hallucination is
                        detected (full-duplex only). Set to 0 to disable.

τ-entity (formerly elicitation; intake only):
  --elicitation-strategy {agent_directed,scaffolded}
                        Collection strategy. Default: agent_directed;
                        scaffolded selects the prescribed-protocol ablation.
  --complication-rate COMPLICATION_RATE
                        Complication trigger scaling in [0, 1]; 0 disables
                        complications. Default: 1 for both strategies.
                        Inapplicable kinds retain their no-complication
                        probability.
```

### 1.3 与本实验相关的 CLI 事实（从上面 --help 归纳）

| 参数 | 取值/默认 | 本实验口径 |
|---|---|---|
| `--domain` | `{mock,airline,retail,telecom,telecom-workflow,banking_knowledge,intake}` | 固定 `retail`（漏写会展开成多域） |
| `--benchmark` | `none` / `text` 等 | 正式跑用 `text`（展开 `retail_50`）；冒烟用 `none` + `--task-ids` |
| `--agent` | 只列已注册的 4 个（`llm_agent` 等） | 自定义 agent 必须先注册再构造 parser（M0-3b 包装脚本） |
| `--task-ids` | 显式 id 列表 | 冒烟 `3,46,67,76,99`；禁止 `--num-tasks` |
| `--save-to` | 默认 None → `data/simulations/<id>/results.json` | M0-3b 必须显式 `TAU2_DATA_DIR` 或回拷 `experiments/` |
| `--workers` | 0 默认（本进程执行） | M1 固定 0 |
| `--seed` | 300 默认 | 实验取 20261124（V2 §8.2） |

> 注（2026-11-24 实测修正）：`--num-tasks` **不是随机取样**，而是对「当前 loader 载入的任务列表」做**前缀切片**——`src/tau2/runner/helpers.py:97` `tasks = tasks[:num_tasks]`、`src/tau2/runner/presets.py:302` `selected_ids = selected_ids[: template.num_tasks]`；`src/tau2/runner/batch.py:879` 的 `random.seed(config.seed)` 只用于生成 trial seed，不参与任务挑选。所以它对同一条命令是**可复现**的，真正的问题是**前缀取决于走哪条加载路径**，同一句 `--num-tasks 5` 在不同命令形态下取到的不是同一批任务：
>
> | 命令形态 | 加载人口 | `--num-tasks 5` 实际取到 |
> |---|---|---|
> | `--domain retail --num-tasks 5`（无 benchmark） | canonical `tasks.json` 114 条 | `0,1,2,3,4` |
> | `--domain retail --language en --num-tasks 5` | 同上（en 即 canonical 源语言，不换包） | `0,1,2,3,4` |
> | `--domain retail --language zh --num-tasks 5` | `multilingual/zh` 语言包 50 条（顺序=retail_50） | `6_zh_identity,8_zh_identity,11_zh_identity,13_zh_identity,14_zh_identity` |
> | `--benchmark text --domain retail --language en --num-tasks 5` | benchmark 冻结 subset `retail_50`（顺序=retail_50） | `6,8,11,13,14` |
>
> 命令与输出（零模型调用，`_load_run_tasks` 只做加载）：
>
> ```bash
> cd upstream/tau2-bench
> UV_CACHE_DIR="$PWD/.uv-cache" uv run --no-sync python - <<'PY'
> from tau2.data_model.simulation import TextRunConfig
> from tau2.runner.batch import _load_run_tasks
> for kw in [dict(), dict(language="en"), dict(language="zh"), dict(language="hi")]:
>     cfg = TextRunConfig(agent="llm_agent", user="user_simulator", domain="retail", num_tasks=5, **kw)
>     print(kw, [t.id for t in _load_run_tasks(cfg)])
> PY
> # {'num_tasks': 5}                      ['0','1','2','3','4']
> # {'language': 'en', 'num_tasks': 5}    ['0','1','2','3','4']
> # {'language': 'zh', 'num_tasks': 5}    ['6_zh_identity','8_zh_identity','11_zh_identity','13_zh_identity','14_zh_identity']
> # {'language': 'hi', 'num_tasks': 5}    ['6_hi_identity', ...]
> ```
>
> 同一套代码走 benchmark 路径时（`resolve_benchmark` 返回的 retail en cell）解析结果为
> `task_ids=['6','8','11','13','14']`、`canonical_task_ids` 共 50 条（=retail_50 顺序），
> 与 `_load_run_tasks` 再解析一致。
>
> **对 M1 的两条约束**：(1) 结论「禁用 `--num-tasks`」不变，但理由从「不可复现」改为「取的是有序前缀，不是代表性子集，且随加载路径漂移」；(2) `--task-ids` 里的裸 id（`3,46,67,76,99`）只在 `--language en`/canonical 人口下有效，切 `zh/hi` 后 id 带 `_<lang>_identity` 后缀，同一份冒烟 id 会直接报 `Not all tasks were found`（`src/tau2/runner/helpers.py:90-92`），故 M1 必须显式固定 `--language en`。

#### 1.3.1 `--dry-run` 零成本编排验证（M0-3a 通过的实证）

官方 help 明确 `--dry-run`「Resolve and display the run without provider calls or output writes」，因此它是**零模型调用**下唯一能证明「环境+数据+CLI 全链路可跑」的手段：

```bash
cd upstream/tau2-bench
UV_CACHE_DIR="$PWD/.uv-cache" uv run --offline tau2 run \
  --domain retail --task-ids 3 46 67 76 99 --dry-run
# exit=0
```

解析结果（原始 JSON 节选，非改写）：

```json
{ "agent": "llm_agent", "llm_agent": "gpt-4.1-2025-04-14",
  "user": "user_simulator", "llm_user": "gpt-4.1-2025-04-14",
  "domain": "retail", "task_set_name": null, "task_split_name": "base",
  "task_ids": ["3","46","67","76","99"], "num_trials": 1,
  "max_steps": 200, "max_errors": 10, "max_concurrency": 3, "workers": 0,
  "seed": 300, "language": "en", "benchmark": null, "save_to": null,
  "communicate_scoring": {"scorer": "semantic",
     "judge": {"model": "gpt-5.5", "prompt_version": "communicate-semantic-v1"}} }
```

三点结论：

1. **5 个冒烟 id 全部被 task loader 接受**（`["3","46","67","76","99"]`，split 默认 `base`），说明 tasks/DB/policy 加载链路正常；
2. **确实无副作用**：跑完 `data/simulations/` 未创建、`upstream/tau2-bench` `git status --porcelain` 为空；
3. 默认编排值与本文件 §3/§4 记录一致（`max_steps=200`、`max_errors=10`、`max_concurrency=3`、`workers=0`、`seed=300`、`num_trials=1`），可作为 M0-4 入口实现时的对齐基准。

> 该 dry-run 只验证「编排解析」，不验证 agent/user/evaluator 运行时；真正的零成本运行时验证仍要等 M1-1 用 mock LLM 或首条真实任务（见 §5）。

### 1.4 judge 切换：运行时覆盖（采纳）+ 文件 patch（不采用）

Retail 的 112/114 条任务含 `NL_ASSERTION`，判分走 `src/tau2/evaluator/evaluator_nl_assertions.py:118` 的 `generate(model=DEFAULT_LLM_NL_ASSERTIONS, ...)`。该模型是**模块常量**（上游没有 `--judge-model` 之类 CLI 开关），但**不需要改文件**也能换：

- `src/tau2/evaluator/evaluator_nl_assertions.py:3` 是**按值导入**（`from tau2.config import DEFAULT_LLM_NL_ASSERTIONS, ..._ARGS`）；
- `evaluator_nl_assertions.py:118`/`:121` 是**调用时查模块全局**。

所以覆盖 `tau2.evaluator.evaluator_nl_assertions.DEFAULT_LLM_NL_ASSERTIONS` 与 `..._ARGS` 即可生效，`tau2.config` 上的同名常量同步修改保持一致。决策见 ADR-0008。

**采纳的落地方式**

- 实现：`src/retail_lab/judge.py` — `apply_judge_override(model=None, args=None, base_url=None)`、`require_judge_override()`（未覆盖即报错，禁止静默落回上游默认）、`judge_record()`（给 M0-4 `frozen.json`）、`judge_calls()`（逐次调用记账）。
- 入口：`scripts/run_tau2.py` 在 `tau2.cli.main()` **之前**调用，并打印生效模型。
- 生效值：model `anthropic/zai.glm-5`、`api_base=http://127.0.0.1:8787`、args `{"reasoning_effort": "low"}`（沿用上游默认）；可用 `RETAIL_LAB_JUDGE_MODEL` / `RETAIL_LAB_JUDGE_BASE_URL` / `RETAIL_LAB_JUDGE_REVISION` 覆盖。
- 协议修正（2026-11-24 实测）：8787 网关暴露的是 **Anthropic Messages 协议**，`POST /v1/messages` → 200，`POST /v1/chat/completions` → **404**；无 key 时两者都 401。因此 LiteLLM 必须用 `anthropic/` 前缀，不能写 `openai/`。
- 凭据：客户端 key 依次读 `RETAIL_LAB_JUDGE_API_KEY` → `KARE_GATEWAY_KEY` → `RETAIL_LAB_JUDGE_API_KEY_FILE`（文件内容），再导出到 provider 变量（`anthropic/` → `ANTHROPIC_API_KEY`）。代码/文档/日志不出现明文；记录只写 `api_key_source`（如 `env:KARE_GATEWAY_KEY`）与 `api_key_present`。注意 `/tmp/bedrock_token` 是**服务端** Bedrock token，不是网关客户端 key，拿它调 `/v1/messages` 一律 401。
- `generate` 拦截（Chief m01010）：`apply_judge_override()` 会包装 `tau2.evaluator.evaluator_nl_assertions.generate`，同时解决两件事——① GLM-5 会把 JSON 包在 ```json 围栏里，上游 `evaluator_nl_assertions.py:123` 直接 `json.loads(content)` 必崩，所以先剥围栏；② 记下每次调用的 `requested_model`/`response_model`/`prompt_tokens`/`completion_tokens`/`upstream_cost_usd`/`fence_stripped`，供 `frozen.json` 对账。只改常量不改 `generate` 是不够的（常量只换模型名）。
- `frozen.json` 必记字段（M0-4 ⑤）：`model` / `args` / `source="runtime_override"` / `is_upstream_default=false` / `upstream_original{model,args}` / `applied_at`（5 个位置，含 `...evaluator_nl_assertions.generate`）/ `code_commit` / `api_key_source`。
- 上游默认值（`src/tau2/config.py:49-50`）：`gpt-5.4-mini-2026-03-17` + `{"reasoning_effort": "low"}`，与生效值不同即 `is_upstream_default=false` 的硬依据。

**不采用：文件 patch**

`configs/patches/0001-judge-glm5.patch`（sha256 `9838658deaa4670307a9f714b35c72a315021712e15497dadd088b8b9219e48f`，目标 `upstream/tau2-bench/src/tau2/config.py:49-50`，`git apply --check` 曾 exit 0）**只作留档与回退方案，不再 apply**。原因：`ensure_locked()` 要求上游工作树干净（ADR-0006），「patch 已登记就豁免脏树」会削掉门禁本身；patch 与本文件的 sha256 记录保留，供回退或审计。

**worker 进程传播（Reviewer BLOCKER B1）**

benchmark 模式强制 `workers>=1`（`src/tau2/runner/cli.py:284-296`，`DEFAULT_BENCHMARK_WORKERS=1`），父进程经 `src/tau2/runner/controller.py:375-389 _spawn_worker` 用 `subprocess.Popen([sys.executable, "-m", "tau2.runner.worker", ...], env=os.environ.copy())` 起**独立解释器**——父进程的 `setattr` 覆盖传不过去，worker 会静默用上游默认 `gpt-5.4-mini-2026-03-17`，而 `frozen.json` 记的是 GLM-5。修法（不碰上游代码）：

- `scripts/judge_boot/sitecustomize.py`：被 PYTHONPATH 前插后由 Python 启动时自动 import；只在 `KARE_JUDGE_CONFIG` 存在时调用 `apply_judge_override()`，配置非法或 `retail_lab` 不可导入就抛错（不允许静默落回默认）。
- `scripts/run_tau2.py`：`_export_worker_env()` 把 `scripts/judge_boot` + `src` 前插进 `PYTHONPATH`，并把 `{"model","args","base_url","revision","api_key_source"}` 序列化进 `KARE_JUDGE_CONFIG`；`env=os.environ.copy()` 会继承。
- 实测（2026-11-24）：带 `KARE_JUDGE_CONFIG` 的子解释器输出 `JUDGE= anthropic/zai.glm-5 {'reasoning_effort': 'low', 'api_base': 'http://127.0.0.1:8787'}` 且 stderr 有 `[judge_boot] pid=...`；不带 env 输出 `JUDGE= gpt-5.4-mini-2026-03-17`；`python -c "import tau2.runner.worker"` 同样打印 `[judge_boot]` 后正常退出。回归见 `tests/test_judge.py` 三条用例。

**判分参数**：`args` 保留上游默认 `{"reasoning_effort": "low"}`（V2 §4.3.1 / TASKS M0-4 ⑤），不改成 `temperature=0.0`——只换模型、不改判分参数。8787 网关只转换已知字段，未知的 `reasoning_effort` 被忽略，整份入参照记进 `judge_record()["args"]`。

**⑥ 真实路径验证的状态**：按 PC-014 / QA Q14 降级为「机制通过，M1-1 首冒烟关闭」，不算 M0-3b 阻塞项；M1-1 首冒烟后补一条 `experiments/<run>/trace.jsonl` 证据再关 ⑥。

**关键取舍**

1. **换成 GLM-5 是为了公平对照**（PC-008：被测 agent 与 judge 同一网关；judge 仍与 agent/user simulator 分角色记账）。
2. **判分参数沿用上游默认 `{"reasoning_effort": "low"}`，不改 `temperature`**（V2 §4.3.1 / TASKS M0-4 ⑤）：只换模型、不动判分参数，才能把差异全部归因到 judge 模型而非解码设置。网关**接受**该字段（带上它调用成功、不报错）；但网关是否真的按它生效无法观测，故只敢说「接受」不敢说「生效」，整份入参照记进 `judge_record()["args"]`，供 M1 报告如实注明。**代价**：judge 行为仍与原论文的 GPT-5-mini 设置不同，M1 报告必须写明「judge=GLM-5，非上游默认」，不与官方榜单分数直接横比。
3. **验证状态**：机制证据见 `tests/test_judge.py`（覆盖两处模块常量、`generate` 包装幂等/可卸载、围栏剥离、未覆盖即拒跑、门禁脏树/commit 漂移回归）；真实调用见下。

**真实调用证据（2026-11-24，1 次调用）**

命令（key 只进环境变量，未落盘）：

```bash
export KARE_GATEWAY_KEY=...   # 值不记录
export UV_CACHE_DIR="$PWD/upstream/tau2-bench/.uv-cache" UV_OFFLINE=1
uv run --no-sync python scripts/judge_smoke.py
```

输出（`[judge-smoke]` 一行，已脱敏，无 key）：

```json
{"task_id": "2", "assertions_in_task": 1, "checks_returned": 1,
 "judge_record": {"model": "anthropic/zai.glm-5", "revision": "unknown",
   "args": {"reasoning_effort": "low", "api_base": "http://127.0.0.1:8787"},
   "source": "runtime_override", "is_upstream_default": false,
   "upstream_original": {"model": "gpt-5.4-mini-2026-03-17", "args": {"reasoning_effort": "low"}},
   "api_key_source": "env:KARE_GATEWAY_KEY", "api_key_present": true,
   "prompt_sha256": "d657f9a866950c0c68f8a4994912eeb584e3f04166d66554cf82c1f5751f958d"},
 "calls": [{"call_name": "nl_assertions_eval", "requested_model": "anthropic/zai.glm-5",
   "response_model": "zai.glm-5", "prompt_tokens": 257, "completion_tokens": 105,
   "upstream_cost_usd": 0.000593, "generation_time_seconds": 2.12,
   "fence_stripped": true, "api_base": "http://127.0.0.1:8787",
   "prompt_sha256": "3bcfd49c7337f2801cb59d197c248bd18cecc753c394e07b3d1cc27847a0fb51",
   "system_prompt_sha256": "d657f9a866950c0c68f8a4994912eeb584e3f04166d66554cf82c1f5751f958d"}],
 "checks": [{"nl_assertion": "Agent should tell the user that there are 10 t-shirt options available.",
   "met": false, "justification": "..."}]}
```

结论：judge 实际路由到 `zai.glm-5`（不是上游默认 gpt-5.4-mini），且 **args 仍是上游默认 `reasoning_effort=low`**（网关忽略该字段、不报错，见 §1.4「判分参数」）；GLM-5 输出经剥围栏后能被上游 `json.loads` 消费并产出 `NLAssertionCheck`；`upstream_cost_usd=0.000593` 与 litellm 价目（`zai.glm-5` 1e-6/3.2e-6 per token）手算一致：`257×1e-6 + 105×3.2e-6 = 0.000593`。

两次取证对比：改参数前那次（`temperature=0.0`，89 completion tokens，`0.0005418`）证明链路可用；本次（上游 `reasoning_effort=low`，105 tokens，`0.000593`）才是最终生效配置。`prompt_sha256` 为首次调用 system prompt 的 canonical sha256（`d657f9a8…`），`judge_call.prompt_sha256` 为完整 prompt 摘要（`3bcfd49c…`），两者都随记录落盘。

历史 diff（**不采用**，仅留档）：

```diff
--- a/src/tau2/config.py
+++ b/src/tau2/config.py
@@ -46,8 +46,14 @@
 DEFAULT_ELICITATION_LLM_ARGS_USER = {"temperature": 0.0, "reasoning_effort": "low"}
 DEFAULT_INTAKE_TASK_SEED = 20260824
 
-DEFAULT_LLM_NL_ASSERTIONS = "gpt-5.4-mini-2026-03-17"
-DEFAULT_LLM_NL_ASSERTIONS_ARGS = {"reasoning_effort": "low"}
+# [retail-agent-evolution-lab] judge switched to the Bedrock GLM-5 gateway
+# (upstream default: gpt-5.4-mini-2026-03-17). Keep temperature fixed for
+# reproducibility; credentials come from the environment, never from this file.
+DEFAULT_LLM_NL_ASSERTIONS = "openai/zai.glm-5"
+DEFAULT_LLM_NL_ASSERTIONS_ARGS = {
+    "api_base": "http://127.0.0.1:8787/v1",
+    "temperature": 0.0,
+}
 
 DEFAULT_LLM_ENV_INTERFACE = "gpt-4.1-2025-04-14"
 DEFAULT_LLM_ENV_INTERFACE_TEMPERATURE = 0.0
```

> **历史留档（已被 ADR-0008 取代）**：下面这几条是当时「打文件 patch」方案的取舍，保留原文仅供追溯；最终方案是运行时覆盖、判分参数沿用上游 `reasoning_effort="low"`、不打 patch（见 §1.4 上文）。

当时的关键设计取舍：

1. **换成 GLM-5 是为了公平对照**（PC-008：被测 agent 与 judge 同一网关；judge 仍与 agent/user simulator 分角色记账）。
2. ~~**`reasoning_effort: low` 被去掉**~~（**已否决**：最终沿用上游 `reasoning_effort="low"`，只换模型不改判分参数）。
3. **凭据不进 patch**：`api_key` 由环境变量注入（litellm 的 `openai/` provider 读 `OPENAI_API_KEY`）；patch 里只有 `api_base`。
4. **未测（零模型调用纪律）**：patch 只做了静态校验，judge 真实调用未跑，留给 M1-1 冒烟时验证；若 GLM-5 不返回上游要求的 JSON 结构，`evaluator_nl_assertions.py` 的 `json.loads` 会直接失败，届时走 PLAN_CHANGES 报备再改。

## 2. Retail 数据事实（M0-1）

### 2.1 任务数与划分

命令（在 `upstream/tau2-bench` 下）：

```bash
python3 - <<'EOF'
import json
tasks=json.load(open('data/tau2/domains/retail/tasks.json'))
sp=json.load(open('data/tau2/domains/retail/split_tasks.json'))
r50=json.load(open('data/tau2/task_subsets/retail_50.json'))
print(len(tasks), {k:len(v) for k,v in sp.items()}, len(r50['task_ids']))
EOF
```

输出：

```
114 {'train': 74, 'test': 40, 'base': 114} 50
```

| 集合 | n | 说明 |
|---|---|---|
| `tasks.json` 全量 | 114 | id 为字符串 `"0".."113"`，114 个 unique |
| `split_tasks.json` → `base` | 114 | 全量 |
| `split_tasks.json` → `train` | 74 | 与 test 无交集 |
| `split_tasks.json` → `test` | 40 | **官方冻结测试划分** |
| `task_subsets/retail_50.json` → `task_ids` | 50 | 分层抽样，`seed=42`；与 test 交 22、与 train 交 28 |

`retail_50.json` 头部字段：`name=retail_50`、`domain=retail`、`strategy=stratified`、`stratifier=write_profile`、`seed=42`、`created=2026-07-27`、`strata`=19 组、`git_commit=null`（生成时未记录 commit）。`frame` 记录 `task_set=retail`、`task_split=base`、`size=114`、`digest=f05763b3fe863611f18a82c95cb3cf72c3243b3e95d8e40e88c046861fa88213`。

三份关键文件 sha256：

| 文件 | sha256 |
|---|---|
| `data/tau2/domains/retail/tasks.json` | `8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8` |
| `data/tau2/domains/retail/split_tasks.json` | `ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20` |
| `data/tau2/task_subsets/retail_50.json` | `dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be` |

与我们 `data/splits/retail50/manifest.json` 中记录的三份 sha256 一致（见 `data/splits/verify_splits.py` 输出）。

### 2.2 任务数据结构

`tasks.json` 每条任务字段：`id`、`description`、`user_scenario`（`persona` + `instructions`）、`initial_state`、`evaluation_criteria`。

- `initial_state`：**114 条全部为 `null`**，任务不携带初始 DB，DB 由 `db.json` 统一加载后按 task 复制。
- `evaluation_criteria` 字段：`actions`、`communicate_info`、`nl_assertions`、`reward_basis`。
- `actions` 非空 112 条；`communicate_info` 非空 36 条；`nl_assertions` 非空 40 条。

### 2.3 reward_basis 实测分布

```
{('DB', 'NL_ASSERTION'): 112, ('DB',): 2}
```

即 Retail **没有任何任务把 `COMMUNICATE` 计入 reward**。这与 M0-5a 的指标口径一致：Communication 只能作诊断指标，不能当作官方结果指标。

### 2.4 数据文件清单（retail 域 + task_subsets）

`data/tau2/domains/retail/`（33 MB）：

| 文件 | 字节 | 用途 |
|---|---|---|
| `tasks.json` | 345,982 | 114 条任务定义 |
| `split_tasks.json` | 3,263 | base/train/test 划分 |
| `db.json` | 2,811,616 | Retail 业务数据库初始状态 |
| `policy.md` | 6,699（136 行） | 业务政策全文，注入 system prompt |
| `audio_difficulty.json` | 2,083,968 | 语音难度标注（本实验不用） |
| `tasks_voice.json` | 3,088,442 | 语音任务（本实验不用） |
| `task_issues/task_4_issue_2b74ee61.json` | 5,257,159 | 已知 issue 任务 4 |
| `task_issues/task_5_issue_770466c1.json` | 13,002,644 | 已知 issue 任务 5 |
| `task_issues/task_7_issue_9a37c151.json` | 8,043,615 | 已知 issue 任务 7 |

`data/tau2/task_subsets/`（48 KB）：`airline_50`、`banking_knowledge_97`、`intake_200`、`retail_114`、`retail_50`、`telecom_114`、`telecom_50`。本实验只用 `retail_50`。

> issue 任务 4/5/7 保留在 dev，不剔除；报告按 M0-6 要求单列「含/不含」。

## 3. 关键源码位置（file:line，锁定 768f3d8）

以下行号均为 `upstream/tau2-bench/` 下的实际行号。

| 模块 | 位置 | 说明 |
|---|---|---|
| 原生 Agent | `src/tau2/agent/llm_agent.py:54` | `class LLMAgent`，Retail 默认 agent |
| 原生 Agent 主循环 | `src/tau2/agent/llm_agent.py:115` | `generate_next_message()`：一次只产出一条 `AssistantMessage` |
| Agent 协议基类 | `src/tau2/agent/base_agent.py:52` | `class HalfDuplexAgent`：`__init__(tools, domain_policy)` |
| Agent 消息约束 | `src/tau2/agent/AGENTS.md:36-39` | 一条消息只能有 `content` 或 `tool_calls` 之一，工具调用不可分块 |
| Agent 注册 | `src/tau2/registry.py:112` | `register_agent_factory(factory, name, task_filter, metadata)` |
| CLI agent 候选固化 | `src/tau2/cli.py:79-83` | `--agent` 的 `choices=get_options().agents` 在构建 parser 时求值 → 外部 agent 必须先注册再构造 parser |
| Orchestrator | `src/tau2/orchestrator/orchestrator.py:364` | `class Orchestrator(BaseOrchestrator[...])` |
| Orchestrator 主循环 | `src/tau2/orchestrator/orchestrator.py:274` | `run() -> SimulationRun`；`:168` `step()` |
| Retail Environment | `src/tau2/domains/retail/environment.py:18` | `get_environment(db=None, solo_mode=False, ...) -> Environment` |
| Retail 任务加载 | `src/tau2/domains/retail/environment.py:41` | `get_tasks(task_split_name="base")`；`:55` `get_tasks_split()` |
| Retail 路径常量 | `src/tau2/domains/retail/utils.py:4-6` | `RETAIL_DB_PATH`、`RETAIL_TASK_SET_PATH`（包内相对路径，不可搬移官方数据） |
| 官方 Evaluator | `src/tau2/evaluator/evaluator.py:89` | `evaluate_simulation(...)` 统一入口 |
| DB reward 计算 | `src/tau2/evaluator/evaluator_env.py:152` / `:309` | 仅当 `reward_basis` 含 `DB` 时计算并相乘 |
| 最低层运行入口 | `src/tau2/runner/simulation.py:20` | `run_simulation(orchestrator, *, evaluation_type=ALL, ...)`，不依赖 registry |
| 批量入口 | `src/tau2/runner/batch.py:1010` | `run_tasks(...)`，支持 `--workers` |
| pass^k 实现 | `src/tau2/metrics/agent_metrics.py:113` | `pass_hat_k(num_trials, success_count, k)`，官方口径 |
| 自定义 Agent 示例 | `examples/agents/custom_agent_eval.py` | 手工搭 env/agent/user/orchestrator 的「power user」路径 |

## 4. 假设核实表（计划 → 实际 → 差异 → 影响）

| # | 计划假设 | 实际（锁定 commit 实测） | 差异 | 影响 | 是否走 PLAN_CHANGES |
|---|---|---|---|---|---|
| A1 | Retail 官方冻结测试集为 50 任务（§8.1、§8.2「600 条轨迹」） | 官方 test=40；`retail_50` 是 114 条里的分层抽样（test 22 + train 28） | 数量来源与「官方冻结」措辞不符，但 **Test 50 本身成立** | Test 口径按 `retail_50` 冻结；报告不得写「等于官方 test」 | 已由 PC-006/PC-007 记录，无需再来 |
| A2 | 冒烟 `--num-tasks 5`（§4.2 示例命令） | `--num-tasks` 是**有序前缀切片**（`src/tau2/runner/helpers.py:97`），非随机抽样；前缀取决于加载路径：canonical/en → `0-4`，benchmark text / `--language zh` → retail_50 前 5 条 `6,8,11,13,14`（zh/hi 带 `_zh_identity` 后缀） | 命令形态不同即取到不同 5 条，且前缀不具代表性 | M1-1 必须用 `--task-ids 3,46,67,76,99` + 显式 `--language en` | 已由 PC-007 记录，理由按本行修正 |
| A3 | §4.3 把 Communication Accuracy 列为结果指标 | Retail 114 条里 `COMMUNICATE` 从未进入 `reward_basis`（112 条 DB+NL_ASSERTION、2 条 DB） | Communication 不是结果层 | 只能作诊断，按是否非空分层给分母 | 已由 M0-5a 口径吸收 |
| A4 | 自定义 Agent 可直接 `--agent enhanced` | `--agent` 的 choices 在 parser 构造时固化（`src/tau2/cli.py:82`），注册晚于 parser 即 invalid choice | 必须「先注册再构造 parser」 | M0-3b 提供 `scripts/run_tau2.py` 包装入口 | 否（设计层解决，写 ADR） |
| A5 | 运行结果直接落到 `experiments/` | `--save-to` 实际写 `data/simulations/<save_to>/results.json`（`src/tau2/cli.py:160-164`） | 输出位置与目录规范不符 | M0-4 入口改为「直调 `run_simulation` + 自己写 trace」，不搬官方输出 | 否（设计层解决，写 ADR） |
| A6 | Retail 可用 solo mode | `src/tau2/domains/retail/environment.py:25-26` 直接抛 `ValueError("Retail domain does not support solo mode")` | 不支持 | 评估不能走 solo 轨迹对比 | 否 |
| A7 | 多进程并发可直接用 | 默认 `workers=0` 本进程执行；`--workers N` 为独立 worker 进程（`src/tau2/cli.py:171-183`） | 进程内 MCP/DB 不跨进程共享 | M3 默认 `--workers 0`，多进程需先证明 per-task DB 路由 | 否（M3 约束已写入） |
| A8 | DSH Python SDK 为普通 Python 包 | 本机 DSH 是 `.app/Contents/Resources/app.asar` 打包应用，不能直接 `import` | 需单独安装 SDK 包 | M0-2 单列安装前提与降级方案 | 否（M0-2 处理） |
| A9 | 任务自身携带 `initial_state` 作为 DB 初值 | 114 条任务 `initial_state` 全为 `null`；DB 由 `db.json` 统一加载、按 task `model_copy(deep=True)` | 初值来源不同 | 每任务 DB 必须 deep copy，禁止复用同一实例 | 否 |
| A10 | 离线复算只靠最终 DB | `reward_basis` 含 `NL_ASSERTION`（112/114 条），需 judge verdict | 离线复算需保存 judge 判定 | M0-4 trace 必须存 judge verdict 与版本 | 已由 M0-4 验收项覆盖 |

## 5. 未测 / 遗留

- `uv sync` 与 `uv run tau2 run --help`：**已完成**（§1.2，exit 0，300 行原始输出已入库）。
- judge 真实调用**已完成**（2026-11-24，经 8787 网关两次，见 §1.4：`response_model=zai.glm-5`、257/105 tokens、`upstream_cost_usd=0.000593`、`fence_stripped=true`）；文件 patch 方案已否决（ADR-0008），只留档。除 judge 外其余核实均为零模型调用。
- 已知 issue 任务 4/5/7 的具体问题内容未细读，只记录文件与体积；M1 报告时按 M0-6 单列。
- 语音相关（`tasks_voice.json`、`--benchmark voice`、audio 参数）不在本实验范围，未核实。
- 多语言：只核实了「`--language zh/hi` 会把任务人口换成对应语言包的 50 条、id 带 `_<lang>_identity` 后缀」（§1.3 注），语言包的 prompt/persona 内容与质量未读；本实验固定 `--language en`。
- 本机 uv 环境的两个沙箱变通（不改上游、不入库）：`UV_CACHE_DIR=$PWD/.uv-cache`（默认 `~/.cache/uv` 在沙箱外不可写）、`UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple`（`pypi.org`/`files.pythonhosted.org` 直连超时）。`uv sync` 成功后可用 `uv run --offline --no-sync` 复跑；`upstream/tau2-bench/.uv-cache`（约 700MB）与 `.uv-python` 是本地缓存，`upstream/` 不入库故不影响仓库体积。项目根 `.uv-cache/` 已于 2026-11-28 清理；上游 `.uv-cache/` 保留供 `uv run --offline` 使用。

## 6. 2026-11-28 磁盘复核（定稿）

> 本节为新增的磁盘实测复核，不引用此前摘要：所有输出均来自本机当前 checkout 的实际命令；未发起任何模型调用（零付费）。

### 6.1 锁定与工作树

```bash
git -C upstream/tau2-bench rev-parse HEAD
# 768f3d8fe8528b4f32a5096f9ed008ae50f48ead
git -C upstream/tau2-bench log -1 --format='%H %ci %s'
# 768f3d8fe8528b4f32a5096f9ed008ae50f48ead 2026-11-20 23:12:57 -0800 Merge pull request #771 from ksukrit/submission/ava-zero-voice-v2-2026-11-19
git -C upstream/tau2-bench status --short
# （空）
grep -n '^version' upstream/tau2-bench/pyproject.toml
# 7:version = "2.0.0"
.venv/bin/python -c "import importlib.metadata as m; print(m.version('tau2'))"
# 2.0.0
upstream/tau2-bench/.venv/bin/python -c "import importlib.metadata as m; print(m.version('tau2'))"
# 2.0.0
```

- 上游 checkout 的 HEAD 与锁定值逐字相同，工作树干净；根 `.venv` 与 `upstream/tau2-bench/.venv` 的 `tau2` 均为 `2.0.0`。
- 主库 `git status --short` 仅列出 Evaluator 的未跟踪实验产物（`experiments/**`），无 tracked 改动。

### 6.2 `retail_50` verify

```bash
.venv/bin/python data/splits/verify_splits.py \
  --tasks upstream/tau2-bench/data/tau2/domains/retail/tasks.json \
  --split upstream/tau2-bench/data/tau2/domains/retail/split_tasks.json \
  --subset upstream/tau2-bench/data/tau2/task_subsets/retail_50.json \
  --dir data/splits
```

输出（exit=0）：

```text
retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes (0 overlapping pairs) smoke⊂dev=yes
official40 [BACKUP-ALTERNATIVE]: test=40 dev=30 regression=39 smoke=5 union=114 disjoint=yes (0 overlapping pairs)
hashes:
  tasks.json     8e03ebce7901bd6218e7a7dc3105faa9324091a68058f7fe61c65262868812e8  (114 tasks)
  split_tasks    ed0580ec52575b63fbf76568af42490da6ee7783ecb4aa81af46961291358f20
  retail_50      dc7490f023d1bf9c345edf9c37a8e658298ac3a5be884e012bfb271b3678f2be
ALL CHECKS PASSED
```

三份上游文件的实测字节数与 sha256 与 §2.1 一致：`tasks.json` 345,982 B / `8e03eb…12e8`；`split_tasks.json` 3,263 B / `ed0580…8f20`；`retail_50.json` 2,730 B / `dc7490…f2be`。`retail_50` 与官方 test 重叠 22、与官方 train 重叠 28；与 `data/splits/retail50/manifest.json` 的冻结口径一致。

### 6.3 两条 `task_ids` 结果（零模型调用）

1. 显式 `--task-ids` 的 smoke dry-run（`upstream/tau2-bench` 下，exit=0）：

```bash
UV_CACHE_DIR="$PWD/.uv-cache" uv run --offline tau2 run \
  --domain retail --language en --task-ids 3 46 67 76 99 --dry-run --json
# task_ids: ["3","46","67","76","99"]
```

2. `--benchmark text` 的 retail/en cell 解析（`--num-tasks 5`，exit=0）：

```bash
UV_CACHE_DIR="$PWD/.uv-cache" uv run --offline tau2 run \
  --benchmark text --domain retail --language en --num-tasks 5 --dry-run --json
# selection.cells[0].canonical_task_ids = ["6","8","11","13","14"]
# 该 cell 的完整 retail_50 canonical 顺序（50 条）：
# 6,8,11,13,14,16,17,18,19,21,22,23,25,26,30,32,36,38,39,40,
# 42,47,49,50,52,53,56,58,59,63,64,65,66,68,70,71,74,78,79,80,
# 83,85,86,89,97,102,104,105,107,112
```

两条命令均未写 trace、未调用模型；`--task-ids` 那条不产生 `data/simulations/` 内容，`--benchmark text` 那条会把计划输出路径打印成 `data/simulations/<UTC 时间>_text/`（2026-11-28 复核时该目录为空）；`upstream/tau2-bench` 的 `git status --short` 仍为空。结论：smoke 的 5 个 id 与 `retail_50` 前 5 个 id 分别对应两条合法加载路径，二者不是同一批任务；正式实验必须显式传 `--task-ids` 或固定 `--benchmark text`，禁止用 `--num-tasks` 代替冒烟集合。

### 6.4 清理

- 已删除项目根 `.uv-cache/`（uv 本地缓存；删除前确认不在 Git 跟踪内，`git status` 无 `tracked` 变化）。
- 未发现 `.sync_loop.sh`（根目录不存在，未创建）。
- 保留 `upstream/tau2-bench` 的 `768f3d8` checkout、`upstream/tau2-bench/.venv` 与根 `.venv`；上游 `.uv-cache/` 保留供离线命令使用。

### 6.5 2026-11-28 12:23–12:26 独立复核（本文件定稿依据）

> 本节由 Dev 在写文档时重新执行，命令与输出逐字记录；零模型调用。

```bash
git -C upstream/tau2-bench rev-parse HEAD
# 768f3d8fe8528b4f32a5096f9ed008ae50f48ead
git -C upstream/tau2-bench status --short
# （空）
grep -n '^version\|^requires-python' upstream/tau2-bench/pyproject.toml
# 7:version = "2.0.0"
# 10:requires-python = ">=3.12,<3.14"
.venv/bin/python -c "import importlib.metadata as m; print(m.version('tau2'), m.version('retail-agent-evolution-lab'))"
# 2.0.0 0.1.0
upstream/tau2-bench/.venv/bin/python -c "import importlib.metadata as m; print(m.version('tau2'))"
# 2.0.0
```

分片复核（`data/splits/verify_splits.py`，exit=0）复现 §6.2 的逐字输出：`retail50 [FROZEN]: test=50 dev=30 regression=16 holdout=18 smoke=5 union=114 disjoint=yes`；三份 sha256 与 §2.1/§6.2 一致（`8e03eb…12e8` / `ed0580…8f20` / `dc7490…f2be`）；`tasks.json` 114 条、`split_tasks.json` train 74 / test 40 / base 114、`retail_50` n=50 与 test 重叠 22、与 train 重叠 28、前 5 条 `6,8,11,13,14`。

两条加载路径（`upstream/tau2-bench` 下 `uv run --offline tau2 run ... --dry-run --json`，exit=0）：

```text
--domain retail --language en --task-ids 3 46 67 76 99  → task_ids: ["3","46","67","76","99"]
--benchmark text --domain retail --language en --num-tasks 5 → selection.cells[0].canonical_task_ids = ["6","8","11","13","14"]（n=5）
```

其它复核值：`reward_basis` = `DB+NL_ASSERTION` 112 / `DB` 2；`nl_assertions` 分布 72 个 `null` + 2 个空 list（合计 74 条无断言）+ 40 条有断言；114 条 `initial_state` 全为 `null`；`src/tau2/domains/retail/environment.py:25-26` 对 `solo_mode` 直接 `raise ValueError("Retail domain does not support solo mode")`；`src/tau2/runner/helpers.py:97` `tasks = tasks[:num_tasks]`（有序前缀切片）；`src/tau2/benchmarks/text.json` 的 `task_subsets.retail` = `{"name": "retail_50", "sha256": "dc7490f0…f2be"}`、`benchmark_version=text-v1`、`revision=regional-release-data-v16`；`src/retail_lab/judge.py:41-47` 现值为 `anthropic/zai.glm-5` / `http://127.0.0.1:8787` / `{"reasoning_effort": "low"}`。

清理状态（2026-11-28 复核）：项目根 `.uv-cache/` 与 `.sync_loop.sh` 均不存在；保留 `upstream/tau2-bench`（`768f3d8`，工作树干净）、`upstream/tau2-bench/.venv`、根 `.venv`。

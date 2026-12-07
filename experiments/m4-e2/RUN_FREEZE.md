# M4-2 E2 跑批冻结件（RUN_FREEZE v1.0，2026-12-07）

依据 docs/M4_E2_PREREG.md v1.0（`518eeac`）§8。本文件冻结 E2 正式跑批配置；Reviewer 预注册复核 0 BLOCKER + preflight 达标后由 Chief 放行。

## 1. 臂与唯一差异（计划 §7.2）

| 臂 | 输入 | 实现 |
|---|---|---|
| R0 | 单失败轨迹（包 evidence 事件列表，确定性编码） | `run_e2.py` defects=[] |
| R1 | R0 + 九维/缺陷证据（fusion 缺陷级：FAIL 维+子判据+evidence_refs） | `defects_of()` |
| R2 | R1 + 跨轨迹检索对照 | 检索库装载接线（跑批前另核） |

## 2. 归因 LLM（三臂相同，唯一差异=输入信息）

- 模型 `global.moonshotai.kimi-k3.1`（网关 127.0.0.1:8787，/v1/messages，E1 judge 同款）；`reasoning_effort=none`；`max_tokens=3072`；**k=1 单调用主口径**（预注册 §4，M86-2 决策；k=3 仅探索臂、触发条件=同案例复跑 Top-1 不稳定）。
- Prompt 版本 `m4-attr-e2-v1`（SYSTEM_PROMPT 固化于 run_e2.py：§3.1 30 类编码、§3.2 逆向追溯规则、§3.4 JSON schema）。
- 采样：网关默认（无自定义 temperature/seed 透传——与 E1 judge 同口径，如实注记；复现依赖模型版本+prompt 版本冻结）。

## 3. R1 缺陷证据源（决策与备选，如实注记）

- **dev 主池：`ev2_r3` round-3 fusion 产物**（ev2_real_results.json + ev2_inj_results.json，E1 已付产物、冻结在案、含 round-3 judge 升级缺陷）——零额外成本。
- **heldout 终检池：`ev2_final` k=3 产物**（批 3 已付产物）。
- 两池 fusion 版本差异（round-3 vs round-4 k=3）为已知限制：E2 消融问题（缺陷证据对归因的信息增益）不依赖 judge 表决机制；如 Reviewer 判定版本一致性必要，备选=dev 池重跑 k=3 评测器（+≈$3.8，预注册预算内），裁决记录在案。
- 检索库（R2）：M1/M2 Dev/Reg 历史轨迹 + gold-v1/gold-inj Good 案例；禁 Test/Holdout、禁金标归因答案、禁标注票据。

## 4. 样本与分母（预注册 §4–5）

- dev 主池 27 例（v1 Bad5+Imp5、inj Bad10+Imp7；Uncertain 6 单列敏感性）。
- heldout 终检池 14 例（Bad3+Imp11），只检验不调优。
- first_error 金标：`GOLD_FE_LABELS.json`（dev）/`GOLD_FE_HELDOUT.json`，**当前 frozen=false**——11+5 例 pending Reviewer 裁定（2:1 邻近/互异）后置 true；主分母内 check_adjacent 4+2 例以多数 ID 计、裁定可推翻（裁定为准）。

## 5. 预算与停止（预注册 §7）

- 预估 $5–18；**硬停 $20**（LEDGER 累计，跑批前闸）；单归因调用 >$0.50 停批；infra/error 停批；作废单列 VOID_NOTE。
- 记账：LEDGER.json 逐调用（model/usage/cost/latency）；网关 usage 计量异常沿用：以实测样本外推并如实注。

## 6. preflight（先行，5 例）

- 案例（确定性选取，均 consensus FE）：`pick_preflight()` = v1 Bad×2 + v1 Imp×1 + inj Bad×1 + inj Imp×1（R1 臂）。
- 验收：链路全通（包→事件索引→LLM→§3.4 契约校验→FE 比对）、单例成本实测入账、>$0.50 停批规则实测路径验证。
- 预估 ≈$0.25–0.75（5 调用 × ≈$0.05–0.15）。

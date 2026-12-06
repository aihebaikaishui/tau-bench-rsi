"""M4 P0：trace_v2 在线产出（feature-flag 默认关，env 门沿 G4 模式）。

`RETAIL_TRACE_V2_OUT` 未设时 `get_emitter()` 返回 None，零行为、零磁盘工件；
设置时 EnhancedLLMAgent 在三个挂点在线发 trace_v2 记录（追加写 jsonl）：
  - context（含 system_prompt_sha256——B4 侧此前 N/A 的缺件）
  - model_call（usage/latency 真值；缺失记 missing_reasons，不伪造）
  - tool_event（call 侧一条 / result 侧一条）
  - environment：逐 step db_sha256 轻锚（不落 db 正文）

run 级元数据从 env（RETAIL_TRACE_V2_RUN_ID 等）取，缺省占位——在线产出以
**记录级证据**为目标，run_meta/run_end 仍由 v1 路径负责（在线/离线对账只
比共有字段，见 M4_ARCH_PLAN §1.3）。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from retail_lab.trace_v2 import (
    TraceV2Recorder,
    _history_sha,
    _message_sha,
    evidence_ref,
    sha256_text,
)

#: sha256("")——干预前无原响应时的显式占位（记 missing_reasons，不伪造）
_EMPTY_SHA = sha256_text("")


def _env_meta() -> dict:
    """在线产出的 run 级元数据（env 门传入；缺省占位，不伪造）。"""
    return {
        "run_id": os.environ.get("RETAIL_TRACE_V2_RUN_ID", "online-unknown"),
        "exp_id": os.environ.get("RETAIL_TRACE_V2_EXP_ID", "online"),
        "group": os.environ.get("RETAIL_TRACE_V2_GROUP", "dry-run"),
        "mode": os.environ.get("RETAIL_TRACE_V2_MODE", "experiment"),
        "data_source": "online_v2",
    }


class OnlineTraceV2:
    """单 agent（单 (task,trial)）生命周期内的在线 v2 发射器。

    trial 上游不传给 agent 工厂——经 env RETAIL_TRACE_V2_TRIAL 注入
    （驱动侧知道），缺省 -1（在线记录的 trial 定位以 driver 台账为准）。
    """

    def __init__(self, task_id: str, out_path: str):
        meta = _env_meta()
        # M4-0 门禁：run 级文件隔离——RETAIL_TRACE_V2_OUT 指向**目录**时按
        # (run_id, task, trial) 分文件（P4 b4plus-101 append 污染的整改：
        # 两次 run 同文件 → call_id 撞键；分文件后 run_id 不同的重跑天然
        # 不互撞）。指到普通文件时保留旧单文件模式（兼容既有测试）。
        outp = Path(out_path)
        if outp.is_dir():
            outp = outp / (f"{meta['run_id']}-{task_id}-"
                           f"{int(os.environ.get('RETAIL_TRACE_V2_TRIAL', '-1'))}.jsonl")
        self.recorder = TraceV2Recorder(
            run_id=meta["run_id"], exp_id=meta["exp_id"], group=meta["group"],
            mode=meta["mode"], data_source=meta["data_source"],
            created_at="", upstream_commit="0" * 40, upstream_version="",
            task_split="", task_ids=[str(task_id)], seed=None,
            num_trials=1, max_steps=0, frozen_sha256="",
            source_run_id=meta["run_id"],
        )
        self.task_id = str(task_id)
        self.trial = int(os.environ.get("RETAIL_TRACE_V2_TRIAL", "-1"))
        self.out_path = Path(outp)
        self.step = 0
        self.ctx = None
        # M4-1 观测层修复：call_id occurrence 配对——真实模型会在错误后
        # **复用同一 call id** 重试（批 2 实证），原始 id 配对歧义导致
        # call 侧重发/result 错配。发射侧规范化：复用 id 发
        # "<cid>#<N>"（记 original_call_id），result 按 FIFO 配对最早未配
        # 对 occurrence——call/result 恒 1:1，error 语义字段不丢。
        self._call_occ: dict[str, int] = {}     # original id -> 次数
        self._pending: dict[str, list[str]] = {}  # original id -> 待配 occurrence id
        self.out_path.parent.mkdir(parents=True, exist_ok=True)

    # -- 记录即时落盘（崩溃不丢已发证据） --------------------------------
    def _emit(self, record: dict) -> None:
        with open(self.out_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    # -- 挂点 1：context（每 agent 一次） ---------------------------------
    def emit_context(self, system_messages: list, history: list) -> dict:
        system_prompt_sha = sha256_text(
            "".join(getattr(m, "content", None) or "" for m in system_messages)
        ) if system_messages else None
        self.ctx = self.recorder.context(
            task_id=self.task_id, trial=self.trial,
            context_id=f"{self.task_id}-{self.trial}-ctx",
            system_prompt_sha256=system_prompt_sha,
            history_sha256=_history_sha(
                [{"role": getattr(m, "role", None),
                  "content": getattr(m, "content", None)} for m in history],
                len(history),
            ),
        )
        self._emit(self.ctx)
        return self.ctx

    # -- 挂点 2：model_call（每次 generate） -------------------------------
    def emit_model_call(self, assistant: Any, model: str,
                        history: list, step: int | None = None,
                        policy_guard_ref: str | None = None,
                        all_call_ids: list | None = None,
                        kept_call_ids: list | None = None) -> dict:
        # M77-1：step 单源——由 agents 侧 _iv_step 传入（短路错位修复）
        if step is not None:
            self.step = int(step)
        provider, _, name = str(model).partition("/")
        usage = getattr(assistant, "usage", None)
        latency_s = getattr(assistant, "generation_time_seconds", None)
        missing: dict[str, str] = {}
        if usage is None:
            missing["usage"] = "上游消息未携带 usage（在线路径原样缺失，不伪造）"
        if latency_s is None:
            missing["latency_ms"] = (
                "上游消息未携带 generation_time_seconds（在线路径原样缺失）")
        rec = self.recorder.model_call(
            task_id=self.task_id, trial=self.trial,
            call_id=f"{self.task_id}-{self.trial}-step-{self.step}",
            actor="agent", model=name or str(model), provider=provider or "unknown",
            messages_sha256=_history_sha(
                [{"role": getattr(m, "role", None),
                  "content": getattr(m, "content", None)} for m in history],
                len(history),
            ),
            response_sha256=_message_sha({
                "role": "assistant",
                "content": getattr(assistant, "content", None),
                "tool_calls": [
                    {"id": c.id, "name": c.name, "arguments": c.arguments}
                    for c in (getattr(assistant, "tool_calls", None) or [])
                ],
            }),
            response_content_sha256=sha256_text(
                getattr(assistant, "content", None) or ""),
            usage=usage,
            cost_usd=getattr(assistant, "cost", None),
            latency_ms=int(latency_s * 1000) if latency_s is not None else None,
            context=self.ctx,
        )
        if missing:
            rec["missing_reasons"] = missing
        # 门禁②：三分关联键——模型原始输出（response_sha256）/ Policy
        # Guard 决策（policy_guard_ref + kept 差集）/ 实际执行（tool_event
        # 的 executed 标志按 kept 差集判）
        rec["policy_guard_ref"] = policy_guard_ref
        rec["all_call_ids"] = list(all_call_ids or [])
        rec["kept_call_ids"] = list(kept_call_ids or [])
        self._emit(rec)
        return rec

    # -- 挂点 3：tool_event（call 侧于 assistant 生成时） -------------------
    def _emit_call_event(self, c: Any, executed: bool = True) -> dict:
        cid = str(c.id)
        n = self._call_occ.get(cid, 0) + 1
        self._call_occ[cid] = n
        occ_id = cid if n == 1 else f"{cid}#{n}"  # 复用 id 规范化
        rec = self.recorder.tool_event(
            task_id=self.task_id, trial=self.trial,
            call_id=occ_id, tool_name=str(c.name),
            candidates=[], selected=str(c.name), arguments=c.arguments,
            evidence_refs=[self.ctx] if self.ctx else [],
        )
        rec["original_call_id"] = cid  # 模型原始 id（判据层可溯源）
        rec["executed"] = executed  # 门禁②三分关联键：落盘前写齐
        if not executed:
            rec["not_executed_reason"] = "policy_guard 拦截（kept_call_ids 差集）"
        self._pending.setdefault(cid, []).append(occ_id)
        self._emit(rec)
        return rec

    def _emit_result_event(self, m: Any) -> dict:
        cid = str(getattr(m, "id", ""))
        is_err = bool(getattr(m, "error", False))
        # FIFO 配对：result 归给该原始 id 最早未配对的 occurrence
        occ = self._pending.get(cid)
        occ_id = occ.pop(0) if occ else cid
        if occ is not None and not occ:
            del self._pending[cid]
        rec = self.recorder.tool_event(
            task_id=self.task_id, trial=self.trial,
            call_id=occ_id, tool_name="unknown",  # 在线路径无法回看 call 名
            result={"content": getattr(m, "content", None)},
            error={"is_error": is_err} if is_err else None,
        )
        rec["original_call_id"] = cid
        self._emit(rec)
        return rec

    def emit_tool_calls(self, assistant: Any, step: int | None = None,
                        kept_ids: set | None = None,
                        all_calls: list | None = None) -> list[dict]:
        """门禁②：executed 按 Policy Guard kept 差集判。遍历**裁剪前**
        all_calls 快照（post 会原地删被拦调用，assistant.tool_calls 只剩
        kept）——被拦调用也发 tool_event，executed=false。"""
        out = []
        for c in (all_calls if all_calls is not None
                  else getattr(assistant, "tool_calls", None) or []):
            executed = True if not kept_ids else str(c.id) in kept_ids
            out.append(self._emit_call_event(c, executed))
        return out

    # -- 挂点 3'：tool_event（result 侧于下一轮回包时） ---------------------
    def emit_tool_results(self, tool_messages: list) -> list[dict]:
        out = []
        for m in tool_messages:
            if getattr(m, "role", None) != "tool":
                continue
            out.append(self._emit_result_event(m))
        return out

    # -- 挂点 4：逐 step db_sha256 轻锚（不落 db 正文） ----------------------
    def emit_db_anchor(self, tools: Any,
                       step: int | None = None) -> Optional[dict]:
        from retail_lab.db_canon import db_canonical_sha256  # noqa: PLC0415

        db = getattr(getattr(tools, "db", None), "model_dump", None)
        if db is None:
            return None
        if step is not None:
            self.step = int(step)
        rec = self.recorder.environment(
            task_id=self.task_id, trial=self.trial,
            environment_id=f"step-{self.step}-{self.task_id}-{self.trial}",
            phase=f"step-{self.step}",
            db_sha256=db_canonical_sha256(db()),
        )
        self._emit(rec)
        return rec


    # -- P1：干预记录（trace_v2 correction 类） ------------------------------
    def emit_correction(self, info: dict) -> dict:
        before = info.get("before_sha256") or _EMPTY_SHA
        rec = self.recorder.correction(
            task_id=self.task_id, trial=self.trial,
            correction_id=f"{self.task_id}-{self.trial}-iv-step-{info.get('step', self.step)}",
            before_sha256=str(before),
            after_sha256=str(info.get("after_sha256") or _EMPTY_SHA),
            evidence_refs=[self.ctx] if self.ctx else [],
            reason=str(info.get("reason") or "intervention"),
            made_by=str(info.get("made_by") or "intervention_registry"),
        )
        rec["intervention_kind"] = info.get("kind")
        rec["intervention_step"] = info.get("step", self.step)
        if info.get("model_call_ref"):  # 门禁②：correction↔model_call 关联
            rec["model_call_ref"] = info["model_call_ref"]
        if info.get("before_sha256") is None:
            rec["missing_reasons"] = {
                "before_sha256": "短路无原响应可哈希（未调模型）"}
        self._emit(rec)
        return rec


def get_emitter(task_id) -> Optional[OnlineTraceV2]:
    """flag 门：RETAIL_TRACE_V2_OUT 未设 → None（零行为）。"""
    out = os.environ.get("RETAIL_TRACE_V2_OUT", "").strip()
    if not out:
        return None
    return OnlineTraceV2(str(task_id), out)

"""Coding 适配器：程序化成功标准 + 事件 ID 形态 + 任务选型支持。

- 成功标准：程序化测试（exit code+stdout 断言）或文件状态证据
  （路径→期望内容/哈希）——不依赖 LLM 判定（计划 §2.3：有程序化测试
  或文件状态证据的隔离可复现任务）；
- 事件 ID 形态：`step:<n>:<kind>`（自定义——经 M95-1 indexer 注入
  模式接入核心，核心零 ID 语义）；
- 隔离任务选型：脚本化 setup/verify 结构（TaskSpec），轨迹/证据装载
  对齐 evl.v1。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from retail_lab.evl_core.protocol import (
    EvidenceRef,
    InputBundle,
    TaskStatus,
    Verdict,
)


def coding_event_indexer(ref: str) -> Optional[int]:
    """Coding 事件引用 → 序位置（M95-1 注入模式；核心零 ID 假设）。"""
    ref = str(ref)
    if ref.startswith("step:"):
        try:
            return int(ref.split(":")[1])
        except (ValueError, IndexError):
            return None
    if ref.startswith("cmd:") or ref.startswith("file:"):
        # cmd:N:... / file:N:... 携带命令序
        try:
            return int(ref.split(":")[1])
        except (ValueError, IndexError):
            return None
    return None


@dataclass
class CodingTaskSpec:
    """隔离任务选型支持：脚本化 setup/verify 的可复现任务结构。

    - setup_script / verify_script：在任务工作目录执行的 shell 脚本；
    - verify：程序化测试口径（exit code==0 即成功）；不依赖 LLM；
    - expected_files：文件状态证据口径（路径→期望内容或 sha256 前缀）。
    """
    task_id: str
    prompt: str                      # 任务请求（发给 Agent）
    setup_script: Optional[str] = None   # 建立初始状态
    verify_script: Optional[str] = None  # 程序化测试
    expected_files: dict = field(default_factory=dict)
    workdir: Optional[str] = None    # 隔离目录（正式跑批注入）

    def run_setup(self, base: Path) -> None:
        if self.setup_script:
            r = subprocess.run(["bash", "-c", self.setup_script], cwd=base,
                               capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                raise RuntimeError(f"setup 失败: {r.stderr[-200:]}")

    def verify_success(self, base: Path) -> tuple[bool, list[str], str]:
        """程序化成功判定：exit code + 文件状态证据（零 LLM）。

        返回 (success, evidence, detail)。
        """
        evidence: list[str] = []
        if self.verify_script:
            r = subprocess.run(["bash", "-c", self.verify_script], cwd=base,
                               capture_output=True, text=True, timeout=120)
            evidence.append(f"cmd:0:verify-exit={r.returncode}")
            if r.returncode != 0:
                return False, evidence, f"verify 退出码 {r.returncode}"
        for path, expected in self.expected_files.items():
            p = base / path
            if not p.exists():
                return False, evidence + [f"file:0:{path}"], \
                    f"期望文件缺失: {path}"
            content = p.read_text(encoding="utf-8")
            if len(str(expected)) == 64 and all(
                    c in "0123456789abcdef" for c in str(expected)):
                actual = hashlib.sha256(content.encode()).hexdigest()
                evidence.append(f"file:0:{path}#sha")
                if actual != str(expected):
                    return False, evidence, f"{path} sha256 不符"
            else:
                evidence.append(f"file:0:{path}")
                if content.strip() != str(expected).strip():
                    return False, evidence, f"{path} 内容不符"
        return True, evidence, "程序化判定通过"


def coding_outcome(bundle: InputBundle,
                   task_spec: Optional[CodingTaskSpec] = None,
                   verify_base: Optional[Path] = None) -> dict:
    """Coding 结果评测（复用 evl_core.evaluate_outcome 的四指标框架）。

    有效性：程序化测试/文件状态为权威（有 spec 时）；无 spec 时回退
    bundle.official_reward（None→UNKNOWN 不臆断）。
    """
    from retail_lab.evl_core.outcome import evaluate_outcome
    if task_spec is not None and verify_base is not None:
        success, evidence, detail = task_spec.verify_success(verify_base)
        bundle.official_reward = 1.0 if success else 0.0
        bundle.extra["coding_verify_detail"] = detail
        bundle.extra["coding_verify_evidence"] = evidence
    return evaluate_outcome(bundle)


def load_coding_events(events_path: Path) -> list[dict]:
    """Coding 轨迹事件装载（evl.v1 对齐：每事件 {"step":N,"kind",...}）。

    事件形态由 Coding 适配器自定义（step:N:kind），历史轨迹只读。
    """
    out = []
    for line in Path(events_path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        out.append({"role": e.get("kind") or e.get("role") or "step",
                    "content": e.get("content") or e.get("summary") or "",
                    "tool_calls": e.get("tool_calls"),
                    "step": int(e.get("step", 0)),
                    **{k: v for k, v in e.items()
                       if k not in ("kind", "role", "content", "summary",
                                    "tool_calls", "step")}})
    return out

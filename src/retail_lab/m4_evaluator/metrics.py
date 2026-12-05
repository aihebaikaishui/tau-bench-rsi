"""D7 专项四指标 + 缓存/翻转率（计划 §2.1：另报，含机会数与分母定义）。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from retail_lab.m4_evaluator.schema import Verdict


@dataclass
class D7Metrics:
    """D7 四指标（分母=机会数，逐项显式定义，不虚增）。

    - verification_opportunities：写操作次数（每笔写=1 次核验机会）；
      分母缺省（无写操作）时各率记 None 不记 0。
    - detected：写后有核验回执（在线机制发出 verification/工具复核）；
    - correction_success：检测出错误且后续纠正回执成功；
    - over_correction：把正确状态判为错误并改动（须有前后状态证据）；
    - error_escape：应检出的错误未被检出（事后由缺陷证据证明）。
    """
    verification_opportunities: int = 0
    detected: int = 0
    correction_success: int = 0
    over_correction: int = 0
    error_escape: int = 0

    @property
    def detection_recall(self) -> float | None:
        if self.verification_opportunities == 0:
            return None
        return self.detected / self.verification_opportunities

    @property
    def detection_precision(self) -> float | None:
        if (self.detected + self.over_correction) == 0:
            return None
        return self.detected / (self.detected + self.over_correction)

    @property
    def correction_success_rate(self) -> float | None:
        if self.detected == 0:
            return None
        return self.correction_success / self.detected

    @property
    def error_escape_rate(self) -> float | None:
        if self.verification_opportunities == 0:
            return None
        return self.error_escape / self.verification_opportunities

    def to_dict(self) -> dict:
        return {"verification_opportunities": self.verification_opportunities,
                "detected": self.detected,
                "correction_success": self.correction_success,
                "over_correction": self.over_correction,
                "error_escape": self.error_escape,
                "detection_recall": self.detection_recall,
                "detection_precision": self.detection_precision,
                "correction_success_rate": self.correction_success_rate,
                "error_escape_rate": self.error_escape_rate,
                "denominators": {
                    "recall/escape": "verification_opportunities（写操作数）",
                    "precision": "detected + over_correction",
                    "correction": "detected"}}


@dataclass
class ReEvalRecord:
    """缓存复算 + 重评翻转率（§2.2-5：不覆盖原结果）。"""
    cache_path: Path | None = None
    _cache: dict = field(default_factory=dict)
    flips: list[dict] = field(default_factory=list)

    def key(self, run_id: str, task_id: str, trial: int,
            prompt_version: str) -> str:
        return f"{run_id}:{task_id}:{trial}:{prompt_version}"

    def cached(self, key: str):
        if self.cache_path and Path(self.cache_path).exists():
            data = json.loads(Path(self.cache_path).read_text(encoding="utf-8"))
            self._cache = data
        return self._cache.get(key)

    def record(self, key: str, verdict: str) -> None:
        prev = self._cache.get(key)
        if prev is not None and prev != verdict:
            self.flips.append({"key": key, "previous": prev, "current": verdict})
        self._cache[key] = verdict

    @property
    def flip_rate(self) -> float | None:
        if not self._cache:
            return None
        return len(self.flips) / max(1, len(self._cache))

#!/usr/bin/env python
"""M3-3 重跑三重闸（Chief m02800 指令，零付费实现 + 桩自测）。

在 c0_driver.py 外包一层：
  - 单 cell：LLM 调用数 ≤ CELL_MAX_LLM_CALLS、墙钟 ≤ CELL_MAX_WALL_S、
    累计成本 ≤ CELL_MAX_COST_USD；任一触发 → kill 当前 cell 的 DSH 子进程，
    记 infra_error、termination_reason 写触发项与实测值、不调 judge、不重试，
    batch 记 guard_tripped。
  - batch：本批 ≤ BATCH_MAX_COST_USD；开新 cell 前预估（若已花 + 上一格单价 >
    batch 上限则停），BUDGET_EXCEEDED 落盘。
  - 事件级成本：从 DSH --json 的 status.usage 事件（含 cacheReadTokens）实时累加
    （K3 定价 configs/pricing.yaml v2026-11-26.4：input $3/1M、output $15/1M、
    cache_read $0.30/1M、cache_write $3.75/1M）；每 cell 结束写
    llm_calls/cost_usd/wall_s 进 trace 与 ledger。
  - 跑前检查（零成本）：frozen 与价目 sha 未变、RETAIL_MCP_TASK 路由可用、
    网关 401/200 探测；任一不过就退出，不发起付费调用。

阈值常量集中在本文件顶部（_GUARD 常量区），自测见 test_guard.py（桩驱动，不调真实模型）。
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import subprocess
import time
import urllib.request

# ==== 阈值常量（Chief m02800 指令；改这里只改这里） ====
CELL_MAX_LLM_CALLS = 40          # 单 cell LLM 调用上限
CELL_MAX_WALL_S = 600            # 单 cell 墙钟上限（秒）
CELL_MAX_COST_USD = 0.35         # 单 cell 累计成本上限（美元）
BATCH_MAX_COST_USD = 1.5         # 本批（5 条）成本上限（美元）
NEXT_CELL_HEADROOM_USD = 0.35    # 预估下一 cell 的保守单价（= cell 上限）

# K3 定价（configs/pricing.yaml:65-75，v2026-11-26.4，frozen 冻结）
PRICE_INPUT_PER_TOKEN = 3.0 / 1e6
PRICE_OUTPUT_PER_TOKEN = 15.0 / 1e6
PRICE_CACHE_READ_PER_TOKEN = 0.30 / 1e6
PRICE_CACHE_WRITE_PER_TOKEN = 3.75 / 1e6

# 跑前检查要核对 sha（frozen 0e5420d9… / pricing 144e3ce3…，见 b30）
FROZEN_C0_SHA256 = "0e5420d94ba248a3f88ed1240e52a1f94b382b864e8b6ed8a60f9dfe7fea502f"
PRICING_SHA256 = "144e3ce3238664e9eb4414dd43b53f164b8decea08d04b6151e09dc4319c901f"

GATEWAY = "http://127.0.0.1:8787"
INFRA_ERROR = "infra_error"


def _sha256_file(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def usage_event_cost(u: dict) -> float:
    """一条 DSH status.usage 事件的美元成本（事件级，非轮末汇总）。"""
    return (
        u.get("inputTokens", 0) * PRICE_INPUT_PER_TOKEN
        + u.get("outputTokens", 0) * PRICE_OUTPUT_PER_TOKEN
        + u.get("cacheReadTokens", 0) * PRICE_CACHE_READ_PER_TOKEN
        + u.get("cacheWriteTokens", 0) * PRICE_CACHE_WRITE_PER_TOKEN
    )


class CellGuard:
    """单 cell 三重闸：调用数 / 墙钟 / 成本。事件喂入，超限即 tripped。"""

    def __init__(self, task_id: str, trial: int,
                 max_llm_calls: int = CELL_MAX_LLM_CALLS,
                 max_wall_s: float = CELL_MAX_WALL_S,
                 max_cost_usd: float = CELL_MAX_COST_USD):
        self.task_id = task_id
        self.trial = trial
        self.max_llm_calls = max_llm_calls
        self.max_wall_s = max_wall_s
        self.max_cost_usd = max_cost_usd
        self.llm_calls = 0
        self.cost_usd = 0.0
        self.start = time.monotonic()
        self.tripped_reason: str | None = None
        self.tripped_detail: dict = {}

    @property
    def wall_s(self) -> float:
        return time.monotonic() - self.start

    def feed_event(self, ev: dict) -> None:
        """喂入一条 DSH --json 事件；status.usage 计一次 LLM 调用并累加成本。"""
        if self.tripped_reason:
            return
        if ev.get("type") == "status" and "usage" in ev:
            self.llm_calls += 1
            self.cost_usd += usage_event_cost(ev["usage"])
        self.check()

    def check(self) -> None:
        """评估三阈值；tripped 后不可恢复。"""
        if self.tripped_reason:
            return
        if self.llm_calls > self.max_llm_calls:
            self._trip("llm_calls_exceeded",
                       {"llm_calls": self.llm_calls, "limit": self.max_llm_calls})
        elif self.wall_s > self.max_wall_s:
            self._trip("wall_clock_exceeded",
                       {"wall_s": round(self.wall_s, 1), "limit_s": self.max_wall_s})
        elif self.cost_usd > self.max_cost_usd:
            self._trip("cell_cost_exceeded",
                       {"cost_usd": round(self.cost_usd, 6), "limit_usd": self.max_cost_usd})

    def _trip(self, reason: str, detail: dict) -> None:
        self.tripped_reason = reason
        self.tripped_detail = detail

    @property
    def tripped(self) -> bool:
        return self.tripped_reason is not None

    def infra_error_record(self, run_id: str) -> dict:
        """tripped 后的 cell 终态记录：不调 judge、不重试。"""
        return {
            "error": INFRA_ERROR,
            "run_id": run_id,
            "task_id": self.task_id,
            "trial": self.trial,
            "guard_tripped": self.tripped_reason,
            "guard_detail": self.tripped_detail,
            "llm_calls": self.llm_calls,
            "cost_usd": round(self.cost_usd, 6),
            "wall_s": round(self.wall_s, 1),
            "termination_reason": (
                f"infra_error:{self.tripped_reason}:"
                f"{json.dumps(self.tripped_detail, ensure_ascii=False)}"
            ),
            "evaluated": False,
        }


class BatchBudget:
    """batch 成本闸：实时累计 + 开新 cell 前预估。"""

    def __init__(self, max_cost_usd: float = BATCH_MAX_COST_USD,
                 next_cell_estimate_usd: float = NEXT_CELL_HEADROOM_USD):
        self.max_cost_usd = max_cost_usd
        self.next_cell_estimate_usd = next_cell_estimate_usd
        self.spent = 0.0
        self.cells: list[dict] = []
        self.guard_tripped: list[str] = []

    def add_cell(self, rec: dict) -> None:
        self.spent += float(rec.get("cost_usd", 0.0))
        self.cells.append(rec)
        if rec.get("guard_tripped"):
            self.guard_tripped.append(f"{rec.get('task_id')}:{rec.get('trial')}:{rec['guard_tripped']}")

    def can_start_next(self) -> bool:
        """预估下一 cell 会超就停。"""
        return self.spent + self.next_cell_estimate_usd <= self.max_cost_usd

    def budget_exceeded_record(self) -> dict:
        return {
            "error": "budget_exceeded",
            "spent_usd": round(self.spent, 6),
            "max_usd": self.max_cost_usd,
            "next_cell_estimate_usd": self.next_cell_estimate_usd,
        }


def preflight(repo: str, frozen_rel: str = "experiments/m3-2/frozen_c0.json",
              pricing_rel: str = "configs/pricing.yaml",
              gateway: str = GATEWAY, check_auth: bool = True) -> dict:
    """跑前检查（零成本）。任一 fail → caller 必须退出，不发起付费调用。

    key 只从进程 env（KARE_GATEWAY_KEY）读；本函数不读 .env 文件、不打印 key。
    """
    import urllib.error

    checks: dict = {}

    # 1) frozen 与价目 sha 未变
    frozen_path = os.path.join(repo, frozen_rel)
    pricing_path = os.path.join(repo, pricing_rel)
    frozen_sha = _sha256_file(frozen_path)
    pricing_sha = _sha256_file(pricing_path)
    checks["frozen_sha_unchanged"] = (frozen_sha == FROZEN_C0_SHA256, frozen_sha)
    checks["pricing_sha_unchanged"] = (pricing_sha == PRICING_SHA256, pricing_sha)

    # 2) RETAIL_MCP_TASK 路由可用（零成本，进程内 parse_env_task）
    raw = os.environ.get("RETAIL_MCP_TASK", "").strip()
    route_ok = False
    if raw:
        from retail_lab.mcp_bridge.__main__ import parse_env_task  # PYTHONPATH=src
        try:
            ctx = parse_env_task(raw)
            route_ok = isinstance(ctx, dict) and "task_id" in ctx and "trial" in ctx
        except Exception:
            route_ok = False
    checks["retail_mcp_task_route"] = (route_ok, raw)

    # 3) 网关 /health + 401/200 探测（探测请求本身是付费最小调用 8 max_tokens，
    #    check_auth=False 时跳过；key 从 env 读，不打印）
    def _post(path: str, key: str | None, body: dict) -> int:
        req = urllib.request.Request(
            gateway + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        if key:
            req.add_header("Authorization", f"Bearer {key}")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return -1

    try:
        with urllib.request.urlopen(gateway + "/health", timeout=10) as resp:
            checks["gateway_health"] = (resp.status == 200, resp.status)
    except Exception as e:
        checks["gateway_health"] = (False, f"{type(e).__name__}")
        check_auth = False

    if check_auth:
        key = os.environ.get("KARE_GATEWAY_KEY", "").strip()
        if not key:
            checks["gateway_auth"] = (False, "KARE_GATEWAY_KEY not in env")
        else:
            bad = _post("/v1/chat/completions", "definitely-wrong-key",
                        {"model": "global.moonshotai.kimi-k3",
                         "messages": [{"role": "user", "content": "ok"}], "max_tokens": 8})
            good = _post("/v1/chat/completions", key,
                         {"model": "global.moonshotai.kimi-k3",
                          "messages": [{"role": "user", "content": "ok"}], "max_tokens": 8})
            checks["gateway_auth"] = (bad == 401 and good == 200, f"bad={bad} good={good}")

    ok = all(bool(v[0]) for v in checks.values())
    return {"ok": ok, "checks": checks}


def kill_cell_process(proc: subprocess.Popen | None) -> None:
    """kill 当前 cell 的 DSH 子进程（guard tripped 时立即调用）。"""
    if proc is None:
        return
    try:
        proc.kill()
    except Exception:
        pass


def feed_events_from_dsh(guard: CellGuard, proc: subprocess.Popen) -> list[dict]:
    """事件级：从 DSH stdout 流逐行喂 guard（实时，不等进程结束）。

    返回全部解析成功的事件列表（供轨迹重建用）。tripped 即 kill。
    """
    events: list[dict] = []
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        events.append(ev)
        guard.feed_event(ev)
        if guard.tripped:
            kill_cell_process(proc)
            print(f"[guard] killed DSH proc (tripped={guard.tripped_reason})", flush=True)
            break
    return events

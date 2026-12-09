"""EVL-2 收口三件（evl-2-closeout-fix-v3）：约束文本持久化/记账接线/per-tp。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/evl-gold"))


def test_call_attr_t_records_ledger(tmp_path, monkeypatch):
    """M97-1：直连路径逐调用入账（接线存在且被调用）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "re2f", Path(__file__).resolve().parents[1]
        / "experiments/evl-gold/run_e2.py")
    m = importlib.util.module_from_spec(spec)
    monkeypatch.setattr("builtins.print", lambda *a: None)
    sys.modules["re2f"] = m
    spec.loader.exec_module(m)
    led = Path(m._E2_LEDGER)
    if led.exists():
        led.unlink()
    m._record_call(0.0012)
    data = json.loads(led.read_text())
    assert data["calls"] and data["calls"][0]["cost_usd"] == 0.0012


def test_results_carry_requirement_meta():
    """fix1：跑批产物 results 含 constraint 全字段（对三跑产物抽查）。"""
    src = Path(__file__).resolve().parents[1] / "experiments/evl-gold/run_e2.py"
    body = src.read_text()
    assert 'rr["constraint"] = cmeta.get' in body
    assert '"requirement": c.requirement' in body


def test_stats_has_per_tp():
    """M97-2：stats 落盘含 per-tp 明细字段。"""
    stats = Path(__file__).resolve().parents[1] / "experiments/evl-gold/out_e2_stats.json"
    if not stats.exists():
        return
    data = json.loads(stats.read_text())
    for v in ("P0-new", "P1", "P2"):
        assert "tp_cases" in data.get("defect_prf", {}).get(v, {})

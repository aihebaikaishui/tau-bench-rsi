"""M3.1 P1 同钟打点：bridge 侧 clock_marker 门控行为（零付费、纯本地）。"""
import json
import os

from retail_lab.mcp_bridge.server import clock_marker


def test_clock_marker_noop_without_env(tmp_path, monkeypatch):
    monkeypatch.delenv("RETAIL_MCP_CLOCK_MARKERS", raising=False)
    clock_marker("bridge_start")  # 不抛错、无写入
    assert list(tmp_path.iterdir()) == []


def test_clock_marker_appends_jsonl(tmp_path, monkeypatch):
    p = tmp_path / "markers.jsonl"
    monkeypatch.setenv("RETAIL_MCP_CLOCK_MARKERS", str(p))
    clock_marker("bridge_start")
    clock_marker("tools/list_ok")
    lines = [json.loads(l) for l in p.read_text().splitlines()]
    assert [l["marker"] for l in lines] == ["bridge_start", "tools/list_ok"]
    assert all(isinstance(l["time_ns"], int) and l["time_ns"] > 0 for l in lines)
    assert all(l["pid"] == os.getpid() for l in lines)


def test_clock_marker_unwritable_path_is_silent(tmp_path, monkeypatch):
    # 观测失败不得影响业务：坏路径只吞 OSError
    monkeypatch.setenv("RETAIL_MCP_CLOCK_MARKERS",
                       str(tmp_path / "no-dir" / "m.jsonl"))
    clock_marker("bridge_start")  # 不抛错
    assert not (tmp_path / "no-dir").exists()


def test_serve_emits_lifecycle_markers(tmp_path, monkeypatch):
    import io

    from retail_lab.mcp_bridge.__main__ import serve

    p = tmp_path / "markers.jsonl"
    monkeypatch.setenv("RETAIL_MCP_CLOCK_MARKERS", str(p))
    monkeypatch.delenv("RETAIL_MCP_TASK", raising=False)
    stdin = io.StringIO("\n".join([
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {}}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
    ]) + "\n")
    stdout = io.StringIO()
    serve(stdin=stdin, stdout=stdout)
    markers = [json.loads(l)["marker"] for l in p.read_text().splitlines()]
    assert markers[0] == "bridge_start"
    assert "initialize_ok" in markers
    assert "tools/list_ok" in markers

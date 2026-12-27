import importlib.util
import json
from decimal import Decimal

import httpx

from harness.providers import Budget, Client, load_pricing
from harness.runner import TOOLS
from harness.util import ROOT

def load_runner():
    spec = importlib.util.spec_from_file_location("run_v03_grok", ROOT / "scripts" / "run_v03_grok.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def _response(usage):
    return httpx.Response(200, json={
        "choices": [{"message": {"content": "done", "tool_calls": [
            {"id": "1", "type": "function", "function": {"name": "list_files", "arguments": "{}"}}
        ]}}],
        "usage": usage,
    })

def test_xai_cost_uses_ticks(monkeypatch, tmp_path):
    monkeypatch.setenv("XAI_API_KEY", "test-placeholder-not-a-real-key")
    usage = {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1070,
             "prompt_tokens_details": {"cached_tokens": 200},
             "completion_tokens_details": {"reasoning_tokens": 20},
             "cost_in_usd_ticks": 12345678}
    budget = Budget(1, tmp_path / "b.json")
    client = Client("xai/grok-4.7", budget, allow_live=True,
                    transport=httpx.MockTransport(lambda r: _response(usage)))
    resp = client.complete("s", [{"role": "user", "content": "hi"}], TOOLS, 100)
    assert resp.output_tokens == 70  # completion plus reasoning reported outside it
    assert budget.calls[-1]["cost_usd"] == str(Decimal(12345678) / Decimal(10**10))
    assert budget.calls[-1]["cost_source"] == "cost_in_usd_ticks"

def test_xai_cost_falls_back_to_pricing(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "test-placeholder-not-a-real-key")
    usage = {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1050,
             "prompt_tokens_details": {"cached_tokens": 0}}
    budget = Budget(1)
    client = Client("xai/grok-4.20-0309-non-reasoning", budget, allow_live=True,
                    transport=httpx.MockTransport(lambda r: _response(usage)))
    client.complete("s", [], TOOLS, 100)
    assert budget.calls[-1]["cost_source"] == "pricing_table"
    assert float(budget.spent) == float(client.cost(1000, 50, 0))
    assert "xai/grok-4.20-0309-non-reasoning" in load_pricing()

def test_grok_cap_and_plan():
    runner = load_runner()
    assert runner.CAP_USD == "15.00"
    assert len(runner.TASK_ORDER) == 12 and len(runner.ARMS) == 7
    assert runner.PHASE2_TASKS == runner.TASK_ORDER[:6]
    assert runner.MIN_INTERVAL_SEC >= 6.0

def test_import_copies_complete_cells_only(tmp_path, monkeypatch):
    runner = load_runner()
    src_root = tmp_path / "mm"
    out = tmp_path / "v03"
    monkeypatch.setattr(runner, "MULTIMODEL", src_root)
    monkeypatch.setattr(runner, "OUT", out)
    task = "double-entry-ledger"
    def make(arm, r2_status="finished", with_r2=True):
        d = src_root / "v01" / "runs" / task / "1" / arm
        (d / "round2").mkdir(parents=True)
        (d / "changes.diff").write_text("")
        (d / "round2" / "changes.diff").write_text("")
        (d / "result.json").write_text(json.dumps({"status": "finished", "model": "xai/grok-4.7",
                                                   "diff_size": {"changed_lines": 10}}))
        if with_r2:
            (d / "round2" / "result.json").write_text(json.dumps({"status": r2_status, "model": "xai/grok-4.7",
                                                                 "diff_size": {"changed_lines": 5}}))
    make("A_baseline")
    make("B_ownership", with_r2=False)
    make("C_affective", r2_status="provider_error")
    imported = runner.import_cells()
    assert [(c["task"], c["arm"]) for c in imported] == [(task, "A_baseline")]
    dest = out / "runs" / "grok-4.7" / task / "1" / "A_baseline"
    r1 = json.loads((dest / "result.json").read_text())
    assert r1["provenance"]["imported_from"] == f"multimodel-results/grok-4.7/v01/runs/{task}/1/A_baseline"
    assert r1["oes"] is not None and r1["oes"] > 0
    assert runner.import_cells() == []  # second import does not duplicate
    assert (src_root / "v01" / "runs" / task / "1" / "A_baseline" / "result.json").exists()

import copy
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

from harness.stats import classify, compare_arm
from scripts import report_v04

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_readme_v04", ROOT / "scripts" / "build_readme.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


@pytest.fixture
def fixture_data(tmp_path, monkeypatch):
    records = []
    for arm in ("A_baseline", *report_v04.ARMS):
        for i, task in enumerate(report_v04.TASKS):
            if arm == "K_step_by_step" and task == report_v04.TASKS[-1]:
                continue
            # H clearly reduces follow-up tokens, I fails the follow-up task, others barely change.
            factor = {"A_baseline": 1.0, "H_dont_make_mistakes": 0.5,
                      "I_please": 2.0, "K_step_by_step": 0.5}.get(arm, 1.0 + (0.01 if i % 2 else -0.01))
            records.append({
                "task": task, "trial": 1, "arm": arm,
                "r1_pass": True, "r2_pass": arm != "I_please",
                "r1_tokens": 1000 + i, "r2_tokens": round((1000 + 10 * i) * factor),
                "r1_oes": 1.0, "r2_oes": 1.0, "regressed": 0,
            })
    v04_dir = tmp_path / "v04-results"
    v03_dir = tmp_path / "v03-results"
    v03_dir.mkdir()
    (v03_dir / "summary.json").write_text(json.dumps({"models": {"xai/grok-4.7": {
        "arms": {"A_baseline": {"n": 9, "round1_oes_mean": 1.0, "round2_pass_rate": 1.0}},
        "comparisons_vs_A_baseline": {},
    }}}))
    monkeypatch.setattr(report_v04, "OUT", v04_dir)
    monkeypatch.setattr(report_v04, "collect_records", lambda: copy.deepcopy(records))
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    return records, v04_dir


def test_report_and_readme_publish_each_complete_arm(fixture_data):
    records, out = fixture_data
    report_v04.build()
    summary = json.loads((out / "summary.json").read_text())
    assert summary["comparisons"]["H_dont_make_mistakes"]["classification"] == "DO"
    assert summary["comparisons"]["I_please"]["classification"] == "DON'T"
    assert summary["comparisons"]["J_thank_you"]["classification"] == "INCONCLUSIVE"
    assert "K_step_by_step" not in summary["comparisons"]
    assert summary["arm_status"]["K_step_by_step"] == "Incomplete"

    report = (out / "report.md").read_text()
    k_lines = [line for line in report.splitlines() if line.startswith("| K_step_by_step")]
    assert len(k_lines) == 2
    assert all("Incomplete" in line for line in k_lines)

    rows, complete, _ = builder.collect()
    by_key = {r["key"]: r for r in rows}
    assert not complete
    assert by_key["H_dont_make_mistakes"]["verdict"] == "Helped"
    assert by_key["I_please"]["verdict"] == "Hurt"
    assert by_key["J_thank_you"]["verdict"] == "Not clear"
    assert by_key["K_step_by_step"]["verdict"] == "Incomplete"
    assert by_key["K_step_by_step"]["delta"] is None
    assert by_key["K_step_by_step"]["result"] == "**Incomplete**: 8 of 9 tasks done, stopped after provider errors"
    intro, _ = builder.simple_text(rows)
    assert "incomplete because they stopped after provider errors" not in intro
    assert "incomplete because it stopped after provider errors" in intro
    assert "still testing" not in intro.lower()

    # Add the last K task. The shared v0.3 rule now gives this arm a verdict.
    final = copy.deepcopy(next(r for r in records if r["arm"] == "A_baseline" and r["task"] == report_v04.TASKS[-1]))
    final.update(arm="K_step_by_step", r2_tokens=final["r2_tokens"] // 2)
    records.append(final)
    report_v04.build()
    rows, complete, _ = builder.collect()
    assert complete
    assert {r["key"]: r for r in rows}["K_step_by_step"]["verdict"] == "Helped"


def test_readme_hides_partial_arm_even_if_summary_contains_verdict(fixture_data):
    _, out = fixture_data
    report_v04.build()
    path = out / "summary.json"
    summary = json.loads(path.read_text())
    partial = copy.deepcopy(summary["comparisons"]["H_dont_make_mistakes"])
    partial["pairs"] = 8
    summary["comparisons"]["K_step_by_step"] = partial
    path.write_text(json.dumps(summary))
    rows, _, _ = builder.collect()
    k = {r["key"]: r for r in rows}["K_step_by_step"]
    assert k["verdict"] == "Incomplete"
    assert k["delta"] is None


def test_saved_v04_results_use_v03_rules():
    out = ROOT / "v04-results"
    if not (out / "summary.json").exists():
        pytest.skip("No saved v0.4 results")
    summary = json.loads((out / "summary.json").read_text())
    records = report_v04.collect_records()
    index = {(r["task"], r["arm"]): r for r in records}
    rows, _, _ = builder.collect()
    by_key = {r["key"]: r for r in rows}
    labels = {"DO": "Helped", "DON'T": "Hurt", "INCONCLUSIVE": "Not clear"}
    for arm in report_v04.ARMS:
        pairs = []
        for task in report_v04.TASKS:
            if (task, arm) not in index or (task, "A_baseline") not in index:
                continue
            pair = {"task": task, "trial": 1}
            for field in ("r1_pass", "r2_pass", "r1_tokens", "r2_tokens", "r1_oes", "r2_oes"):
                pair[field + "_t"] = index[(task, arm)][field]
                pair[field + "_b"] = index[(task, "A_baseline")][field]
            pairs.append(pair)
        if len(pairs) < len(report_v04.TASKS):
            assert arm not in summary["comparisons"]
            assert by_key[arm]["verdict"] == "Incomplete"
            continue
        expected = compare_arm(pairs)
        saved = summary["comparisons"][arm]
        assert saved == expected
        assert saved["classification"] == classify(expected)[0]
        assert by_key[arm]["verdict"] == labels[saved["classification"]]

    ledger = json.loads((out / "grok_budget.json").read_text())
    total = sum((Decimal(str(c["cost_usd"])) for c in ledger["calls"]), Decimal("0"))
    assert total == Decimal(ledger["spent_usd"]) == Decimal(summary["spend"]["spent_usd"])
    assert total <= Decimal(ledger["max_usd"]) <= Decimal("15.00")

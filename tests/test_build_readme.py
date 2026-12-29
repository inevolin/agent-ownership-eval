"""Checks for scripts/build_readme.py (README scorecard generated from results)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_readme", ROOT / "scripts" / "build_readme.py")
build_readme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_readme)


def test_scorecard_matches_readme():
    rows, _, _ = build_readme.collect()
    text = (ROOT / "README.md").read_text()
    a = text.index(build_readme.START)
    b = text.index(build_readme.END) + len(build_readme.END)
    assert text[a:b] == build_readme.scorecard(rows)


def test_v03_verdicts():
    rows, _, _ = build_readme.collect()
    verdict = {r["key"]: r["verdict"] for r in rows}
    assert verdict["F_minimal_diff"] == "Helped"
    assert verdict["E_defensive"] == "Hurt"
    for key in ("B_ownership", "C_affective", "D_combined", "G_emphatic_allcaps"):
        assert verdict[key] == "No difference"


def test_partial_v04_is_not_published():
    rows, _, _ = build_readme.collect()
    summary = build_readme.load("v04-results/summary.json") or {}
    comparisons = summary.get("comparisons", summary.get("comparisons_vs_A_baseline", {}))
    for r in rows:
        key = r["key"]
        if key in build_readme.V04_ARMS and comparisons.get(key, {}).get("pairs", 0) != build_readme.V04_TASKS:
            assert r["verdict"] in ("Testing now", "Not tested yet")
            assert r["delta"] is None


def test_readme_style_rules():
    text = (ROOT / "README.md").read_text()
    assert text.startswith("# AI Coding Agent Prompts: Tested DOs and DON'Ts\n")
    assert "\u2014" not in text
    assert "$" not in text


def test_generated_summary_and_advice_are_current():
    rows, _, _ = build_readme.collect()
    assert build_readme.update_readme(build_readme.scorecard(rows), check=True, rows=rows)
    text = (ROOT / "README.md").read_text()
    summary, advice = build_readme.simple_text(rows)
    assert summary in text
    assert advice in text

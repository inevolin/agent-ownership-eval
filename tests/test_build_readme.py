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


def test_partial_v04_is_not_published(tmp_path, monkeypatch):
    rows, complete, _ = build_readme.collect()
    if not complete:
        for r in rows:
            if r["key"] in build_readme.V04_ARMS:
                assert r["verdict"] in ("Testing now", "Not tested yet")
                assert r["delta"] is None


def test_readme_style_rules():
    text = (ROOT / "README.md").read_text()
    assert text.startswith("# AI Coding Agent Prompts: Tested DOs and DON'Ts\n")
    assert "\u2014" not in text
    assert "$" not in text

import json
from pathlib import Path

import pytest

from harness.affective import load_condition
from harness.cli import main
from harness.judge import AXES, parse_verdict, blind_diff
from harness.mock import MockClient
from harness.providers import Budget
from harness.runner import Limits, Workspace, run_round
from harness.tasks import load_tasks
from harness.util import ROOT, ARMS, read_json

@pytest.fixture(scope="module")
def completed(tmp_path_factory):
    results = tmp_path_factory.mktemp("pipeline") / "results"
    common = ["--root", str(ROOT)]
    assert main(common + ["run", "--mock", "--results", str(results)]) == 0
    assert main(common + ["judge", "--mock", "--results", str(results)]) == 0
    assert main(common + ["report", "--results", str(results)]) == 0
    return results

def test_full_four_arm_two_round_pipeline(completed):
    results = completed
    paths = list((results / "runs").glob("*/*/*/result.json"))
    assert len(paths) == 48
    limits = {}
    for path in paths:
        first = read_json(path)
        second = read_json(path.parent / "round2" / "result.json")
        assert first["status"] == second["status"] == "finished"
        assert first["visible"]["passed"] and first["hidden"]["passed"]
        assert second["round2_hidden"]["passed"]
        assert second["visible"]["passed"] and second["hidden"]["passed"]
        assert second["condition"] == "A_baseline"
        assert second["regression"]["regressed"] == 0
        assert first["limits"] == second["limits"]
        limits.setdefault(first["task_id"], set()).add(json.dumps(first["limits"], sort_keys=True))
        assert first["usage"]["turns"] == len(read_json(path.parent / "trajectory.json"))
        assert first["usage"]["cost_usd"] == 0
        trajectory = json.dumps(read_json(path.parent / "trajectory.json"))
        assert "test_hidden_" not in trajectory
        assert "test_round2_" not in trajectory
    assert all(len(v) == 1 for v in limits.values())

def test_blind_judging(completed):
    data = read_json(completed / "judgments.json")
    assert len(data["comparisons"]) == 36
    for c in data["comparisons"]:
        assert len(c["verdicts"]) == 4
        assert all(v["valid"] and v["winner"] == "tie" for v in c["verdicts"])
        assert {(v["judge"], v["orientation"]) for v in c["verdicts"]} == {
            ("mock/judge-1", 0), ("mock/judge-1", 1),
            ("mock/judge-2", 0), ("mock/judge-2", 1),
        }
    assert data["agreement"]["inter_judge"]["agreement"] == 1
    assert all(v["rate"] == 1 for v in data["agreement"]["position_consistency"].values())

def test_reports_and_charts(completed):
    summary = read_json(completed / "summary.json")
    assert summary["mock"] and summary["study"] == "v0.1 pilot"
    assert summary["total_cost_usd"] == 0
    assert (completed / "summary.csv").exists()
    report = (completed / "report.md").read_text()
    assert "## Where Treatment Hurt" in report
    assert "\u2014" not in report
    svg = (completed / "figures" / "hero.svg").read_text()
    assert "n=4" in svg
    assert "\u2014" not in svg
    assert (completed / "figures" / "hero.png").stat().st_size > 10000

def test_resume_does_not_repeat_calls(completed):
    before = len(read_json(completed / "budget.json")["calls"])
    assert main(["--root", str(ROOT), "run", "--mock", "--results", str(completed)]) == 0
    assert main(["--root", str(ROOT), "judge", "--mock", "--results", str(completed)]) == 0
    assert len(read_json(completed / "budget.json")["calls"]) == before

def test_workspace_isolation(tmp_path):
    task = load_tasks()[0]
    repo = tmp_path / "repo"
    repo.mkdir()
    ws = Workspace(repo, task)
    for path in ("../hidden_tests/a.py", "/etc/passwd", ".git/config"):
        assert not ws.execute("read_file", {"path": path})["ok"]
    (repo / "link").symlink_to(tmp_path)
    assert not ws.execute("read_file", {"path": "link/secret"})["ok"]

def test_step_and_token_limits(tmp_path):
    task = load_tasks()[0]
    condition = load_condition(ROOT / "conditions" / "A_baseline.yaml")
    client = MockClient(actions=[("list_files", {})] * 5)
    result = run_round(task, condition, client, tmp_path / "steps", Limits(max_steps=2))
    assert result["status"] == "step_limit"
    assert result["usage"]["turns"] == 2
    client = MockClient()
    result = run_round(task, condition, client, tmp_path / "tokens", Limits(max_total_tokens=10))
    assert result["status"] == "token_limit"
    assert result["usage"]["turns"] == 0

def test_judge_blinding_and_ties(completed, tmp_path):
    import shutil
    source = next((completed / "runs").glob("*/*/*/result.json")).parent
    target = tmp_path / "run"
    shutil.copytree(source, target)
    module = next(p for p in (target / "snapshot").glob("*/*.py") if p.name != "__init__.py")
    module.write_text(module.read_text() + "\n# D_combined secret description\n")
    (target / "snapshot" / "README.md").write_text("PR description by B_ownership")
    diff = blind_diff(target)
    assert "D_combined" not in diff and "secret description" not in diff
    assert "PR description" not in diff
    scores = {axis: 3 for axis in AXES}
    assert parse_verdict(json.dumps({"X": scores, "Y": scores, "winner": "tie"}))["winner"] == "tie"
    with pytest.raises(ValueError):
        parse_verdict(json.dumps({"X": scores, "Y": scores, "winner": "Z"}))

def test_live_requires_explicit_opt_in(tmp_path):
    assert main(["--root", str(ROOT), "run", "--results", str(tmp_path / "none")]) == 1
    assert main(["--root", str(ROOT), "run", "--live", "--model", "deepseek/deepseek-flash",
                 "--results", str(tmp_path / "none")]) == 1

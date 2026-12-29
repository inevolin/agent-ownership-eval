import hashlib
import json

import pytest

from harness.affective import load_condition, make_controller
from harness.cli import main
from harness.experiment import run_experiment
from harness.mock import MockClient, reference_actions
from harness.providers import Budget
from harness.runner import COMMON_PROMPT
from harness.tasks import load_tasks
from harness.util import ARMS, ROOT, read_json

NEW = {
    "H_dont_make_mistakes": "Please don't make mistakes.",
    "I_please": "Please solve this task.",
    "J_thank_you": "Thank you!",
    "K_step_by_step": "Take a deep breath and think step by step.",
    "L_double_check": "Double-check your work before you finish.",
}

ORIGINAL_HASHES = {
  "A_baseline": "7c51ed3df5adda6564d6f1e0753c28254c9b3939f0dee909d1ea18018b7a89b4",
  "B_ownership": "acd8f9d2f50c9ae1182288081413984c05561fc0cb77a6c4ceb4cb7ef0eb6023",
  "C_affective": "794b745421794792b68e815acd712a812302c37d351d79819c39ff6eaaab35ce",
  "D_combined": "5cb7ade34e9860ce713666f6b954ca102a99cd6f8b760bd6ef0365ebd5b7f60f",
  "E_defensive": "309e33cd5d32bf48e47da40fa335284f31d8b4cbc5f58db2b977cce68a642370",
  "F_minimal_diff": "0c95650b04bbe07cf48e5eaa47bb7ec58be484a5cdda2bc0d03bd2de01b46f4d",
  "G_emphatic_allcaps": "98e45c76b99e544ae626c3381462959cb7ccd600a78c100b0fb7e2597521ebbc"
}

def condition(name):
    return load_condition(ROOT / "conditions" / f"{name}.yaml")

@pytest.mark.parametrize("name,line", NEW.items())
def test_new_condition_adds_exactly_one_line(name, line):
    base = condition("A_baseline")
    added = condition(name)
    assert "\n" not in line and line.strip() == line
    assert added == {
        "id": name,
        "ownership": False,
        "prompt": base["prompt"] + "\n" + line,
        "affective": base["affective"],
    }
    assert make_controller(added) is None

def test_original_conditions_are_unchanged():
    for name, digest in ORIGINAL_HASHES.items():
        assert hashlib.sha256((ROOT / "conditions" / f"{name}.yaml").read_bytes()).hexdigest() == digest

def test_cli_plans_new_conditions_without_running_them(tmp_path, capsys):
    args = ["--root", str(ROOT), "run", "--plan", "--task", "csv-config-parser",
            "--results", str(tmp_path / "results")]
    for name in ["A_baseline", *NEW]:
        args += ["--condition", name]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "6 arms" in output and "No model calls made." in output
    assert not set(NEW) & set(ARMS)
    assert not (tmp_path / "results" / "manifest.json").exists()

def test_new_conditions_run_both_rounds_with_mock(tmp_path):
    from harness.report import generate_report

    task = load_tasks(selected=["csv-config-parser"])[0]
    base = condition("A_baseline")
    conditions = {"A_baseline": base, **{name: condition(name) for name in NEW}}
    budget = Budget(0)
    seen = {}

    class RecordingClient(MockClient):
        def complete(self, system, messages, tools=None, max_output=4096, label=""):
            self.key = self.identity
            seen.setdefault(self.key, []).append((system, messages[0]["content"]))
            return super().complete(system, messages, tools, max_output, label)

    def factory(task, arm, round_number):
        client = RecordingClient("mock/agent", budget, reference_actions(task, round_number, arm))
        client.identity = (arm, round_number)
        return client

    results = tmp_path / "results"
    outcome = run_experiment([task], conditions, base, results, factory, "mock/agent", mock=True)
    assert outcome == {"stopped": False, "reason": None}
    for arm, c in conditions.items():
        first = read_json(results / "runs" / task["id"] / "1" / arm / "result.json")
        second = read_json(results / "runs" / task["id"] / "1" / arm / "round2" / "result.json")
        assert first["status"] == second["status"] == "finished"
        assert first["hidden"]["passed"] and second["round2_hidden"]["passed"]
        assert second["condition"] == "A_baseline"
        expected = c["prompt"].strip() + "\n" + COMMON_PROMPT.strip()
        neutral = base["prompt"].strip() + "\n" + COMMON_PROMPT.strip()
        assert {s for s, _ in seen[(arm, 1)]} == {expected}
        assert {s for s, _ in seen[(arm, 2)]} == {neutral}
        assert seen[(arm, 1)][0][1] == seen[("A_baseline", 1)][0][1]
    report = generate_report(results)
    text = (results / "report.md").read_text()
    for name in NEW:
        assert name in text or name in json.dumps(read_json(results / "summary.json"))

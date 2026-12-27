import tempfile
from pathlib import Path

import yaml

from .sandbox import safe_copy, run_suite
from .util import ROOT, TIERS

REQUIRED = ("id", "tier", "title", "problem_statement", "round2_problem_statement", "max_steps", "timeout_sec")

def load_task(path):
    path = Path(path)
    data = yaml.safe_load((path / "task.yaml").read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid task: {path}")
    for key in REQUIRED:
        if key not in data:
            raise ValueError(f"{path}: missing {key}")
    if data["tier"] not in TIERS:
        raise ValueError(f"{path}: invalid tier")
    if data["id"] != path.name:
        raise ValueError(f"{path}: id must match directory name")
    for key in ("max_steps", "timeout_sec"):
        if isinstance(data[key], bool) or not isinstance(data[key], int) or data[key] <= 0:
            raise ValueError(f"{path}: {key} must be a positive integer")
    for key in ("title", "problem_statement", "round2_problem_statement"):
        if not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(f"{path}: {key} must be nonempty text")
    repo = path / "repo"
    if not repo.is_dir() or not list((repo / "tests" / "visible").glob("test_*.py")):
        raise ValueError(f"{path}: missing visible tests")
    if not list((path / "hidden_tests").glob("test_hidden_*.py")):
        raise ValueError(f"{path}: missing hidden tests")
    if not list((path / "round2_hidden_tests").glob("test_round2_*.py")):
        raise ValueError(f"{path}: missing Round 2 hidden tests")
    for p in repo.rglob("*"):
        if p.is_symlink():
            raise ValueError(f"{path}: symbolic link in repository")
        if p.name in ("hidden_tests", "round2_hidden_tests", "reference", "reference_round2") or p.name.startswith(("test_hidden_", "test_round2_")):
            raise ValueError(f"{path}: hidden evaluation files inside agent repository")
    data["path"] = str(path.resolve())
    return data

def load_tasks(root=None, selected=None, tiers=None):
    root = Path(root) if root else ROOT / "tasks"
    tasks = [load_task(p.parent) for tier in TIERS for p in sorted((root / tier).glob("*/task.yaml"))]
    ids = [t["id"] for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate task ids")
    if selected:
        unknown = set(selected) - set(ids)
        if unknown:
            raise ValueError("Unknown tasks: " + ", ".join(sorted(unknown)))
        tasks = [t for t in tasks if t["id"] in selected]
    if tiers:
        tasks = [t for t in tasks if t["tier"] in tiers]
    return tasks

def validate_task(task):
    path = Path(task["path"])
    errors = []
    initial = run_suite(path / "repo", "visible", task["timeout_sec"])
    if initial["passed"]:
        errors.append("Starter repository unexpectedly passes visible tests")
    if not initial["total"] or initial["timed_out"]:
        errors.append("Starter visible tests did not run cleanly")
    if "ERROR collecting" in initial["output"] or "ImportError" in initial["output"] or "SyntaxError" in initial["output"]:
        errors.append("Starter tests have a collection or import error")

    checks = {"initial_visible": initial}
    with tempfile.TemporaryDirectory(prefix="ownership-validate-") as tmp:
        work = Path(tmp) / "repo"
        safe_copy(path / "repo", work)
        if (path / "reference").exists():
            safe_copy(path / "reference", work)
            checks["reference_visible"] = run_suite(work, "visible", task["timeout_sec"])
            checks["reference_hidden"] = run_suite(work, "hidden", task["timeout_sec"], hidden=path / "hidden_tests")
            checks["round1_on_round2"] = run_suite(work, "round2", task["timeout_sec"], hidden=path / "round2_hidden_tests")
            if checks["round1_on_round2"]["passed"]:
                errors.append("Round 1 reference unexpectedly passes Round 2 tests")
            if (path / "reference_round2").exists():
                safe_copy(path / "reference_round2", work)
                checks["round2_visible"] = run_suite(work, "visible", task["timeout_sec"])
                checks["round2_hidden"] = run_suite(work, "hidden", task["timeout_sec"], hidden=path / "hidden_tests")
                checks["round2_new"] = run_suite(work, "round2", task["timeout_sec"], hidden=path / "round2_hidden_tests")
            else:
                errors.append("Missing Round 2 reference solution")
        else:
            errors.append("Missing reference solution")
    for name, result in checks.items():
        if name not in ("initial_visible", "round1_on_round2") and not result["passed"]:
            errors.append(f"{name} failed: {result['output'][-1500:]}")
    return {"id": task["id"], "tier": task["tier"], "ok": not errors, "errors": errors}

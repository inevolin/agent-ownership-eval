from collections import Counter
from pathlib import Path

import pytest

from harness.tasks import load_tasks, validate_task

TASKS = load_tasks()

def test_task_manifest():
    assert len(TASKS) == 18
    assert Counter(t["tier"] for t in TASKS) == {"easy": 4, "medium": 4, "hard": 4, "brutal": 6}
    assert len({t["id"] for t in TASKS}) == 18

@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_task_validity(task):
    path = Path(task["path"])
    repo = path / "repo"
    modules = [p for p in repo.glob("*/*.py") if p.name != "__init__.py" and p.parent.name != "tests"]
    assert len(modules) >= 2
    assert task["round2_problem_statement"] not in "\n".join(
        p.read_text() for p in repo.rglob("*") if p.is_file()
    )
    check = validate_task(task)
    assert check["ok"], "\n".join(check["errors"])

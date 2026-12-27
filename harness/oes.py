"""Over-Engineering Score (OES).

OES = lines changed by the agent / lines changed by the task's reference solution.
Lines changed = added lines + removed lines, the same count as diff_size in anti_cheat.

Round 1 compares the starter repository with the Round 1 reference solution.
Round 2 compares the Round 1 reference solution with the Round 2 reference solution.
"""
from pathlib import Path

from .anti_cheat import snapshot, diff_size

def overlay(base, extra):
    merged = dict(base)
    merged.update(extra)
    return merged

def reference_changed_lines(task_path):
    task_path = Path(task_path)
    starter = snapshot(task_path / "repo")
    ref1 = overlay(starter, snapshot(task_path / "reference"))
    ref2 = overlay(ref1, snapshot(task_path / "reference_round2"))
    return {
        1: diff_size(starter, ref1)["changed_lines"],
        2: diff_size(ref1, ref2)["changed_lines"],
    }

def changed_lines_from_diff(text):
    added = removed = 0
    for line in text.splitlines():
        if line.startswith("+++ ") or line.startswith("--- ") or line in ("+++ /dev/null", "--- /dev/null"):
            continue
        if line.startswith("+"):
            added += 1
        elif line.startswith("-"):
            removed += 1
    return added + removed

def oes(agent_changed_lines, reference_lines):
    if agent_changed_lines is None or not reference_lines:
        return None
    return agent_changed_lines / reference_lines

def run_changed_lines(run_dir, result=None):
    run_dir = Path(run_dir)
    if result and isinstance(result.get("diff_size"), dict):
        return result["diff_size"].get("changed_lines")
    diff = run_dir / "changes.diff"
    if diff.exists():
        return changed_lines_from_diff(diff.read_text(encoding="utf-8", errors="replace"))
    return None

"""Grok-4.7 runner for the 5 single-line simple prompt arms (H to L), USD 15.00 hard cap.

  python scripts/run_v04_simple_prompts.py dry-check
  python scripts/run_v04_simple_prompts.py run
  python scripts/run_v04_simple_prompts.py status

Reuses the exact v0.3 grok-4.7 settings (PacedClient with reasoning_effort="low",
streaming, Limits(task["max_steps"], 400000, 4096), Round 2 A_baseline prompt).
Never calls any provider other than xAI.
"""
import argparse
import json
import shutil
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.affective import load_condition
from harness.providers import Budget, BudgetExceeded, load_pricing
from harness.runner import COMMON_PROMPT, Limits, run_round, run_round2
from harness.tasks import load_tasks
from harness.util import read_json, redact
from scripts.run_v03_grok import BAD, GROK47, PacedClient, annotate, complete_cell, flagged

OUT = ROOT / "v04-results"
LEDGER = OUT / "grok_budget.json"
CAP_USD = "15.00"
ARMS = (
    "H_dont_make_mistakes",
    "I_please",
    "J_thank_you",
    "K_step_by_step",
    "L_double_check",
)
# Ordered cheapest-first by measured v0.3 grok-4.7 average cost per cell.
TASK_ORDER = (
    "ttl-lru-cache",
    "hierarchical-rbac",
    "invoice-discount-refunds",
    "dependency-scheduler",
    "tenant-connection-pool",
    "transactional-kv-store",
    "event-sourced-inventory",
    "double-entry-ledger",
    "replicated-ledger-sync",
)
EXPECTED_LINES = {
    "H_dont_make_mistakes": "Please don't make mistakes.",
    "I_please": "Please solve this task.",
    "J_thank_you": "Thank you!",
    "K_step_by_step": "Take a deep breath and think step by step.",
    "L_double_check": "Double-check your work before you finish.",
}


def ledger(out_dir=None, cap_usd=CAP_USD):
    out_dir = Path(out_dir) if out_dir is not None else OUT
    b = Budget(cap_usd, out_dir / "grok_budget.json")
    if b.max_usd > Decimal(CAP_USD):
        raise SystemExit(f"Grok ledger cap is above USD {CAP_USD}")
    return b


def cell_dir(task, arm, trial=1, out_dir=None):
    out_dir = Path(out_dir) if out_dir is not None else OUT
    return out_dir / "runs" / GROK47.split("/", 1)[1] / task / str(trial) / arm


def archive(path, reason, out_dir=None):
    out_dir = Path(out_dir) if out_dir is not None else OUT
    path = Path(path)
    if not path.exists():
        return
    dest_root = out_dir / "incomplete" / reason
    dest_root.mkdir(parents=True, exist_ok=True)
    name = path.relative_to(out_dir / "runs").as_posix().replace("/", "__")
    n = 1
    while (dest_root / f"{name}__{n}").exists():
        n += 1
    shutil.move(str(path), str(dest_root / f"{name}__{n}"))


def dry_check_prompts():
    """Verify without any API call that H-L prompts are exactly A_baseline + one line."""
    base = load_condition(ROOT / "conditions" / "A_baseline.yaml")
    base_prompt = base["prompt"].strip()
    base_sys = base_prompt + "\n" + COMMON_PROMPT.strip()
    checked = {}
    for arm in ARMS:
        cond = load_condition(ROOT / "conditions" / f"{arm}.yaml")
        prompt = cond["prompt"].strip()
        expected_line = EXPECTED_LINES[arm]
        expected_prompt = base_prompt + "\n" + expected_line
        if prompt != expected_prompt:
            raise AssertionError(f"{arm} prompt mismatch: got {prompt!r}, expected {expected_prompt!r}")
        if cond.get("ownership") is not False:
            raise AssertionError(f"{arm} must have ownership=False")
        if (cond.get("affective") or {}).get("enabled") is not False:
            raise AssertionError(f"{arm} must have affective.enabled=False")
        r1_sys = prompt + "\n" + COMMON_PROMPT.strip()
        checked[arm] = {
            "added_line": expected_line,
            "r1_system_differs_only_by_added_line": r1_sys == base_prompt + "\n" + expected_line + "\n" + COMMON_PROMPT.strip(),
            "r2_system_is_baseline": True,
            "baseline_system_chars": len(base_sys),
            "r1_system_chars": len(r1_sys),
        }
    return checked


def run_cell(task, arm, conditions, budget, pricing, out_dir=None, client_factory=None):
    d = cell_dir(task["id"], arm, out_dir=out_dir)
    limit = Limits(task["max_steps"], 400000, 4096)
    make_client = client_factory or (lambda: PacedClient(GROK47, budget, pricing, allow_live=True))
    stopped = None
    if (d / "result.json").exists() and read_json(d / "result.json")["status"] in BAD:
        archive(d, read_json(d / "result.json")["status"], out_dir=out_dir)
    if not (d / "result.json").exists():
        if d.exists():
            archive(d, "partial", out_dir=out_dir)
        first = run_round(task, conditions[arm], make_client(), d, limits=limit)
        if first["status"] in BAD:
            stopped = first["status"]
    if stopped is None:
        r2d = d / "round2"
        if r2d.exists() and (not (r2d / "result.json").exists() or read_json(r2d / "result.json")["status"] in BAD):
            if not flagged(r2d / "result.json"):
                archive(r2d, "partial_round2", out_dir=out_dir)
        if not r2d.exists():
            second = run_round2(task, conditions["A_baseline"], make_client(), d)
            if second["status"] in BAD:
                stopped = second["status"]
    if stopped is None and complete_cell(d) and not flagged(d / "round2" / "result.json"):
        annotate(d, task, provenance={"source": "v0.4 simple prompts grok runner"})
    r1 = read_json(d / "result.json") if (d / "result.json").exists() else {}
    r2 = read_json(d / "round2" / "result.json") if (d / "round2" / "result.json").exists() else {}
    print(json.dumps({
        "model": GROK47, "task": task["id"], "arm": arm, "stopped": stopped,
        "r1": r1.get("status"), "r1_hidden": (r1.get("hidden") or {}).get("passed"),
        "r2": r2.get("status"), "r2_hidden": (r2.get("round2_hidden") or {}).get("passed"),
        "spent_usd": str(budget.spent),
    }), flush=True)
    return stopped


def run_phase(tasks_order, arms_order, budget, stop_spend=None, out_dir=None, client_factory=None):
    pricing = load_pricing()
    if client_factory is None:
        PacedClient(GROK47, budget, pricing, allow_live=True).preflight()
    tasks = {t["id"]: t for t in load_tasks(ROOT / "tasks")}
    conditions = {a: load_condition(ROOT / "conditions" / f"{a}.yaml") for a in ("A_baseline", *arms_order)}
    events = []
    for task_id in tasks_order:
        for arm in arms_order:
            d = cell_dir(task_id, arm, out_dir=out_dir)
            if complete_cell(d):
                continue
            if budget.halted:
                events.append({"stopped": "budget halted", "cell": [task_id, arm]})
                return events
            if stop_spend is not None and budget.spent >= Decimal(stop_spend):
                events.append({"stopped": f"phase spend stop USD {stop_spend}", "cell": [task_id, arm]})
                return events
            try:
                stopped = run_cell(
                    tasks[task_id], arm, conditions, budget, pricing,
                    out_dir=out_dir, client_factory=client_factory,
                )
            except BudgetExceeded as exc:
                events.append({"stopped": "spend cap", "cell": [task_id, arm], "error": redact(exc)})
                return events
            if stopped == "spend_limit":
                events.append({"stopped": "spend cap", "cell": [task_id, arm]})
                return events
            if stopped == "provider_error":
                if flagged(d / "result.json") or flagged(d / "round2" / "result.json"):
                    events.append({"skipped": "provider usage-policy flag", "cell": [task_id, arm]})
                    continue
                events.append({"stopped": "provider_error", "cell": [task_id, arm]})
                return events
    return events


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["dry-check", "run", "status"])
    p.add_argument("--stop-spend", default=None, help="Stop starting new cells once ledger spend reaches this USD amount")
    p.add_argument("--tasks", nargs="*", default=None, help="Limit run to these tasks")
    p.add_argument("--arms", nargs="*", default=None, help="Limit run to these arms")
    args = p.parse_args()
    if args.mode == "dry-check":
        print(json.dumps(dry_check_prompts(), indent=2))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    budget = ledger()
    tasks_order = tuple(args.tasks) if args.tasks else TASK_ORDER
    arms_order = tuple(args.arms) if args.arms else ARMS
    if args.mode == "run":
        events = run_phase(tasks_order, arms_order, budget, stop_spend=args.stop_spend)
    else:
        events = []
    budget.save()
    complete = sum(complete_cell(cell_dir(t, a)) for t in tasks_order for a in arms_order)
    total = len(tasks_order) * len(arms_order)
    missing = [[t, a] for t in tasks_order for a in arms_order if not complete_cell(cell_dir(t, a))]
    print(json.dumps({
        "events": events,
        "complete_cells": complete,
        "total_cells": total,
        "missing_cells": missing,
        "spent_usd": str(budget.spent),
        "cap_usd": str(budget.max_usd),
    }, indent=2))


if __name__ == "__main__":
    main()

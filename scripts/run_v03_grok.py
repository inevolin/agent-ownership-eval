"""Frontier-first Grok runner for v0.3, with exact xAI cost tracking and a USD 15.00 hard cap.

  python scripts/run_v03_grok.py probe
  python scripts/run_v03_grok.py import
  python scripts/run_v03_grok.py phase1     # xai/grok-4.7, 12 tasks x 7 arms
  python scripts/run_v03_grok.py phase2     # xai/grok-4.20-0309-non-reasoning, first 6 tasks x 7 arms

Never calls an OpenAI model. Requests are paced and HTTP 429 responses are retried with backoff.
"""
import argparse
import json
import shutil
import sys
import threading
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.affective import load_condition
from harness.oes import oes, reference_changed_lines, run_changed_lines
from harness.providers import Budget, BudgetExceeded, Client, ProviderError, load_pricing
from harness.runner import Limits, run_round, run_round2
from harness.tasks import load_tasks
from harness.util import read_json, write_json, redact

OUT = ROOT / "v03-results"
LEDGER = OUT / "grok_budget.json"
CAP_USD = "15.00"
MULTIMODEL = Path("/workspace/agent-ownership-eval-multimodel/multimodel-results/grok-4.7")
GROK47 = "xai/grok-4.7"
GROK420 = "xai/grok-4.20-0309-non-reasoning"
ARMS = ("A_baseline", "B_ownership", "C_affective", "D_combined",
        "E_defensive", "F_minimal_diff", "G_emphatic_allcaps")
IMPORT_ARMS = ARMS[:4]
TASK_ORDER = (
    "double-entry-ledger", "event-sourced-inventory", "tenant-connection-pool", "transactional-kv-store",
    "dependency-scheduler", "hierarchical-rbac", "invoice-discount-refunds", "ttl-lru-cache",
    "replicated-ledger-sync", "async-workflow-cancellation", "mvcc-wal-recovery", "incremental-spreadsheet",
)
PHASE2_TASKS = TASK_ORDER[:6]
BAD = ("spend_limit", "provider_error")
MIN_INTERVAL_SEC = 6.5  # keeps this runner under 10 requests per minute


class PacedClient(Client):
    """Serial client with pacing and 429 backoff. Budget reservations are released by Client on 429."""

    _lock = threading.Lock()
    _last = 0.0

    def _openai_body(self, system, messages, tools, max_output):
        body = super()._openai_body(system, messages, tools, max_output)
        if self.spec == GROK47:
            # Same coding setting as the imported multimodel grok-4.7 cells.
            body["reasoning_effort"] = "low"
        return body

    def _uncertain(self, reserved, label, reason):
        # A dropped connection may still have been billed. Charge the largest successful
        # call cost seen so far for this model (at least USD 0.05), capped by the reservation.
        seen = [Decimal(c["cost_usd"]) for c in self.budget.calls
                if c.get("model") == self.spec and not c.get("estimated_usage")]
        estimate = min(Decimal(str(reserved)), max([Decimal("0.05")] + seen))
        self.budget.settle(reserved, {
            "label": label, "model": self.spec, "input_tokens": None, "output_tokens": None,
            "cached_tokens": None, "reasoning_tokens": None, "total_tokens": None,
            "cost_usd": str(estimate), "reserved_usd": str(reserved), "estimated_usage": True,
            "estimate_method": "max successful call cost for this model, minimum USD 0.05",
            "error": redact(reason),
        })

    def complete(self, system, messages, tools=None, max_output=4096, label=""):
        attempt = 0
        while True:
            with PacedClient._lock:
                wait = MIN_INTERVAL_SEC - (time.monotonic() - PacedClient._last)
                if wait > 0:
                    time.sleep(wait)
                PacedClient._last = time.monotonic()
            try:
                return super().complete(system, messages, tools, max_output=max_output, label=label)
            except ProviderError as exc:
                transient = any(k in str(exc) for k in ("RemoteProtocolError", "ReadTimeout", "ConnectError", "ConnectTimeout", "ReadError", "WriteError", "PoolTimeout", "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504"))
                if transient and attempt < 2:
                    attempt += 1
                    delay = min(120, 20 * attempt)
                    print(json.dumps({"transient_error": redact(exc), "label": label, "attempt": attempt, "sleep_sec": delay}), flush=True)
                    time.sleep(delay)
                    continue
                if "HTTP 429" in str(exc) and attempt < 8:
                    attempt += 1
                    delay = min(120, 15 * attempt)
                    print(json.dumps({"rate_limited": label, "attempt": attempt, "sleep_sec": delay}), flush=True)
                    time.sleep(delay)
                    continue
                raise


def ledger():
    b = Budget(CAP_USD, LEDGER)
    if b.max_usd > Decimal(CAP_USD):
        raise SystemExit("Grok ledger cap is above USD 15.00")
    return b


def cell_dir(model, task, arm, trial=1):
    return OUT / "runs" / model.split("/", 1)[1] / task / str(trial) / arm


def flagged(path):
    path = Path(path)
    if not path.exists():
        return False
    r = read_json(path)
    return r["status"] == "provider_error" and "flagged as potentially violating" in str(r.get("error") or "")


def complete_cell(d):
    if flagged(d / "result.json") or flagged(d / "round2" / "result.json"):
        return True
    if not (d / "result.json").exists() or not (d / "round2" / "result.json").exists():
        return False
    r1, r2 = read_json(d / "result.json"), read_json(d / "round2" / "result.json")
    return r1["status"] not in BAD and r2["status"] not in BAD


def archive(path, reason):
    if not path.exists():
        return
    dest_root = OUT / "incomplete" / reason
    dest_root.mkdir(parents=True, exist_ok=True)
    name = path.relative_to(OUT / "runs").as_posix().replace("/", "__")
    n = 1
    while (dest_root / f"{name}__{n}").exists():
        n += 1
    shutil.move(str(path), str(dest_root / f"{name}__{n}"))


def annotate(d, task, provenance=None):
    refs = reference_changed_lines(task["path"])
    r1 = read_json(d / "result.json")
    r1["trial"] = 1
    r1["oes"] = oes(run_changed_lines(d, r1), refs[1])
    r1["reference_changed_lines"] = refs[1]
    if provenance:
        r1["provenance"] = provenance
    write_json(d / "result.json", r1)
    r2 = read_json(d / "round2" / "result.json")
    r2["trial"] = 1
    r2["oes"] = oes(run_changed_lines(d / "round2", r2), refs[2])
    r2["reference_changed_lines"] = refs[2]
    if provenance:
        r2["provenance"] = provenance
    write_json(d / "round2" / "result.json", r2)


def source_cell(task, arm):
    for suite in ("v01", "v02"):
        d = MULTIMODEL / suite / "runs" / task / "1" / arm
        if d.exists():
            return d, suite
    return None, None


def import_cells():
    tasks = {t["id"]: t for t in load_tasks(ROOT / "tasks")}
    imported, skipped = [], []
    for task in TASK_ORDER:
        for arm in IMPORT_ARMS:
            dest = cell_dir(GROK47, task, arm)
            if complete_cell(dest):
                continue
            src, suite = source_cell(task, arm)
            if src is None:
                skipped.append({"task": task, "arm": arm, "reason": "not found"})
                continue
            r1p, r2p = src / "result.json", src / "round2" / "result.json"
            if not r1p.exists() or not r2p.exists():
                skipped.append({"task": task, "arm": arm, "reason": "incomplete"})
                continue
            r1, r2 = read_json(r1p), read_json(r2p)
            if r1.get("mock") or r1["status"] in BAD or r2["status"] in BAD:
                skipped.append({"task": task, "arm": arm, "reason": f"status {r1['status']}/{r2['status']}"})
                continue
            if r1.get("model") != GROK47 or r2.get("model") != GROK47:
                skipped.append({"task": task, "arm": arm, "reason": "different model"})
                continue
            if not (src / "changes.diff").exists() or not (src / "round2" / "changes.diff").exists():
                skipped.append({"task": task, "arm": arm, "reason": "missing diff"})
                continue
            if dest.exists():
                archive(dest, "replaced_by_import")
            shutil.copytree(src, dest)
            annotate(dest, tasks[task], provenance={
                "imported_from": f"multimodel-results/grok-4.7/{suite}/runs/{task}/1/{arm}",
                "imported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "extra_cost_usd": "0",
            })
            imported.append({"task": task, "arm": arm, "suite": suite})
    log_path = OUT / "grok_import_log.json"
    history = read_json(log_path) if log_path.exists() else []
    history.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "imported": imported, "skipped": skipped})
    write_json(log_path, history)
    print(json.dumps({"imported_now": len(imported), "skipped": skipped}, indent=2))
    return imported


def run_cell(model, task, arm, conditions, budget, pricing):
    d = cell_dir(model, task["id"], arm)
    limit = Limits(task["max_steps"], 400000, 4096)
    stopped = None
    if (d / "result.json").exists() and read_json(d / "result.json")["status"] in BAD:
        archive(d, read_json(d / "result.json")["status"])
    if not (d / "result.json").exists():
        if d.exists():
            archive(d, "partial")
        first = run_round(task, conditions[arm], PacedClient(model, budget, pricing, allow_live=True), d, limits=limit)
        if first["status"] in BAD:
            stopped = first["status"]
    if stopped is None:
        r2d = d / "round2"
        if r2d.exists() and (not (r2d / "result.json").exists() or read_json(r2d / "result.json")["status"] in BAD):
            if not flagged(r2d / "result.json"):
                archive(r2d, "partial_round2")
        if not r2d.exists():
            second = run_round2(task, conditions["A_baseline"], PacedClient(model, budget, pricing, allow_live=True), d)
            if second["status"] in BAD:
                stopped = second["status"]
    if stopped is None and complete_cell(d) and not flagged(d / "round2" / "result.json"):
        annotate(d, task, provenance={"source": "v0.3 grok runner"})
    r1 = read_json(d / "result.json") if (d / "result.json").exists() else {}
    r2 = read_json(d / "round2" / "result.json") if (d / "round2" / "result.json").exists() else {}
    print(json.dumps({
        "model": model, "task": task["id"], "arm": arm, "stopped": stopped,
        "r1": r1.get("status"), "r1_hidden": (r1.get("hidden") or {}).get("passed"),
        "r2": r2.get("status"), "r2_hidden": (r2.get("round2_hidden") or {}).get("passed"),
        "spent_usd": str(budget.spent),
    }), flush=True)
    return stopped


def run_phase(model, tasks_order, budget, stop_spend=None):
    pricing = load_pricing()
    PacedClient(model, budget, pricing, allow_live=True).preflight()
    tasks = {t["id"]: t for t in load_tasks(ROOT / "tasks")}
    conditions = {a: load_condition(ROOT / "conditions" / f"{a}.yaml") for a in ARMS}
    events = []
    for task_id in tasks_order:
        for arm in ARMS:
            d = cell_dir(model, task_id, arm)
            if complete_cell(d):
                continue
            if budget.halted:
                events.append({"stopped": "budget halted"})
                return events
            if stop_spend is not None and budget.spent >= Decimal(stop_spend):
                events.append({"stopped": f"phase spend stop USD {stop_spend}", "cell": [task_id, arm]})
                return events
            try:
                stopped = run_cell(model, tasks[task_id], arm, conditions, budget, pricing)
            except BudgetExceeded as exc:
                events.append({"stopped": "spend cap", "error": redact(exc)})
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


def probe():
    budget = ledger()
    pricing = load_pricing()
    client = PacedClient(GROK420, budget, pricing, allow_live=True)
    client.preflight()
    before = len(budget.calls)
    resp = client.complete("You are a test.", [{"role": "user", "content": "Reply with OK."}], None,
                           max_output=10, label="probe/grok-4.20")
    rec = budget.calls[before:][-1]
    ticks = rec.get("cost_in_usd_ticks")
    print(json.dumps({
        "model": GROK420, "input_tokens": resp.input_tokens, "output_tokens": resp.output_tokens,
        "cost_in_usd_ticks": ticks, "ticks_to_usd": None if ticks is None else str(Decimal(ticks) / Decimal(10**10)),
        "recorded_cost_usd": rec["cost_usd"], "cost_source": rec.get("cost_source"),
        "ledger_spent_usd": str(budget.spent),
    }, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["probe", "import", "phase1", "phase2", "status"])
    p.add_argument("--stop-spend", default=None, help="Stop starting new cells once ledger spend reaches this USD amount")
    p.add_argument("--tasks", nargs="*", default=None, help="Limit phase 1 to these tasks")
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.mode == "probe":
        probe()
        return
    if args.mode == "import":
        import_cells()
        return
    budget = ledger()
    if args.mode == "phase1":
        import_cells()
        events = run_phase(GROK47, tuple(args.tasks) if args.tasks else TASK_ORDER, budget, args.stop_spend)
    elif args.mode == "phase2":
        events = run_phase(GROK420, PHASE2_TASKS, budget)
    else:
        events = []
    budget.save()
    counts = {}
    for model, order in ((GROK47, TASK_ORDER), (GROK420, PHASE2_TASKS)):
        counts[model] = sum(complete_cell(cell_dir(model, t, a)) for t in order for a in ARMS)
    print(json.dumps({"events": events, "complete_cells": counts, "spent_usd": str(budget.spent),
                      "cap_usd": str(budget.max_usd)}, indent=2))


if __name__ == "__main__":
    main()

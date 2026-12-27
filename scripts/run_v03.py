"""Run the v0.3 multi-model scaling study on the free daily OpenAI token pools.

Usage:
  python scripts/run_v03.py plan
  python scripts/run_v03.py run [--models ...] [--workers-note]
  python scripts/run_v03.py report

Only free-pool models are allowed. Every call is reserved against
v03-results/daily_token_ledger.json before it is sent.
"""
import argparse
import json
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.affective import load_condition
from harness.experiment import fingerprint_files
from harness.oes import oes, reference_changed_lines, run_changed_lines
from harness.providers import Budget, BudgetExceeded, Client, ProviderError, load_pricing
from harness.runner import Limits, run_round, run_round2
from harness.tasks import load_tasks
from harness.util import read_json, write_json, redact
from harness.v03_budget import DailyTokenLedger, DailyTokenLimit, pool_for

OUT = ROOT / "v03-results"
LEDGER = OUT / "daily_token_ledger.json"
MODELS = ("openai/gpt-5.4-nano", "openai/gpt-5.4-mini", "openai/gpt-5.4")
ARMS_V03 = ("A_baseline", "B_ownership", "C_affective", "D_combined",
            "E_defensive", "F_minimal_diff", "G_emphatic_allcaps")
TASK_ORDER = (
    "double-entry-ledger", "event-sourced-inventory", "tenant-connection-pool", "transactional-kv-store",
    "dependency-scheduler", "hierarchical-rbac", "invoice-discount-refunds", "ttl-lru-cache",
    "replicated-ledger-sync", "async-workflow-cancellation", "mvcc-wal-recovery", "incremental-spreadsheet",
)
TRIALS = 3
# Day 1 split of the shared mini/nano pool so both small models make progress.
DAY1_MODEL_CAPS = {"openai/gpt-5.4-nano": 750_000, "openai/gpt-5.4-mini": 750_000, "openai/gpt-5.4": 150_000}
MIN_START_HEADROOM = 20_000


class GuardedClient(Client):
    def __init__(self, spec, ledger, model_cap=None, **kwargs):
        super().__init__(spec, **kwargs)
        self.ledger = ledger
        self.model_cap = model_cap
        pool_for(spec)

    def complete(self, system, messages, tools=None, max_output=4096, label=""):
        bound = self.input_bound(system, messages, tools) + max(0, max_output)
        reservation = self.ledger.reserve(self.spec, bound, self.model_cap)
        before = len(self.budget.calls)
        try:
            response = super().complete(system, messages, tools, max_output=max_output, label=label)
        except BaseException:
            new = self.budget.calls[before:]
            if new:
                rec = new[-1]
                self.ledger.settle(reservation, rec.get("input_tokens"), rec.get("output_tokens"), label, uncertain=True)
            else:
                # Rejected before any tokens were used (4xx) or not sent.
                self.ledger.release(reservation)
            raise
        self.ledger.settle(reservation, response.input_tokens, response.output_tokens, label)
        return response


def check_committed():
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", "PREREGISTRATION.md", "tasks", "conditions", "harness", "scripts/run_v03.py"],
        cwd=ROOT, text=True, capture_output=True, check=True).stdout
    if status.strip():
        raise SystemExit("Commit the v0.3 preregistration, conditions, harness, and runner before live calls")
    text = (ROOT / "PREREGISTRATION.md").read_text()
    if "## v0.3 Preregistration" not in text:
        raise SystemExit("Missing v0.3 preregistration")


def load_conditions():
    return {a: load_condition(ROOT / "conditions" / f"{a}.yaml") for a in ARMS_V03}


def schedule():
    for trial in range(1, TRIALS + 1):
        for task in TASK_ORDER:
            for arm in ARMS_V03:
                yield trial, task, arm


def cell_dir(model, task, trial, arm):
    return OUT / "runs" / model.split("/", 1)[1] / task / str(trial) / arm


def policy_flagged(path):
    path = Path(path)
    if not path.exists():
        return False
    r = read_json(path)
    return r["status"] == "provider_error" and "flagged as potentially violating" in str(r.get("error") or "")

def complete_cell(d):
    # A cell whose prompt the provider rejected under its usage policy is recorded and not retried.
    if policy_flagged(d / "result.json") or policy_flagged(d / "round2" / "result.json"):
        return True
    if not (d / "result.json").exists() or not (d / "round2" / "result.json").exists():
        return False
    r1 = read_json(d / "result.json")
    r2 = read_json(d / "round2" / "result.json")
    bad = ("spend_limit", "provider_error")
    return r1["status"] not in bad and r2["status"] not in bad


def archive(path, reason):
    if not path.exists():
        return
    dest_root = OUT / "incomplete" / reason
    dest_root.mkdir(parents=True, exist_ok=True)
    n = 1
    while (dest_root / f"{path.relative_to(OUT / 'runs').as_posix().replace('/', '__')}__{n}").exists():
        n += 1
    shutil.move(str(path), str(dest_root / f"{path.relative_to(OUT / 'runs').as_posix().replace('/', '__')}__{n}"))


def annotate(d, task, trial, model):
    refs = reference_changed_lines(task["path"])
    r1 = read_json(d / "result.json")
    r1["trial"] = trial
    r1["oes"] = oes(run_changed_lines(d, r1), refs[1])
    r1["reference_changed_lines"] = refs[1]
    write_json(d / "result.json", r1)
    r2 = read_json(d / "round2" / "result.json")
    r2["trial"] = trial
    r2["oes"] = oes(run_changed_lines(d / "round2", r2), refs[2])
    r2["reference_changed_lines"] = refs[2]
    write_json(d / "round2" / "result.json", r2)


def run_model(model, tasks, conditions, ledger, model_cap, stop):
    pricing = load_pricing()
    budget = Budget("1000000", OUT / "list_price_tracking" / f"{model.split('/', 1)[1]}.json")
    log = []
    baseline = conditions["A_baseline"]
    for trial, task_id, arm in schedule():
        if stop.is_set():
            break
        task = tasks[task_id]
        d = cell_dir(model, task_id, trial, arm)
        if complete_cell(d):
            continue
        if ledger.remaining(model, model_cap) < MIN_START_HEADROOM:
            log.append({"model": model, "stopped": "daily token cap headroom below minimum"})
            break
        limit = Limits(task["max_steps"], 400000, 4096)
        stopped = None
        # Round 1
        if (d / "result.json").exists():
            first = read_json(d / "result.json")
            if first["status"] in ("spend_limit", "provider_error"):
                archive(d, first["status"])
        if not (d / "result.json").exists():
            if d.exists():
                archive(d, "partial")
            client = GuardedClient(model, ledger, model_cap, budget=budget, pricing=pricing, allow_live=True)
            first = run_round(task, conditions[arm], client, d, limits=limit)
            if first["status"] in ("spend_limit", "provider_error"):
                stopped = first["status"]
        # Round 2
        if stopped is None:
            r2d = d / "round2"
            if r2d.exists():
                if not (r2d / "result.json").exists() or read_json(r2d / "result.json")["status"] in ("spend_limit", "provider_error"):
                    archive(r2d, "partial_round2")
            if not (r2d / "result.json").exists():
                client = GuardedClient(model, ledger, model_cap, budget=budget, pricing=pricing, allow_live=True)
                second = run_round2(task, baseline, client, d)
                if second["status"] in ("spend_limit", "provider_error"):
                    stopped = second["status"]
        if stopped is None:
            annotate(d, task, trial, model)
            r1 = read_json(d / "result.json")
            r2 = read_json(d / "round2" / "result.json")
            print(json.dumps({"model": model, "task": task_id, "trial": trial, "arm": arm,
                              "r1": r1["status"], "r1_hidden": r1["hidden"]["passed"],
                              "r2": r2["status"], "r2_hidden": r2["round2_hidden"]["passed"],
                              "tokens": r1["usage"]["total_tokens"] + r2["usage"]["total_tokens"],
                              "pool_left": ledger.remaining(model)}), flush=True)
        else:
            print(json.dumps({"model": model, "task": task_id, "trial": trial, "arm": arm, "stopped": stopped,
                              "pool_left": ledger.remaining(model)}), flush=True)
            if stopped == "provider_error" and (policy_flagged(d / "result.json") or policy_flagged(d / "round2" / "result.json")):
                log.append({"model": model, "skipped": "provider usage-policy flag", "cell": [trial, task_id, arm]})
                continue
            if stopped == "spend_limit":
                log.append({"model": model, "stopped": "daily token cap reached", "cell": [trial, task_id, arm]})
                break
            # provider_error: archive happens on next attempt; stop this model to avoid repeated failures
            log.append({"model": model, "stopped": "provider_error", "cell": [trial, task_id, arm]})
            break
    return log


def cmd_run(args):
    check_committed()
    OUT.mkdir(parents=True, exist_ok=True)
    ledger = DailyTokenLedger(LEDGER)
    moved = ledger.recover_stale_reservations()
    if moved:
        print(f"Recovered {moved} tokens from stale reservations")
    tasks = {t["id"]: t for t in load_tasks(ROOT / "tasks")}
    conditions = load_conditions()
    manifest = OUT / "manifest.json"
    info = {"study": "v0.3", "models": list(MODELS), "arms": list(ARMS_V03), "tasks": list(TASK_ORDER),
            "trials": TRIALS, "preregistration_fingerprint": fingerprint_files()}
    if manifest.exists():
        if read_json(manifest)["preregistration_fingerprint"] != info["preregistration_fingerprint"]:
            raise SystemExit("Preregistration, tasks, or conditions changed since v0.3 started")
    else:
        write_json(manifest, info)
    models = args.models or list(MODELS)
    for m in models:
        pool_for(m)
        if m not in MODELS:
            raise SystemExit(f"v0.3 Day 1 only runs {', '.join(MODELS)}")
        Client(m, Budget("1000000"), load_pricing(), allow_live=True).preflight()
    caps = {}
    for m in models:
        caps[m] = DAY1_MODEL_CAPS.get(m)
    stop = threading.Event()
    logs = []
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        futures = [pool.submit(run_model, m, tasks, conditions, ledger, caps[m], stop) for m in models]
        for f in futures:
            logs.extend(f.result())
    write_json(OUT / "last_run_log.json", logs)
    day, entry = ledger.today()
    print(json.dumps({"utc_day": day, "ledger": {p: {"used": entry[p]["used"], "by_model": entry[p]["by_model"]}
                                                 for p in ("mini_nano", "standard")}}, indent=2))


def cmd_plan(args):
    cells = list(schedule())
    print(f"{len(cells)} cells per model, {len(cells) * 2} rounds per model, {len(MODELS)} models")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["plan", "run", "report"])
    p.add_argument("--models", nargs="*")
    p.add_argument("--day1-split", action="store_true")
    args = p.parse_args()
    if args.mode == "run":
        cmd_run(args)
    elif args.mode == "plan":
        cmd_plan(args)
    else:
        sys.path.insert(0, str(ROOT / "scripts"))
        from report_v03 import main as report
        report()


if __name__ == "__main__":
    main()

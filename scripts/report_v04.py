"""Build v04-results/summary.json and v04-results/report.md from saved v0.4 runs
paired against the 9 existing v0.3 grok-4.7 A_baseline runs.
"""
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.stats import compare_arm
from harness.util import read_json, write_json

V03 = ROOT / "v03-results"
OUT = ROOT / "v04-results"
ARMS = (
    "H_dont_make_mistakes",
    "I_please",
    "J_thank_you",
    "K_step_by_step",
    "L_double_check",
)
TASKS = (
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
BAD = ("spend_limit", "provider_error")


def _load_cell(r1p, task, trial, arm, source):
    r2p = r1p.parent / "round2" / "result.json"
    if not r2p.exists():
        return None
    r1, r2 = read_json(r1p), read_json(r2p)
    if r1["status"] in BAD or r2["status"] in BAD:
        return None
    return {
        "model": "xai/grok-4.7",
        "task": task,
        "trial": int(trial),
        "arm": arm,
        "source": source,
        "tier": r1["tier"],
        "r1_pass": bool(r1["hidden"]["passed"]),
        "r2_pass": bool(r2["round2_hidden"]["passed"]),
        "r1_tokens": r1["usage"]["total_tokens"],
        "r2_tokens": r2["usage"]["total_tokens"],
        "r1_oes": r1.get("oes"),
        "r2_oes": r2.get("oes"),
        "r1_status": r1["status"],
        "r2_status": r2["status"],
        "regressed": r2.get("regression", {}).get("regressed"),
    }


def collect_records():
    records = []
    v03_base = V03 / "runs" / "grok-4.7"
    for task in TASKS:
        r1p = v03_base / task / "1" / "A_baseline" / "result.json"
        if r1p.exists():
            rec = _load_cell(r1p, task, 1, "A_baseline", "v03-results")
            if rec:
                records.append(rec)
    v04_base = OUT / "runs" / "grok-4.7"
    if v04_base.exists():
        for task in TASKS:
            for arm in ARMS:
                r1p = v04_base / task / "1" / arm / "result.json"
                if r1p.exists():
                    rec = _load_cell(r1p, task, 1, arm, "v04-results")
                    if rec:
                        records.append(rec)
    return records


def mean(values):
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def arm_table(records):
    table = {}
    for arm in ("A_baseline", *ARMS):
        rows = [r for r in records if r["arm"] == arm]
        if not rows:
            continue
        table[arm] = {
            "n": len(rows),
            "round1_pass_rate": mean([r["r1_pass"] for r in rows]),
            "round2_pass_rate": mean([r["r2_pass"] for r in rows]),
            "round1_tokens_mean": mean([r["r1_tokens"] for r in rows]),
            "round2_tokens_mean": mean([r["r2_tokens"] for r in rows]),
            "round1_oes_mean": mean([r["r1_oes"] for r in rows]),
            "round2_oes_mean": mean([r["r2_oes"] for r in rows]),
            "round2_regressions": sum(r["regressed"] or 0 for r in rows),
        }
    return table


def comparisons(records):
    index = {(r["task"], r["trial"], r["arm"]): r for r in records}
    out = {}
    for arm in ARMS:
        pairs = []
        for task in TASKS:
            r = index.get((task, 1, arm))
            b = index.get((task, 1, "A_baseline"))
            if r is None or b is None:
                continue
            pair = {"task": task, "trial": 1}
            for f in ("r1_pass", "r2_pass", "r1_tokens", "r2_tokens", "r1_oes", "r2_oes"):
                pair[f + "_t"] = r[f]
                pair[f + "_b"] = b[f]
            pairs.append(pair)
        if len(pairs) == len(TASKS):
            out[arm] = compare_arm(pairs)
    return out


def spend_summary():
    gp = OUT / "grok_budget.json"
    if not gp.exists():
        return None
    b = read_json(gp)
    exact = Decimal("0")
    estimated = Decimal("0")
    exact_calls = 0
    estimated_calls = 0
    for c in b.get("calls", []):
        amt = Decimal(str(c.get("cost_usd", "0")))
        if c.get("estimated_usage"):
            estimated += amt
            estimated_calls += 1
        else:
            exact += amt
            exact_calls += 1
    spent = Decimal(str(b.get("spent_usd", "0")))
    cap = Decimal(str(b.get("max_usd", "15.00")))
    return {
        "spent_usd": str(spent),
        "cap_usd": str(cap),
        "remaining_usd": str(cap - spent),
        "exact_usd": str(exact),
        "estimated_usd": str(estimated),
        "exact_calls": exact_calls,
        "estimated_calls": estimated_calls,
        "halted": bool(b.get("halted", False)),
    }


def pct(x):
    return "not measured" if x is None else f"{x * 100:.1f}%"


def num(x, digits=0):
    return "not measured" if x is None else f"{x:,.{digits}f}"


def ci(d, percent=False):
    if d is None or d.get("estimate") is None:
        return "not measured"
    f = (lambda v: f"{v * 100:+.1f}%") if percent else (lambda v: f"{v:+.3f}")
    if d["ci_low"] is None:
        return f"{f(d['estimate'])} (CI not measured)"
    return f"{f(d['estimate'])} [{f(d['ci_low'])}, {f(d['ci_high'])}]"


def build():
    records = collect_records()
    arms = arm_table(records)
    comp = comparisons(records)
    # Only arms with every planned task paired get results and a verdict.
    for arm in ARMS:
        if arm not in comp and arm in arms:
            arms[arm] = {"n": arms[arm]["n"], "status": "Incomplete", "reason": "Stopped after provider errors"}
    spend = spend_summary()
    completed = [(r["task"], r["arm"]) for r in records if r["arm"] in ARMS]
    missing = [[t, a] for t in TASKS for a in ARMS if (t, a) not in set(completed)]
    summary = {
        "model": "xai/grok-4.7",
        "baseline_source": "v03-results/runs/grok-4.7 (A_baseline, 9 tasks)",
        "completed_v04_cells": len(completed),
        "total_planned_cells": len(TASKS) * len(ARMS),
        "missing_cells": missing,
        "arm_status": {a: "complete" if a in comp else "Incomplete" for a in ARMS},
        "spend": spend,
        "arms": arms,
        "comparisons": comp,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "summary.json", summary)

    lines = [
        "# v0.4 simple single-line prompt study (grok-4.7)",
        "",
        "Five single-line prompt additions tested on `xai/grok-4.7` (reasoning_effort=low, 1 trial per task) across the same 9 coding tasks as v0.3, paired against the 9 existing v0.3 `A_baseline` runs.",
        "",
        f"Completed cells: {len(completed)} of {len(TASKS) * len(ARMS)}.",
        "",
        "OES (Over-Engineering Score) = lines changed by the agent divided by lines changed by the task reference solution. 1.0 means the same size as the reference.",
        "",
        "## Results by arm (xai/grok-4.7)",
        "",
        "| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    if any(a not in comp for a in ARMS):
        lines[6:6] = ["The v0.4 test has stopped. Incomplete arms stopped after provider errors and have no verdict.", ""]
    for arm in ("A_baseline", *ARMS):
        if arm in ARMS and arm not in comp:
            n = arms.get(arm, {}).get("n", 0)
            lines.append(f"| {arm} | {n} | " + " | ".join(["Incomplete"] * 7) + " |")
            continue
        if arm not in arms:
            continue
        t = arms[arm]
        lines.append(
            f"| {arm} | {t['n']} | {pct(t['round1_pass_rate'])} | {pct(t['round2_pass_rate'])} | "
            f"{t['round2_regressions']} | {num(t['round1_tokens_mean'])} | {num(t['round2_tokens_mean'])} | "
            f"{num(t['round1_oes_mean'], 2)} | {num(t['round2_oes_mean'], 2)} |"
        )
    lines += [
        "",
        "## Paired comparison with A_baseline (task-clustered bootstrap 95% CI)",
        "",
        "| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |",
        "| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |",
    ]
    for arm in ARMS:
        c = comp.get(arm)
        if not c:
            n = arms.get(arm, {}).get("n", 0)
            lines.append(f"| {arm} | {n} | " + " | ".join(["Incomplete"] * 7) + " |")
            continue
        lines.append(
            f"| {arm} | {c['pairs']} | {ci(c['round2_pass_delta'], True)} | {c['round2_mcnemar']['p_value']:.3f} | "
            f"{ci(c['round2_token_pct_delta'], True)} | {c['round2_tokens_wilcoxon']['p_value']:.3f} | "
            f"{ci(c['round2_oes_delta'])} | {c['round2_oes_wilcoxon']['p_value']:.3f} | {c['classification']} |"
        )
    lines += [
        "",
        "An arm gets a result only after all 9 tasks are paired with the baseline. If fewer tasks finished, it is marked Incomplete and gets no verdict.",
        "",
        "Classification uses the same rule as v0.3 (`harness/stats.py:classify`): DO if Round 2 pass rate is significantly higher or Round 2 tokens are significantly lower with no pass-rate loss; DON'T if Round 2 pass rate is significantly lower or Round 2 tokens are significantly higher with no pass-rate gain; otherwise INCONCLUSIVE (and always INCONCLUSIVE when pairs < 5).",
        "",
    ]
    if spend:
        lines += [
            "## Grok spend",
            "",
            f"Total v0.4 xAI spend: USD {float(spend['spent_usd']):.4f} of the USD {float(spend['cap_usd']):.2f} cap "
            f"(exact from cost_in_usd_ticks: USD {float(spend['exact_usd']):.4f} across {spend['exact_calls']} calls; "
            f"bounded estimates for dropped connections: USD {float(spend['estimated_usd']):.4f} across {spend['estimated_calls']} calls; "
            f"remaining cap: USD {float(spend['remaining_usd']):.4f}). "
            "Existing v0.3 A_baseline cells were reused and added USD 0 here.",
            "",
            "This is the final v0.4 total. It includes failed attempts and unfinished runs.",
            "",
        ]
    if missing:
        lines += ["## Missing cells", ""]
        for t, a in missing:
            lines.append(f"- {t} / {a}")
        lines.append("")
    (OUT / "report.md").write_text("\n".join(lines))
    print(json.dumps({"completed": len(completed), "missing": len(missing), "spend": spend}, indent=2))


if __name__ == "__main__":
    build()

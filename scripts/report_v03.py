"""Build v03-results/summary.json and v03-results/report.md from saved runs."""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.oes import oes, reference_changed_lines, run_changed_lines
from harness.stats import compare_arm
from harness.tasks import load_tasks
from harness.util import read_json, write_json, clean_copy
from harness.v03_budget import DailyTokenLedger, POOL_HARD_STOPS

OUT = ROOT / "v03-results"
ARMS = ("A_baseline", "B_ownership", "C_affective", "D_combined",
        "E_defensive", "F_minimal_diff", "G_emphatic_allcaps")
TREATMENTS = ARMS[1:]
TASKS = (
    "double-entry-ledger", "event-sourced-inventory", "tenant-connection-pool", "transactional-kv-store",
    "dependency-scheduler", "hierarchical-rbac", "invoice-discount-refunds", "ttl-lru-cache",
    "replicated-ledger-sync", "async-workflow-cancellation", "mvcc-wal-recovery", "incremental-spreadsheet",
)
BAD = ("spend_limit", "provider_error")


def collect_v03():
    records = []
    base = OUT / "runs"
    if not base.exists():
        return records
    for r1p in sorted(base.glob("*/*/*/*/result.json")):
        model, task, trial, arm = r1p.relative_to(base).parts[:4]
        r2p = r1p.parent / "round2" / "result.json"
        if not r2p.exists():
            continue
        r1, r2 = read_json(r1p), read_json(r2p)
        if r1["status"] in BAD or r2["status"] in BAD:
            continue
        records.append({
            "model": ("xai/" if model.startswith("grok-") else "openai/") + model, "task": task, "trial": int(trial), "arm": arm, "tier": r1["tier"],
            "r1_pass": bool(r1["hidden"]["passed"]),
            "r2_pass": bool(r2["round2_hidden"]["passed"]),
            "r1_tokens": r1["usage"]["total_tokens"], "r2_tokens": r2["usage"]["total_tokens"],
            "r1_oes": r1.get("oes"), "r2_oes": r2.get("oes"),
            "r1_status": r1["status"], "r2_status": r2["status"],
            "regressed": r2.get("regression", {}).get("regressed"),
        })
    return records


def collect_astra():
    tasks = {t["id"]: t for t in load_tasks(ROOT / "tasks")}
    records = []
    for source in ("pilot-results", "v02-results"):
        for r1p in sorted((ROOT / source / "runs").glob("*/*/*/result.json")):
            task, trial, arm = r1p.relative_to(ROOT / source / "runs").parts[:3]
            if task not in TASKS:
                continue
            r2p = r1p.parent / "round2" / "result.json"
            if not r2p.exists():
                continue
            r1, r2 = read_json(r1p), read_json(r2p)
            if r1.get("mock") or r1["status"] in BAD or r2["status"] in BAD:
                continue
            refs = reference_changed_lines(tasks[task]["path"])
            records.append({
                "model": "openai/gpt-6.3-astra", "task": task, "trial": int(trial), "arm": arm, "tier": r1["tier"],
                "r1_pass": bool(r1["hidden"]["passed"]),
                "r2_pass": bool(r2["round2_hidden"]["passed"]),
                "r1_tokens": r1["usage"]["total_tokens"], "r2_tokens": r2["usage"]["total_tokens"],
                "r1_oes": oes(run_changed_lines(r1p.parent, r1), refs[1]),
                "r2_oes": oes(run_changed_lines(r2p.parent, r2), refs[2]),
                "r1_status": r1["status"], "r2_status": r2["status"],
                "regressed": r2.get("regression", {}).get("regressed"),
            })
    return records


def backfill_oes():
    tasks = {t["id"]: t for t in load_tasks(ROOT / "tasks")}
    out = []
    for source in ("pilot-results", "v02-results"):
        for r1p in sorted((ROOT / source / "runs").glob("*/*/*/result.json")):
            task, trial, arm = r1p.relative_to(ROOT / source / "runs").parts[:3]
            r1 = read_json(r1p)
            refs = reference_changed_lines(tasks[task]["path"])
            row = {"source": source, "task": task, "trial": int(trial), "arm": arm, "model": r1["model"],
                   "round1_changed_lines": run_changed_lines(r1p.parent, r1), "round1_reference_lines": refs[1]}
            row["round1_oes"] = oes(row["round1_changed_lines"], refs[1])
            r2p = r1p.parent / "round2" / "result.json"
            if r2p.exists():
                r2 = read_json(r2p)
                row["round2_changed_lines"] = run_changed_lines(r2p.parent, r2)
                row["round2_reference_lines"] = refs[2]
                row["round2_oes"] = oes(row["round2_changed_lines"], refs[2])
            out.append(row)
    write_json(OUT / "oes_backfill.json", out)
    return out


def mean(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def arm_table(records):
    table = {}
    for arm in ARMS:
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
    for arm in TREATMENTS:
        pairs = []
        for (task, trial, a), r in index.items():
            if a != arm:
                continue
            b = index.get((task, trial, "A_baseline"))
            if b is None:
                continue
            pair = {"task": task, "trial": trial}
            for f in ("r1_pass", "r2_pass", "r1_tokens", "r2_tokens", "r1_oes", "r2_oes"):
                pair[f + "_t"] = r[f]
                pair[f + "_b"] = b[f]
            pairs.append(pair)
        if pairs:
            out[arm] = compare_arm(pairs)
    return out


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


PHASE2_TASKS = TASKS[:6]

def grok_sections(by_model):
    lines = []
    g47 = by_model.get("xai/grok-4.7", [])
    g42 = by_model.get("xai/grok-4.20-0309-non-reasoning", [])
    if g47 or g42:
        lines += ["## Grok spend", ""]
        gp = OUT / "grok_budget.json"
        if gp.exists():
            b = read_json(gp)
            lines += [f"Total v0.3 xAI spend: USD {float(b['spent_usd']):.4f} of the USD {float(b['max_usd']):.2f} cap. Successful calls use cost_in_usd_ticks. Dropped connections with unknown usage are charged a bounded estimate and are included in this total. Imported grok-4.7 cells were paid by the separate multimodel run and add USD 0 here.", ""]
    if g42 and g47:
        lines += ["## Generational contrast: grok-4.20-0309-non-reasoning vs grok-4.7", "",
                  "Matched on the first 6 tasks and the same arm. Delta = grok-4.20 minus grok-4.7.", "",
                  "| Arm | Pairs | grok-4.20 R1 pass | grok-4.7 R1 pass | grok-4.20 R2 pass | grok-4.7 R2 pass | R2 pass delta | R2 token delta | grok-4.20 R2 OES | grok-4.7 R2 OES |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |"]
        contrast = {}
        for arm in ARMS:
            a = {(r["task"], r["trial"]): r for r in g42 if r["arm"] == arm and r["task"] in PHASE2_TASKS}
            b = {(r["task"], r["trial"]): r for r in g47 if r["arm"] == arm and r["task"] in PHASE2_TASKS}
            keys = sorted(set(a) & set(b))
            if not keys:
                continue
            pairs = [{"task": k[0], **{f + "_t": a[k][f] for f in ("r1_pass", "r2_pass", "r2_tokens", "r2_oes")},
                      **{f + "_b": b[k][f] for f in ("r1_pass", "r2_pass", "r2_tokens", "r2_oes")}} for k in keys]
            c = compare_arm_safe(pairs)
            contrast[arm] = c
            lines.append(f"| {arm} | {len(keys)} | {pct(mean([a[k]['r1_pass'] for k in keys]))} | {pct(mean([b[k]['r1_pass'] for k in keys]))} | "
                         f"{pct(mean([a[k]['r2_pass'] for k in keys]))} | {pct(mean([b[k]['r2_pass'] for k in keys]))} | "
                         f"{ci(c['round2_pass_delta'], True)} | {ci(c['round2_token_pct_delta'], True)} | "
                         f"{num(mean([a[k]['r2_oes'] for k in keys]), 2)} | {num(mean([b[k]['r2_oes'] for k in keys]), 2)} |")
        lines.append("")
        summary_contrast.update(contrast)
    astra = by_model.get("openai/gpt-6.3-astra", [])
    if astra and g47:
        grok_tasks = {r["task"] for r in g47}
        lines += ["## Side by side with gpt-6.3-astra", "",
                  "Astra has arms A to D only, one trial. The saved Astra set is 64 runs: 48 on the 12 study tasks, plus 16 on 4 earlier pilot tasks outside this study. The first table uses the 48 study-task runs. The second table matches Astra to the 9 tasks completed by grok-4.7.", "",
                  "### All 12 study tasks", "",
                  "| Arm | Astra n | grok-4.7 n | Astra R1 pass | grok-4.7 R1 pass | Astra R2 pass | grok-4.7 R2 pass | Astra R2 tokens | grok-4.7 R2 tokens | Astra R2 OES | grok-4.7 R2 OES |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for arm in ARMS[:4]:
            a = [r for r in astra if r["arm"] == arm]
            b = [r for r in g47 if r["arm"] == arm]
            lines.append(f"| {arm} | {len(a)} | {len(b)} | {pct(mean([r['r1_pass'] for r in a]))} | {pct(mean([r['r1_pass'] for r in b]))} | "
                         f"{pct(mean([r['r2_pass'] for r in a]))} | {pct(mean([r['r2_pass'] for r in b]))} | "
                         f"{num(mean([r['r2_tokens'] for r in a]))} | {num(mean([r['r2_tokens'] for r in b]))} | "
                         f"{num(mean([r['r2_oes'] for r in a]), 2)} | {num(mean([r['r2_oes'] for r in b]), 2)} |")
        lines += ["", "### Matched on the 9 completed grok-4.7 tasks", "",
                  "| Arm | Pairs | Astra R1 pass | grok-4.7 R1 pass | Astra R2 pass | grok-4.7 R2 pass | Astra R2 tokens | grok-4.7 R2 tokens | Astra R2 OES | grok-4.7 R2 OES |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        matched = {}
        for arm in ARMS[:4]:
            a = {(r["task"], r["trial"]): r for r in astra if r["arm"] == arm and r["task"] in grok_tasks}
            b = {(r["task"], r["trial"]): r for r in g47 if r["arm"] == arm}
            keys = sorted(set(a) & set(b))
            matched[arm] = len(keys)
            lines.append(f"| {arm} | {len(keys)} | {pct(mean([a[k]['r1_pass'] for k in keys]))} | {pct(mean([b[k]['r1_pass'] for k in keys]))} | "
                         f"{pct(mean([a[k]['r2_pass'] for k in keys]))} | {pct(mean([b[k]['r2_pass'] for k in keys]))} | "
                         f"{num(mean([a[k]['r2_tokens'] for k in keys]))} | {num(mean([b[k]['r2_tokens'] for k in keys]))} | "
                         f"{num(mean([a[k]['r2_oes'] for k in keys]), 2)} | {num(mean([b[k]['r2_oes'] for k in keys]), 2)} |")
        lines.append("")
        summary_astra_matched.update(matched)
    return lines

summary_contrast = {}
summary_astra_matched = {}

def compare_arm_safe(pairs):
    from harness.stats import clustered_bootstrap, mean_delta, percent_delta
    return {
        "round2_pass_delta": clustered_bootstrap(pairs, mean_delta("r2_pass")),
        "round2_token_pct_delta": clustered_bootstrap(pairs, percent_delta("r2_tokens")),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    v03 = collect_v03()
    astra = collect_astra()
    backfill_oes()
    by_model = defaultdict(list)
    for r in v03 + astra:
        by_model[r["model"]].append(r)
    summary = {"study": "v0.3", "models": {}}
    for model, records in by_model.items():
        summary["models"][model] = {
            "completed_cells": len(records),
            "arms": arm_table(records),
            "comparisons_vs_A_baseline": comparisons(records),
            "note": "Existing v0.1 and v0.2 runs, one trial, arms A to D only" if model.endswith("astra") else None,
        }
    ledger_path = OUT / "daily_token_ledger.json"
    if ledger_path.exists():
        summary["daily_token_ledger"] = read_json(ledger_path)
    summary["grok_contrast_4_20_minus_4_7"] = summary_contrast
    grok_budget = OUT / "grok_budget.json"
    if grok_budget.exists():
        summary["grok_budget"] = {k: v for k, v in read_json(grok_budget).items() if k != "calls"}
    write_json(OUT / "summary.json", summary)

    lines = ["# v0.3 multi-model scaling study: preliminary results", "",
             "Status: preliminary. OpenAI Day 1 used the free pools, with daily stops of 1,500,000 tokens (mini/nano pool) and 150,000 tokens (standard pool). Grok phases used xAI under a USD 15.00 cap.", "",
             "grok-4.7 completed 63 of 84 cells: all 7 arms on 9 tasks. The last 3 brutal tasks were not started, so Phase 2 could run before the cap. grok-4.20-0309-non-reasoning completed 5 of 42 cells, all on double-entry-ledger arms A to E. Arm F on that task stopped with spend_limit and is excluded. The USD 15.00 cap stopped Phase 2.", "",
             "OES (Over-Engineering Score) = lines changed by the agent divided by lines changed by the task reference solution. 1.0 means the same size as the reference.", ""]
    if ledger_path.exists():
        led = read_json(ledger_path)
        lines += ["## Token usage by UTC day", "", "| UTC day | Pool | Tokens used | Hard stop |", "| --- | --- | ---: | ---: |"]
        for day, entry in sorted(led["days"].items()):
            for pool in ("mini_nano", "standard"):
                lines.append(f"| {day} | {pool} | {entry[pool]['used']:,} | {POOL_HARD_STOPS[pool]:,} |")
        lines.append("")
    order = ["openai/gpt-5.4-nano", "openai/gpt-5.4-mini", "openai/gpt-5.4", "xai/grok-4.20-0309-non-reasoning", "xai/grok-4.7", "openai/gpt-6.3-astra"]
    flagged = []
    for p in sorted((OUT / "runs").glob("*/*/*/*/round2/result.json")) + sorted((OUT / "runs").glob("*/*/*/*/result.json")):
        r = read_json(p)
        if r["status"] == "provider_error" and "flagged as potentially violating" in str(r.get("error") or ""):
            flagged.append("/".join(p.relative_to(OUT / "runs").parts[:-1]))
    if flagged:
        lines += ["## Provider usage-policy flags", "", "These runs were rejected by OpenAI with HTTP 400 (prompt flagged as potentially violating usage policy). They are excluded from the tables and are not retried:", ""]
        lines += [f"- `{f}`" for f in flagged] + [""]
    lines += ["## Results by model and arm", ""]
    for model in order:
        if model not in summary["models"]:
            continue
        m = summary["models"][model]
        lines += [f"### {model}", ""]
        if m["note"]:
            lines += [m["note"] + ".", ""]
        lines += ["| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for arm, a in m["arms"].items():
            lines.append(f"| {arm} | {a['n']} | {pct(a['round1_pass_rate'])} | {pct(a['round2_pass_rate'])} | "
                         f"{a['round2_regressions']} | "
                         f"{num(a['round1_tokens_mean'])} | {num(a['round2_tokens_mean'])} | "
                         f"{num(a['round1_oes_mean'], 2)} | {num(a['round2_oes_mean'], 2)} |")
        lines += ["", "Paired comparison with A_baseline (task-clustered bootstrap 95% CI):", "",
                  "| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |",
                  "| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |"]
        for arm, c in m["comparisons_vs_A_baseline"].items():
            lines.append(f"| {arm} | {c['pairs']} | {ci(c['round2_pass_delta'], True)} | {c['round2_mcnemar']['p_value']:.3f} | "
                         f"{ci(c['round2_token_pct_delta'], True)} | {c['round2_tokens_wilcoxon']['p_value']:.3f} | "
                         f"{ci(c['round2_oes_delta'])} | {c['round2_oes_wilcoxon']['p_value']:.3f} | "
                         f"{c['classification']} |")
        lines.append("")
    lines += ["## DOs and DON'Ts (preliminary)", "",
              "| Model | " + " | ".join(TREATMENTS) + " |",
              "| --- | " + " | ".join("---" for _ in TREATMENTS) + " |"]
    for model in order:
        if model not in summary["models"]:
            continue
        comps = summary["models"][model]["comparisons_vs_A_baseline"]
        lines.append(f"| {model} | " + " | ".join(comps[a]["classification"] if a in comps else "not measured" for a in TREATMENTS) + " |")
    lines += ["", "Signals are preliminary until all three trials are complete. INCONCLUSIVE means no statistically significant difference, or fewer than 5 paired runs.", ""]
    lines += grok_sections(by_model)
    summary["grok_contrast_4_20_minus_4_7"] = summary_contrast
    summary["astra_matched_pairs_on_completed_grok_4_7_tasks"] = summary_astra_matched
    write_json(OUT / "summary.json", summary)
    (OUT / "report.md").write_text(clean_copy(chr(10).join(lines)), encoding="utf-8")
    print(f"Wrote {OUT / 'summary.json'} and {OUT / 'report.md'}")


if __name__ == "__main__":
    main()

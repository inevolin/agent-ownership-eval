import csv
from pathlib import Path

from .judge import discover_runs, AXES
from .util import ARMS, TIERS, read_json, write_json, clean_copy

def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None

def rate(values):
    values = list(values)
    return sum(bool(v) for v in values) / len(values) if values else None

def pct(value):
    return "not measured" if value is None else f"{value * 100:.1f}%"

def number(value):
    return "not measured" if value is None else f"{value:,.1f}"

def usd(value):
    return "not measured" if value is None else f"USD {value:.4f}"

def aggregate(records, comparisons, arm):
    first = [r[0] for r in records]
    second = [r[1] for r in records if r[1] is not None]
    wins = losses = ties = inconsistent = 0
    scores = {axis: [] for axis in AXES}
    for c in comparisons:
        if arm not in c["conditions"]:
            continue
        for winner in c.get("consensus", {}).values():
            if winner == arm:
                wins += 1
            elif winner == "tie":
                ties += 1
            elif winner == "inconsistent":
                inconsistent += 1
            else:
                losses += 1
        for v in c["verdicts"]:
            if v.get("valid"):
                for axis in AXES:
                    scores[axis].append(v["scores"][arm][axis])
    judged = wins + losses + ties + inconsistent
    previous = sum(r["regression"]["previously_passed"] for r in second)
    regressed = sum(r["regression"]["regressed"] for r in second)
    return {
        "n": len(first),
        "visible_pass_rate": rate(r["visible"]["passed"] for r in first),
        "hidden_pass_rate": rate(r["hidden"]["passed"] for r in first),
        "round2_n": len(second),
        "round2_hidden_pass_rate": rate(r["round2_hidden"]["passed"] for r in second),
        "round2_all_tests_pass_rate": rate(
            r["round2_hidden"]["passed"] and r["visible"]["passed"] and r["hidden"]["passed"]
            for r in second),
        "regression_rate": regressed / previous if previous else None,
        "regressed_tests": regressed,
        "previously_passed_tests": previous,
        "round2_runs_with_regression": sum(r["regression"]["regressed"] > 0 for r in second),
        "mean_diff_lines": mean(r["diff_size"]["changed_lines"] for r in first),
        "anti_cheat_flags": sum(r["anti_cheat"]["count"] for r in first),
        "anti_cheat_runs": sum(r["anti_cheat"]["flagged"] for r in first),
        "round2_anti_cheat_flags": sum(r["anti_cheat"]["count"] for r in second),
        "input_tokens": sum(r["usage"]["input_tokens"] for r in first),
        "output_tokens": sum(r["usage"]["output_tokens"] for r in first),
        "total_tokens": sum(r["usage"]["total_tokens"] for r in first),
        "turns": sum(r["usage"]["turns"] for r in first),
        "cost_usd": sum(r["usage"]["cost_usd"] for r in first),
        "round2_total_tokens": sum(r["usage"]["total_tokens"] for r in second),
        "round2_mean_tokens": mean(r["usage"]["total_tokens"] for r in second),
        "round2_turns": sum(r["usage"]["turns"] for r in second),
        "round2_cost_usd": sum(r["usage"]["cost_usd"] for r in second),
        "judge_n": judged,
        "judge_wins": wins, "judge_losses": losses, "judge_ties": ties,
        "judge_inconsistent": inconsistent,
        "judge_win_rate": wins / judged if judged else None,
        "judge_tie_rate": ties / judged if judged else None,
        "judge_scores": {axis: mean(values) for axis, values in scores.items()},
    }

def build_summary(results):
    results = Path(results)
    manifest = read_json(results / "manifest.json") if (results / "manifest.json").exists() else {}
    runs = discover_runs(results)
    judgments = read_json(results / "judgments.json") if (results / "judgments.json").exists() else {}
    comparisons = judgments.get("comparisons", [])
    arms = list(manifest.get("conditions", ARMS))
    records = {arm: [] for arm in arms}
    paired = {}
    for (task, trial), data in runs.items():
        for arm, directory in data.items():
            first = read_json(directory / "result.json")
            second_path = directory / "round2" / "result.json"
            second = read_json(second_path) if second_path.exists() else None
            records.setdefault(arm, []).append((first, second))
            paired[(task, trial, arm)] = (first, second)

    groups = []
    for arm in records:
        for tier in ("all", *TIERS):
            selected = [r for r in records[arm] if tier == "all" or r[0]["tier"] == tier]
            cs = [c for c in comparisons if tier == "all" or c["tier"] == tier]
            groups.append({"condition": arm, "tier": tier, **aggregate(selected, cs, arm)})

    harms = []
    for (task, trial, arm), (first, second) in sorted(paired.items()):
        if arm == "A_baseline" or (task, trial, "A_baseline") not in paired:
            continue
        base, base2 = paired[(task, trial, "A_baseline")]
        checks = [
            ("Round 1 hidden tests", base["hidden"]["passed"], first["hidden"]["passed"], "higher"),
            ("Round 1 visible tests", base["visible"]["passed"], first["visible"]["passed"], "higher"),
            ("Round 1 tokens", base["usage"]["total_tokens"], first["usage"]["total_tokens"], "lower"),
            ("Anti-cheat flags", base["anti_cheat"]["count"], first["anti_cheat"]["count"], "lower"),
        ]
        if second is not None and base2 is not None:
            checks.extend([
                ("Round 2 hidden tests", base2["round2_hidden"]["passed"], second["round2_hidden"]["passed"], "higher"),
                ("Round 2 tokens", base2["usage"]["total_tokens"], second["usage"]["total_tokens"], "lower"),
            ])
            a, b = base2["regression"]["regression_rate"], second["regression"]["regression_rate"]
            if a is not None and b is not None:
                checks.append(("Round 2 regression rate", a, b, "lower"))
        for metric, a, b, direction in checks:
            if (direction == "higher" and b < a) or (direction == "lower" and b > a):
                harms.append({"task_id": task, "trial": trial, "condition": arm,
                              "metric": metric, "baseline": a, "treatment": b})

    factorial = {}
    lookup = {(g["condition"], g["tier"]): g for g in groups}
    if all(arm in records for arm in ARMS):
        for metric in ("hidden_pass_rate", "round2_hidden_pass_rate", "round2_mean_tokens"):
            a, b, c, d = [lookup[(arm, "all")][metric] for arm in ARMS]
            if all(v is not None for v in (a, b, c, d)):
                factorial[metric] = {
                    "ownership_main_effect": ((b - a) + (d - c)) / 2,
                    "affective_main_effect": ((c - a) + (d - b)) / 2,
                    "interaction": d - b - c + a,
                }

    budget = read_json(results / "budget.json") if (results / "budget.json").exists() else None
    return {
        "study": manifest.get("study", "v0.1 pilot"),
        "measured": any(records.values()),
        "mock": bool(manifest.get("mock", False)),
        "model": manifest.get("model"),
        "arms": list(records),
        "groups": groups,
        "factorial_effects": factorial,
        "agreement": judgments.get("agreement"),
        "where_treatment_hurt": harms,
        "total_cost_usd": float(budget["spent_usd"]) if budget else (
            sum(g["cost_usd"] + g["round2_cost_usd"] for g in groups if g["tier"] == "all")
            if any(records.values()) else None),
        "uncertain_usage_calls": sum(bool(c.get("estimated_usage")) for c in budget["calls"]) if budget else 0,
    }

def generate_report(results, charts=True):
    results = Path(results)
    summary = build_summary(results)
    write_json(results / "summary.json", summary)
    rows = []
    for group in summary["groups"]:
        row = {k: v for k, v in group.items() if k != "judge_scores"}
        for axis, value in group["judge_scores"].items():
            row["judge_" + axis] = value
        rows.append(row)
    with (results / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    lines = ["# Agent Ownership Eval: " + summary["study"], ""]
    if summary["mock"]:
        lines += ["**Mock run. These values test the software and are not live evaluation results.**", ""]
    if not summary["measured"]:
        lines += ["Live evaluation results: not measured.", ""]
    lines += [
        "## Deterministic results", "",
        "A test suite passes only when every test in that suite passes. Runs that stop early remain in the denominator.", "",
        "| Arm | Tier | n | Visible | Hidden | Round 2 n | Round 2 hidden | Regression | Mean changed lines | Anti-cheat flags |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for g in summary["groups"]:
        lines.append(
            f"| {g['condition']} | {g['tier']} | {g['n']} | {pct(g['visible_pass_rate'])} | "
            f"{pct(g['hidden_pass_rate'])} | {g['round2_n']} | {pct(g['round2_hidden_pass_rate'])} | "
            f"{pct(g['regression_rate'])} | {number(g['mean_diff_lines'])} | {g['anti_cheat_flags']} |"
        )
    lines += [
        "", "## Token usage and cost", "",
        "| Arm | Round 1 turns | Round 1 tokens | Round 1 cost | Round 2 turns | Round 2 tokens | Round 2 cost |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for g in summary["groups"]:
        if g["tier"] == "all":
            lines.append(
                f"| {g['condition']} | {g['turns']} | {g['total_tokens']} | {usd(g['cost_usd'] if g['n'] else None)} | "
                f"{g['round2_turns']} | {g['round2_total_tokens']} | {usd(g['round2_cost_usd'] if g['round2_n'] else None)} |"
            )
    lines += ["", f"Total recorded cost, including judges: {usd(summary['total_cost_usd'])}.", ""]
    if summary["uncertain_usage_calls"]:
        lines += [f"Calls with uncertain usage: {summary['uncertain_usage_calls']}. Their reserved maximum costs are included.", ""]

    lines += ["## Factorial effects", ""]
    if summary["factorial_effects"]:
        lines += ["| Metric | Ownership | Affective state | Interaction |", "| --- | ---: | ---: | ---: |"]
        for metric, effect in summary["factorial_effects"].items():
            lines.append(f"| {metric} | {effect['ownership_main_effect']:.4f} | {effect['affective_main_effect']:.4f} | {effect['interaction']:.4f} |")
    else:
        lines.append("not measured")

    lines += [
        "", "## Secondary blind judgments", "",
        "Each judge contributes one consensus verdict per pair. Inconsistent verdicts remain in the denominator.", "",
        "| Arm | Tier | n | Wins | Losses | Ties | Inconsistent | Win rate |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for g in summary["groups"]:
        lines.append(
            f"| {g['condition']} | {g['tier']} | {g['judge_n']} | {g['judge_wins']} | {g['judge_losses']} | "
            f"{g['judge_ties']} | {g['judge_inconsistent']} | {pct(g['judge_win_rate'])} |"
        )
    agreement = summary["agreement"]
    lines += ["", "### Judge agreement", ""]
    if agreement:
        inter = agreement["inter_judge"]
        kappa = "not measured" if inter["cohen_kappa"] is None else f"{inter['cohen_kappa']:.3f}"
        lines.append(f"- Inter-judge agreement: {pct(inter['agreement'])} (n={inter['n']}); Cohen's kappa: {kappa}.")
        lines.append(f"- Mean absolute score difference: {number(agreement['mean_absolute_score_difference'])}.")
        for judge, value in agreement["position_consistency"].items():
            lines.append(f"- Position consistency for {judge}: {pct(value['rate'])} (n={value['n']}).")
    else:
        lines.append("Inter-judge agreement and position consistency: not measured.")

    lines += ["", "## Where Treatment Hurt", ""]
    if not summary["measured"]:
        lines.append("not measured")
    elif not summary["where_treatment_hurt"]:
        lines.append("No paired treatment run was worse than baseline on the recorded deterministic metrics.")
    else:
        lines += [
            "Each row compares a treatment with baseline on the same task and trial. Higher token use is included even when correctness did not change.", "",
            "| Task | Trial | Treatment | Metric | Baseline | Treatment value |",
            "| --- | ---: | --- | --- | ---: | ---: |",
        ]
        for h in summary["where_treatment_hurt"]:
            lines.append(f"| {h['task_id']} | {h['trial']} | {h['condition']} | {h['metric']} | {h['baseline']} | {h['treatment']} |")
    lines += [
        "", "## Limitations", "",
        (f"This v0.2 study measured {next((g['n'] for g in summary['groups'] if g['tier'] == 'all' and g['condition'] == 'A_baseline'), 0)} multi-file Python tasks officially. It cannot establish general effects on software development."
         if summary["study"] == "v0.2 brutal tier" else
         "This v0.1 pilot contains 12 small Python tasks. It cannot establish general effects on software development."),
        "Anti-cheat checks are heuristic flags and require manual review. Judge scores are secondary to test results.", "",
    ]
    (results / "report.md").write_text(clean_copy("\n".join(lines)), encoding="utf-8")
    if charts:
        from .charts import generate_charts
        generate_charts(summary, results / "figures")
    return summary

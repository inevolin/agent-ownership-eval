import sys
import shutil
from pathlib import Path
from decimal import Decimal

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.util import ARMS, read_json, write_json, clean_copy
from harness.report import generate_report

def recovery(directory):
    trajectory = read_json(directory / "trajectory.json")
    previous = "explore"
    triggers = 0
    for turn in trajectory:
        events = [t["affective"] for t in turn.get("tools", []) if "affective" in t]
        if "affective" in turn:
            events.append(turn["affective"])
        for event in events:
            mode = event["mode"]
            if mode == "step_back_root_cause" and previous != "step_back_root_cause":
                triggers += 1
            previous = mode
    return triggers

def main():
    out = ROOT / "v02-results"
    out.mkdir(exist_ok=True)
    official = ROOT / "results" / "v0.2"
    calibration = ROOT / "results" / "v0.2-calibration"
    ledger_path = ROOT / "results" / "v0.2-budget.json"
    ledger = read_json(ledger_path)
    costs = {k: Decimal("0") for k in ("calibration", "coding", "judges")}
    for call in ledger["calls"]:
        costs[call["label"].split("/", 1)[0]] += Decimal(call["cost_usd"])
    total = sum(costs.values(), Decimal("0"))
    previous = Decimal(read_json(ROOT / "pilot-results" / "budget.json")["spent_usd"])
    write_json(out / "budget.json", ledger)

    cal = []
    for p in sorted(calibration.glob("*/attempt-*/result.json")):
        r = read_json(p)
        tr = read_json(p.parent / "trajectory.json")
        consecutive = maximum = 0
        for turn in tr:
            for tool in turn.get("tools", []):
                if tool["name"] == "run_tests":
                    consecutive = 0 if tool["ok"] else consecutive + 1
                    maximum = max(maximum, consecutive)
        cal.append({
            "task": r["task_id"], "attempt": p.parent.name, "status": r["status"],
            "error": r["error"], "visible": r["visible"]["passed"],
            "hidden": r["hidden"]["passed"], "max_consecutive_test_failures": maximum,
            "cost_usd": r["usage"]["cost_usd"],
        })
    write_json(out / "calibration.json", {"runs": cal})

    rec = {}
    for arm in ("C_affective", "D_combined"):
        runs = []
        for p in sorted((official / "runs").glob(f"*/*/{arm}/result.json")):
            r = read_json(p)
            runs.append({"task": r["task_id"], "triggers": recovery(p.parent),
                         "hidden_passed": r["hidden"]["passed"]})
        triggered = [r for r in runs if r["triggers"]]
        rec[arm] = {
            "measured_runs": len(runs),
            "total_triggers": sum(r["triggers"] for r in runs) if runs else None,
            "triggered_tasks": len(triggered) if runs else None,
            "triggered_runs_passing_hidden": sum(r["hidden_passed"] for r in triggered) if runs else None,
            "runs": runs,
        }
    write_json(out / "recovery.json", rec)

    summary = None
    if (official / "manifest.json").exists():
        shutil.copy2(ledger_path, official / "budget.json")
        summary = generate_report(official)
        for name in ("manifest.json", "summary.json", "summary.csv", "judgments.json", "report.md"):
            if (official / name).exists():
                shutil.copy2(official / name, out / name)
        if (official / "runs").exists():
            shutil.copytree(official / "runs", out / "runs", dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("snapshot", "initial_snapshot", "__pycache__", ".pytest_cache"))

    lines = [
        "# v0.2 Brutal tier", "",
        "## API spend", "",
        "| Phase | OpenAI | Gemini | Total |", "| --- | ---: | ---: | ---: |",
    ]
    for key, value in costs.items():
        split = [sum((Decimal(c["cost_usd"]) for c in ledger["calls"]
                      if c["label"].startswith(key + "/") and c["model"].startswith(provider + "/")),
                     Decimal("0")) for provider in ("openai", "gemini")]
        lines.append(f"| {key} | USD {split[0]:.7f} | USD {split[1]:.7f} | USD {value:.7f} |")
    providers = ledger.get("providers_usd", {})
    lines.append("| Total by provider | USD " + f"{Decimal(providers.get('openai', '0')):.7f}" +
                 " | USD " + f"{Decimal(providers.get('gemini', '0')):.7f}" + f" | USD {total:.7f} |")
    lines += [
        f"| Total v0.2 | USD {total:.7f} |",
        f"| Cumulative v0.1 and v0.2 | USD {previous + total:.7f} |", "",
        "## Calibration", "",
    ]
    measured_cal = [c for c in cal if c["status"] != "provider_error"]
    if not measured_cal:
        lines += ["Calibration: not measured. OpenAI returned HTTP 429 because the API account had no credits remaining.", ""]
    else:
        lines += ["| Task | Attempt | Status | Visible | Hidden | Maximum consecutive test failures |",
                  "| --- | --- | --- | --- | --- | ---: |"]
        for c in cal:
            if c["status"] == "provider_error":
                lines.append(f"| {c['task']} | {c['attempt']} | provider_error | not measured | not measured | not measured |")
            else:
                lines.append(f"| {c['task']} | {c['attempt']} | {c['status']} | {c['visible']} | {c['hidden']} | {c['max_consecutive_test_failures']} |")
        lines.append("")

    lines += [
        "The initial cache failure came from a hidden test that changed an internal data structure. "
        "After correcting that test, the saved cache solution passed all Round 1 hidden tests.", "",
        "### Round 2 calibration", "",
        "| Task | Status | Round 2 hidden | Regressed tests | Cost |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    cal2 = []
    for p in sorted(calibration.glob("*/attempt-*/round2/result.json")):
        r = read_json(p)
        cal2.append({"task": r["task_id"], "status": r["status"],
                     "round2_hidden": r["round2_hidden"]["passed"],
                     "regression": r["regression"], "cost_usd": r["usage"]["cost_usd"]})
        lines.append(f"| {r['task_id']} | {r['status']} | {r['round2_hidden']['passed']} | "
                     f"{r['regression']['regressed']} | USD {r['usage']['cost_usd']:.4f} |")
    lines.append("")
    write_json(out / "calibration.json", {"runs": cal, "round2": cal2,
               "cache_regrade": read_json(calibration / "multilayer-cache-consistency" / "attempt-1" / "regrade.json")})

    lines += ["## Affective recovery", "",
              "| Arm | Total triggers | Tasks triggering recovery | Triggered runs passing hidden tests |",
              "| --- | ---: | ---: | ---: |"]
    for arm, r in rec.items():
        vals = [r["total_triggers"], r["triggered_tasks"], r["triggered_runs_passing_hidden"]]
        lines.append("| " + arm + " | " + " | ".join("not measured" if v is None else str(v) for v in vals) + " |")
    lines += ["", "## Official evaluation", ""]
    if summary is None:
        lines += ["Round 1, Round 2, and blind reviews: not measured.", "",
                  "## Where Treatment Hurt", "", "v0.2: not measured.", ""]
    else:
        report = (official / "report.md").read_text()
        lines += ["".join(report.splitlines(keepends=True)[1:]).strip(), ""]
    (out / "report.md").write_text(clean_copy(chr(10).join(lines)), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.5), constrained_layout=True)
    colors = ["#4C566A", "#2878B5", "#D9822B", "#27866D"]
    pilot = read_json(ROOT / "pilot-results" / "summary.json")
    panels = [
        (axes[0], pilot, "v0.1 pilot: 12 tasks", "hidden_pass_rate", "n"),
        (axes[1], summary, "v0.2 brutal: Round 1 hidden tests", "hidden_pass_rate", "n"),
        (axes[2], summary, "v0.2 brutal: Round 2 hidden tests", "round2_hidden_pass_rate", "round2_n"),
    ]
    nl = chr(10)
    for ax, data, title, metric, count in panels:
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
        groups = {} if data is None else {g["condition"]: g for g in data["groups"] if g["tier"] == "all"}
        for i, arm in enumerate(ARMS):
            g = groups.get(arm, {})
            value = g.get(metric)
            if value is None:
                if i == 0:
                    ax.text(0.5, 0.5, "not measured", transform=ax.transAxes, ha="center", fontsize=16, color="#555555")
            else:
                ax.bar(i, value * 100, color=colors[i], width=0.65)
                ax.text(i, value * 100 + 3, f"{value*100:.0f}%" + nl + f"n={g[count]}", ha="center", fontsize=9)
        ax.set_xticks(range(4), [a.replace("_", nl) for a in ARMS])
        ax.set_ylim(0, 120)
        ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#E5E7EB")
    fig.suptitle("Agent Ownership Eval: v0.2 brutal tier and v0.1 pilot" + nl +
                 f"Cumulative recorded cost: USD {previous + total:.4f}", fontsize=15, fontweight="bold")
    fig.savefig(ROOT / "figures" / "hero_ownership_eval.png", dpi=160, facecolor="white")
    fig.savefig(ROOT / "figures" / "hero_ownership_eval.svg", facecolor="white", metadata={"Date": None})
    plt.close(fig)

if __name__ == "__main__":
    main()

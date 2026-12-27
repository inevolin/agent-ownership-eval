from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .util import TIERS, clean_copy

COLORS = ["#4C566A", "#2878B5", "#D9822B", "#27866D", "#8A5AA8", "#B04A5A"]

def generate_charts(summary, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "svg.fonttype": "none",
        "axes.formatter.useoffset": False,
    })
    fig, axes = plt.subplots(2, 2, figsize=(15, 10), constrained_layout=True)
    lookup = {(g["condition"], g["tier"]): g for g in summary["groups"]}
    arms = summary["arms"]
    panels = [
        ("Round 1 hidden-test pass rate", "hidden_pass_rate", "n", True),
        ("Round 2 inherited-code pass rate", "round2_hidden_pass_rate", "round2_n", True),
        ("Round 2 mean token usage", "round2_mean_tokens", "round2_n", False),
        ("Blind PR win rate (secondary)", "judge_win_rate", "judge_n", True),
    ]
    tiers = [tier for tier in TIERS if tier != "brutal"]
    if any(g.get("tier") == "brutal" and g.get("n") for g in summary["groups"]):
        tiers = ["brutal"]
    for ax, (title, metric, count, percentage) in zip(axes.flat, panels):
        ax.set_title(title, loc="left", fontsize=13, fontweight="bold", pad=12)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#E5E7EB", linewidth=0.8)
        width = 0.8 / max(1, len(arms))
        available = False
        maximum = 0
        for i, arm in enumerate(arms):
            xs, ys = [], []
            for j, tier in enumerate(tiers):
                g = lookup.get((arm, tier), {})
                value = g.get(metric)
                x = j - 0.4 + width * (i + 0.5)
                if value is None:
                    continue
                available = True
                y = value * 100 if percentage else value
                maximum = max(maximum, y)
                ax.bar(x, y, width=width * 0.86, color=COLORS[i % len(COLORS)], label=arm)
                label = f"{y:.0f}%" if percentage else f"{y / 1000:.1f}k" if y >= 1000 else f"{y:.0f}"
                ax.annotate(label + f"\nn={g[count]}", (x, y), xytext=(0, 4),
                            textcoords="offset points", ha="center", va="bottom",
                            fontsize=7.5, linespacing=1.1)
            # Ensure legend entries exist even if a series has no data.
        ax.set_xticks(range(len(tiers)), [t.capitalize() for t in tiers])
        ax.set_xlim(-0.5, len(tiers) - 0.5)
        if percentage:
            ax.set_ylim(0, 125)
            ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        else:
            ax.set_ylim(0, maximum * 1.3 if maximum else 1)
            ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        if not available:
            ax.text(0.5, 0.5, "not measured", transform=ax.transAxes,
                    ha="center", va="center", fontsize=16, color="#555555")
            ax.set_axisbelow(True)

    from matplotlib.patches import Patch
    handles = [Patch(facecolor=COLORS[i % len(COLORS)], label=clean_copy(arm)) for i, arm in enumerate(arms)]
    fig.legend(handles=handles, loc="outside lower center", ncol=min(4, len(handles)), frameon=False)
    title = "Agent Ownership Eval: " + summary.get("study", "v0.1 pilot")
    if summary["mock"]:
        title += " (mock data, not live results)"
    elif not summary["measured"]:
        title += " (not measured)"
    cost = summary.get("total_cost_usd")
    subtitle = "Total recorded cost: " + ("not measured" if cost is None else f"USD {cost:.4f}")
    fig.suptitle(title + "\n" + subtitle, fontsize=16, fontweight="bold")
    fig.savefig(output / "hero.png", dpi=160, facecolor="white")
    fig.savefig(output / "hero.svg", facecolor="white", metadata={"Date": None})
    plt.close(fig)
    return output / "hero.png"

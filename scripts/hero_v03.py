"""Hero chart for the v0.3 frontier DOs and DON'Ts results."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent.parent
BG = "#FAFBFC"
INK = "#0F172A"
MUTED = "#475569"
GRID = "#E2E8F0"
DO = "#0072B2"
DONT = "#D55E00"
NEUTRAL = "#6B7280"
ASTRA = "#009E73"
NL = chr(10)

for folder in ("/usr/share/fonts/truetype/sand-box/custom/Source Sans Pro", "/usr/share/fonts/truetype/lato"):
    if Path(folder).is_dir():
        for font in Path(folder).glob("*.ttf"):
            font_manager.fontManager.addfont(str(font))
available = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ("Source Sans Pro", "Lato", "DejaVu Sans") if f in available), "DejaVu Sans")
plt.rcParams.update({
    "font.family": FONT,
    "svg.fonttype": "path",
    "svg.hashsalt": "agent-ownership-eval-v03",
    "axes.unicode_minus": False,
})

ARMS = ["B_ownership", "C_affective", "D_combined", "E_defensive", "F_minimal_diff", "G_emphatic_allcaps"]
LABELS = ["B ownership", "C step back", "D both", "E defensive", "F minimal diff", "G emphatic"]
SIGNAL = {
    "B_ownership": "INCONCLUSIVE",
    "C_affective": "INCONCLUSIVE",
    "D_combined": "INCONCLUSIVE",
    "E_defensive": "DON'T",
    "F_minimal_diff": "DO",
    "G_emphatic_allcaps": "INCONCLUSIVE",
}
COLOR = {"DO": DO, "DON'T": DONT, "INCONCLUSIVE": NEUTRAL}


def save(fig, name):
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / (name + ".png"), dpi=200, facecolor=BG)
    fig.savefig(out / (name + ".svg"), facecolor=BG, metadata={"Date": None})
    svg = out / (name + ".svg")
    svg.write_text(NL.join(line.rstrip() for line in svg.read_text().splitlines()) + NL, encoding="utf-8")
    plt.close(fig)


def main():
    summary = json.loads((ROOT / "v03-results/summary.json").read_text())
    grok = summary["models"]["xai/grok-4.7"]
    comps = grok["comparisons_vs_A_baseline"]
    arms = grok["arms"]

    fig = plt.figure(figsize=(14.2, 11.6), facecolor=BG)
    fig.add_artist(Rectangle((0.05, 0.955), 0.048, 0.006, transform=fig.transFigure, color=INK))
    fig.text(0.05, 0.928, "AGENT OWNERSHIP EVAL  ·  v0.3", fontsize=13, weight="bold", color=MUTED)
    fig.text(0.05, 0.888, "Can you prompt an AI agent to care about maintainability?", fontsize=26, weight="bold", color=INK)
    fig.text(0.05, 0.856, "127 frontier cells   |   grok-4.7: 9 tasks, 63 cells, 7 arms   |   gpt-6.3-astra: 16 tasks, 64 cells, arms A to D",
             fontsize=13.5, color=MUTED)

    # Left: Round 2 token change vs baseline
    ax = fig.add_axes([0.20, 0.40, 0.34, 0.38])
    ax.set_facecolor(BG)
    ys = list(range(len(ARMS)))[::-1]
    for y, arm in zip(ys, ARMS):
        d = comps[arm]["round2_token_pct_delta"]
        est = d["estimate"] * 100
        lo = d["ci_low"] * 100
        hi = d["ci_high"] * 100
        color = COLOR[SIGNAL[arm]]
        ax.plot([lo, hi], [y, y], color=color, lw=2.2, solid_capstyle="round", zorder=3)
        ax.plot([lo, lo], [y - 0.12, y + 0.12], color=color, lw=2.0, zorder=3)
        ax.plot([hi, hi], [y - 0.12, y + 0.12], color=color, lw=2.0, zorder=3)
        ax.scatter([est], [y], s=78, color=color, zorder=4, edgecolors="white", linewidths=0.6)
        label = f"{est:+.1f}%"
        if est >= 0:
            ax.text(hi + 3.0, y, label, va="center", ha="left", fontsize=12.5, color=color, weight="bold")
        else:
            ax.text(lo - 3.0, y, label, va="center", ha="right", fontsize=12.5, color=color, weight="bold")
    ax.axvline(0, color="#94A3B8", lw=1.1, zorder=2)
    ax.set_yticks(ys, LABELS, fontsize=13, color=INK)
    ax.set_xlim(-78, 128)
    ax.set_ylim(-0.7, 5.7)
    ax.set_xticks([-60, -40, -20, 0, 20, 40, 60, 80, 100], ["-60%", "-40%", "-20%", "0", "+20%", "+40%", "+60%", "+80%", "+100%"])
    ax.tick_params(axis="x", length=0, colors=MUTED, labelsize=11.5, pad=6)
    ax.tick_params(axis="y", length=0, pad=8)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(axis="x", color=GRID, lw=0.9, zorder=0)
    ax.set_axisbelow(True)
    fig.text(0.05, 0.812, "01", fontsize=13, weight="bold", color="#64748B")
    fig.text(0.078, 0.810, "Round 2 tokens vs plain prompt", fontsize=18, weight="bold", color=INK)
    fig.text(0.078, 0.788, "grok-4.7, 9 tasks. Bars are 95% task-clustered bootstrap intervals.", fontsize=12.2, color=MUTED)

    # Right: Round 2 OES
    ax2 = fig.add_axes([0.66, 0.40, 0.29, 0.38])
    ax2.set_facecolor(BG)
    oes_arms = ["A_baseline"] + ARMS
    oes_labels = ["A plain"] + LABELS
    oes_vals = [arms[a]["round2_oes_mean"] for a in oes_arms]
    oes_colors = ["#334155"] + [COLOR[SIGNAL[a]] for a in ARMS]
    ypos = list(range(len(oes_arms)))[::-1]
    ax2.barh(ypos, oes_vals, color=oes_colors, height=0.62, zorder=3)
    for y, v in zip(ypos, oes_vals):
        ax2.text(v + 0.08, y, f"{v:.2f}", va="center", ha="left", fontsize=12.5, color=INK, weight="bold")
    ax2.set_yticks(ypos, oes_labels, fontsize=13, color=INK)
    ax2.set_xlim(0, 4.3)
    ax2.set_ylim(-0.7, 6.7)
    ax2.set_xticks([0, 1, 2, 3, 4])
    ax2.tick_params(axis="x", length=0, colors=MUTED, labelsize=11.5, pad=6)
    ax2.tick_params(axis="y", length=0, pad=8)
    for sp in ax2.spines.values():
        sp.set_visible(False)
    ax2.grid(axis="x", color=GRID, lw=0.9, zorder=0)
    ax2.set_axisbelow(True)
    fig.text(0.60, 0.812, "02", fontsize=13, weight="bold", color="#64748B")
    fig.text(0.628, 0.810, "Round 2 over-engineering", fontsize=18, weight="bold", color=INK)
    fig.text(0.628, 0.788, "OES: changed lines / reference changed lines. 1.0 = reference size.", fontsize=12.2, color=MUTED)

    # Bottom: Round 2 pass rates
    ax3 = fig.add_axes([0.12, 0.075, 0.80, 0.22])
    ax3.set_facecolor(BG)
    grok_pass = [arms[a]["round2_pass_rate"] * 100 for a in ["A_baseline"] + ARMS]
    # Astra across all 16 tasks, arms A-D only. E-G not measured.
    astra_pass = [100.0, 93.75, 100.0, 100.0, None, None, None]
    labels = ["A plain", "B ownership", "C step back", "D both", "E defensive", "F minimal diff", "G emphatic"]
    import numpy as np
    x = np.arange(len(labels))
    w = 0.36
    ax3.bar(x - w / 2, grok_pass, width=w, color="#334155", label="grok-4.7, 9 tasks", zorder=3)
    astra_x = [i + w / 2 for i, v in enumerate(astra_pass) if v is not None]
    astra_v = [v for v in astra_pass if v is not None]
    ax3.bar(astra_x, astra_v, width=w, color=ASTRA, label="gpt-6.3-astra, 16 tasks", zorder=3)
    for i, v in enumerate(grok_pass):
        ax3.text(i - w / 2, v + 2.2, f"{v:.0f}%", ha="center", va="bottom", fontsize=11.5, color=INK, weight="bold")
    for i, v in enumerate(astra_pass):
        if v is None:
            ax3.text(i + w / 2, 4, "not measured", ha="center", va="bottom", fontsize=10.5, color=MUTED, rotation=90)
        else:
            txt = "93.8%" if abs(v - 93.75) < 0.01 else f"{v:.0f}%"
            ax3.text(i + w / 2, v + 2.2, txt, ha="center", va="bottom", fontsize=11.5, color=INK, weight="bold")
    ax3.set_ylim(0, 128)
    ax3.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax3.set_xticks(x, labels, fontsize=12.5, color=INK)
    ax3.tick_params(axis="both", length=0, colors=MUTED, labelsize=11.5, pad=6)
    ax3.tick_params(axis="x", colors=INK)
    for sp in ax3.spines.values():
        sp.set_visible(False)
    ax3.grid(axis="y", color=GRID, lw=0.9, zorder=0)
    ax3.set_axisbelow(True)
    leg = ax3.legend(frameon=False, fontsize=12, loc="lower right", ncol=2, bbox_to_anchor=(1.0, 1.01))
    for t in leg.get_texts():
        t.set_color(INK)
    fig.text(0.05, 0.335, "03", fontsize=13, weight="bold", color="#64748B")
    fig.text(0.078, 0.333, "Round 2 hidden-test pass rate", fontsize=18, weight="bold", color=INK)
    fig.text(0.078, 0.313, "No prompt raised the Round 2 pass rate. Astra B failed 1 of 16 tasks.",
             fontsize=12.2, color=MUTED)

    # verdict chips
    fig.text(0.05, 0.028, "grok-4.7 verdicts:   F minimal diff  DO,  -24.8% Round 2 tokens, p = 0.004      E defensive  DON'T,  Round 2 OES 3.19 vs 1.50, +28.1% Round 2 tokens      B, C, D, G  INCONCLUSIVE",
             fontsize=11.6, color=INK)
    save(fig, "hero_ownership_eval")
    print("wrote figures/hero_ownership_eval.png and .svg")


if __name__ == "__main__":
    main()

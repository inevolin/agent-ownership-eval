import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

ROOT = Path(__file__).resolve().parent.parent
ARMS = ["A_baseline", "B_ownership", "C_affective", "D_combined"]
COLORS = ["#475569", "#DC2626", "#D97706", "#059669"]
BG = "#FAFBFC"
INK = "#0F172A"
MUTED = "#475569"
GRID = "#E2E8F0"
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
    "svg.hashsalt": "agent-ownership-eval",
    "axes.unicode_minus": False,
})

def load(path):
    return json.loads((ROOT / path).read_text())

def group(summary, arm, tier="all"):
    return next(g for g in summary["groups"] if g["condition"] == arm and g["tier"] == tier)

def save(fig, name):
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / (name + ".png"), dpi=300, facecolor=BG)
    fig.savefig(out / (name + ".svg"), facecolor=BG, metadata={"Date": None})
    svg = out / (name + ".svg")
    svg.write_text(NL.join(line.rstrip() for line in svg.read_text().splitlines()) + NL, encoding="utf-8")
    plt.close(fig)

def style(ax):
    ax.set_facecolor(BG)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(axis="both", length=0, colors=MUTED, labelsize=13, pad=8)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, linewidth=0.9)

def hero():
    v1 = load("pilot-results/summary.json")
    v2 = load("v02-results/summary.json")
    total = float(load("pilot-results/budget.json")["spent_usd"]) + float(load("v02-results/budget.json")["spent_usd"])
    tasks = group(v1, ARMS[0])["n"] + group(v2, ARMS[0])["n"]

    fig = plt.figure(figsize=(14, 13.4), facecolor=BG)
    fig.add_artist(Rectangle((0.055, 0.962), 0.055, 0.005, transform=fig.transFigure, color=INK))
    fig.text(0.055, 0.936, "AGENT OWNERSHIP EVAL", fontsize=13, weight="bold", color=MUTED)
    fig.text(0.055, 0.892, "Can you prompt an AI agent to care about maintainability?", fontsize=25.5, weight="bold", color=INK)
    fig.text(0.055, 0.858, f"openai/gpt-6.3-astra  |  {tasks} measured tasks across v0.1 + v0.2  |  4 arms  |  Round 1 + Round 2  |  USD {total:.2f} total recorded spend",
             fontsize=13.5, color=MUTED)
    for i, arm in enumerate(ARMS):
        x = 0.055 + i * 0.225
        fig.add_artist(Rectangle((x, 0.817), 0.014, 0.013, transform=fig.transFigure, color=COLORS[i]))
        fig.text(x + 0.022, 0.8235, arm, fontsize=14, color=INK, va="center")

    positions = [
        [0.085, 0.465, 0.385, 0.245],
        [0.565, 0.465, 0.385, 0.245],
        [0.085, 0.095, 0.385, 0.245],
        [0.565, 0.095, 0.385, 0.245],
    ]
    titles = [
        ("01", "Round 2 hidden tests", "v0.2 brutal tier, 4 measured tasks"),
        ("02", "Round 2 tokens on Hard tasks", "v0.1 pilot, 4 Hard tasks; lower is better"),
        ("03", "Blind PR wins against baseline", "v0.1 pilot, 24 judge verdicts per treatment"),
        ("04", "Round 1 hidden tests", "All four arms passed every Round 1 task"),
    ]
    for (num, title, sub), pos in zip(titles, positions):
        x = pos[0] - 0.03
        y = pos[1] + pos[3]
        fig.text(x, y + 0.047, num, fontsize=13, weight="bold", color="#64748B")
        fig.text(x + 0.032, y + 0.045, title, fontsize=19, weight="bold", color=INK)
        fig.text(x + 0.032, y + 0.021, sub, fontsize=13, color=MUTED)

    axes = [fig.add_axes(p) for p in positions]
    for ax in axes:
        style(ax)

    labels4 = ["A baseline", "B ownership", "C affective", "D combined"]

    def bars(ax, values, labels, ymax):
        ax.bar(range(4), values, width=0.58, color=COLORS, zorder=3)
        ax.set_xlim(-0.55, 3.45)
        ax.set_ylim(0, ymax)
        ax.set_xticks(range(4), labels4)
        for i, (v, label) in enumerate(zip(values, labels)):
            ax.text(i, v - ymax * 0.035, label, ha="center", va="top", fontsize=14,
                    weight="bold", color="white", zorder=5)

    def callout(ax, text, xy, xytext, color):
        ax.annotate(text, xy=xy, xytext=xytext, textcoords="axes fraction",
                    ha="center", va="center", fontsize=13.5, weight="bold", color=color,
                    linespacing=1.3,
                    bbox=dict(boxstyle="round,pad=0.4,rounding_size=0.15", facecolor=BG, edgecolor="none"),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=1.6, shrinkA=4, shrinkB=3),
                    zorder=8)

    ax = axes[0]
    vals = [group(v2, a)["round2_hidden_pass_rate"] * 100 for a in ARMS]
    bars(ax, vals, [f"{v:.0f}%" for v in vals], 160)
    ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    callout(ax, "Only test failure across 16 tasks:" + NL + "B_ownership Round 2 (75%)",
            (1, 76), (0.5, 0.89), "#B91C1C")

    ax = axes[1]
    tokens = [group(v1, a, "hard")["round2_total_tokens"] for a in ARMS]
    bars(ax, [t / 1000 for t in tokens], [f"{t/1000:.1f}k" for t in tokens], 330)
    ax.set_yticks([0, 50, 100, 150, 200, 250], ["0", "50k", "100k", "150k", "200k", "250k"])
    change = (tokens[3] / tokens[0] - 1) * 100
    callout(ax, f"{change:.1f}% Round 2 tokens on Hard tasks" + NL + "(D_combined vs baseline)",
            (3, tokens[3] / 1000 + 1), (0.60, 0.89), "#047857")

    ax = axes[2]
    wins = [group(v1, a)["judge_wins"] for a in ARMS[1:]]
    counts = [group(v1, a)["judge_n"] for a in ARMS[1:]]
    ax.bar(range(3), wins, width=0.52, color=COLORS[1:], zorder=3)
    ax.set_xlim(-0.55, 2.55)
    ax.set_ylim(0, 10)
    ax.set_yticks([0, 2, 4, 6, 8])
    ax.set_xticks(range(3), labels4[1:])
    for i, (w, n) in enumerate(zip(wins, counts)):
        if w:
            ax.text(i, w - 0.3, f"{w}/{n}", ha="center", va="top", fontsize=14, weight="bold", color="white", zorder=5)
        else:
            ax.text(i, 0.25, f"{w}/{n}", ha="center", va="bottom", fontsize=14, weight="bold", color=COLORS[1], zorder=5)
    callout(ax, "0 / 24 blind PR wins for" + NL + "B_ownership alone (v0.1)",
            (0, 1.25), (0.40, 0.88), "#B91C1C")

    ax = axes[3]
    width = 0.34
    for i, a in enumerate(ARMS):
        p1 = group(v1, a)["hidden_pass_rate"] * 100
        p2 = group(v2, a)["hidden_pass_rate"] * 100
        ax.bar(i - width / 2, p1, width=width * 0.9, color=COLORS[i], zorder=3)
        ax.bar(i + width / 2, p2, width=width * 0.9, color=BG, edgecolor=COLORS[i], linewidth=1.8, hatch="///", zorder=3)
    ax.set_xlim(-0.55, 3.45)
    ax.set_ylim(0, 160)
    ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_xticks(range(4), labels4)
    ax.text(0.5, 0.89, "Solid: v0.1, 12/12 per arm" + NL + "Hatched: v0.2, 4/4 per arm",
            transform=ax.transAxes, ha="center", va="center", fontsize=13.5, color=INK, linespacing=1.4)

    fig.add_artist(plt.Line2D([0.055, 0.95], [0.043, 0.043], transform=fig.transFigure, color=GRID, lw=1))
    fig.text(0.055, 0.022, "v0.1: all arms also passed 12/12 Round 2 tasks.   v0.2: two additional tasks were not measured officially after the budget stop.",
             fontsize=11.5, color=MUTED)
    fig.text(0.95, 0.022, "nevolin.be", fontsize=11.5, color=MUTED, ha="right")
    save(fig, "hero_ownership_eval")

def protocol():
    fig = plt.figure(figsize=(14, 8.6), facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1400)
    ax.set_ylim(0, 860)
    ax.axis("off")

    ax.add_patch(Rectangle((77, 810), 77, 5, color=INK))
    ax.text(77, 765, "AGENT OWNERSHIP EVAL", fontsize=13, weight="bold", color=MUTED)
    ax.text(77, 710, "Four starting conditions. One neutral maintainer.", fontsize=30, weight="bold", color=INK)
    ax.text(77, 670, "The second agent sees only the inherited code and the new requirement.", fontsize=16, color=MUTED)

    def box(x, y, w, h, fill="white", edge=GRID, lw=1.2):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=12",
                                   facecolor=fill, edgecolor=edge, linewidth=lw))

    def arrow(x1, y1, x2, y2, color="#94A3B8"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=17,
                                    linewidth=1.6, color=color, shrinkA=0, shrinkB=0))

    headings = [(77, "1", "Four arms"), (405, "2", "Round 1 coding"),
                (733, "3", "Round 2 handoff"), (1061, "4", "Evaluation")]
    for x, n, title in headings:
        ax.text(x, 605, n, fontsize=14, weight="bold", color="#64748B", va="center")
        ax.text(x + 28, 605, title, fontsize=19, weight="bold", color=INK, va="center")

    arms = [
        ("A_baseline", "Strong baseline prompt"),
        ("B_ownership", "Ownership framing"),
        ("C_affective", "Recovery state machine"),
        ("D_combined", "Ownership + recovery"),
    ]
    for i, (name, desc) in enumerate(arms):
        y = 480 - i * 112
        box(77, y, 260, 88)
        ax.add_patch(Rectangle((77, y + 12), 6, 64, color=COLORS[i]))
        ax.text(101, y + 54, name, fontsize=16, weight="bold", color=INK, va="center")
        ax.text(101, y + 27, desc, fontsize=13.5, color=MUTED, va="center")
        ax.plot([337, 365], [y + 44, y + 44], color="#CBD5E1", lw=1.4, zorder=0)
    ax.plot([365, 365], [188, 524], color="#CBD5E1", lw=1.4, zorder=0)
    arrow(365, 356, 405, 356)

    box(405, 144, 260, 392)
    ax.text(429, 490, "Solve the initial task", fontsize=16.5, weight="bold", color=INK)
    for j, (a, b) in enumerate([
        ("Same model", "gpt-6.3-astra"),
        ("Same tools", "Read, edit, run tests"),
        ("Same limits", "Turns and tokens"),
        ("Separate runs", "Fresh copy for each arm"),
    ]):
        y = 430 - j * 72
        ax.text(429, y, a, fontsize=15, weight="bold", color=INK)
        ax.text(429, y - 25, b, fontsize=13.5, color=MUTED)

    arrow(665, 356, 733, 356)

    box(733, 144, 260, 392, fill="#F1F5F9")
    ax.text(757, 490, "Inherit the code", fontsize=16.5, weight="bold", color=INK)
    for j, (a, b) in enumerate([
        ("Fresh agent", "No previous conversation"),
        ("Neutral prompt", "A_baseline for every run"),
        ("New requirement", "Hidden until Round 2"),
        ("Preserve behavior", "Check for regressions"),
    ]):
        y = 430 - j * 72
        ax.text(757, y, a, fontsize=15, weight="bold", color=INK)
        ax.text(757, y - 25, b, fontsize=13.5, color=MUTED)

    arrow(993, 450, 1061, 450)

    box(1061, 365, 262, 171, fill="#0F172A", edge="#0F172A")
    ax.text(1083, 498, "FIRST", fontsize=12, weight="bold", color="#CBD5E1")
    ax.text(1083, 463, "Hidden tests", fontsize=18, weight="bold", color="white")
    ax.text(1083, 426, "Deterministic checks", fontsize=13.5, color="#E2E8F0")
    ax.text(1083, 400, "Both rounds + regressions", fontsize=13.5, color="#E2E8F0")

    arrow(1192, 365, 1192, 337)

    box(1061, 144, 262, 193)
    ax.text(1083, 303, "SECOND", fontsize=12, weight="bold", color="#64748B")
    ax.text(1083, 270, "Blind PR review", fontsize=18, weight="bold", color=INK)
    ax.text(1083, 235, "Round 1 code, both orders", fontsize=13.5, color=MUTED)
    ax.text(1083, 202, "gpt-6.3-astra", fontsize=13.5, color=INK)
    ax.text(1083, 176, "gemini-4-hydrogen", fontsize=13.5, color=INK)

    ax.plot([77, 1323], [88, 88], color=GRID, lw=1)
    ax.text(77, 52, "Each arm runs separately. Judges do not see which arm wrote the code.", fontsize=13.5, color=MUTED)
    ax.text(1323, 52, "nevolin.be", fontsize=13.5, color=MUTED, ha="right")
    save(fig, "protocol_round2")

if __name__ == "__main__":
    hero()
    protocol()

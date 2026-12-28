"""Simple editorial figures for the prompt DOs and DON'Ts README.

Writes figures/hero_prompt_dos_and_donts.{png,svg} and figures/how_the_test_works.{png,svg}.
Numbers for the hero chart are read from v03-results/summary.json (grok-4.7).
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parent.parent
BG = "#FFFFFF"
INK = "#111827"
MUTED = "#6B7280"
GRID = "#EEF0F3"
AXIS = "#9CA3AF"
GREEN = "#0E9F6E"
GREEN_BG = "#E3F6EE"
CORAL = "#E0524D"
CORAL_BG = "#FCEAE9"
GRAY = "#B8BFC9"
GRAY_BG = "#F1F3F5"
NL = chr(10)

for folder in ("/usr/share/fonts/truetype/sand-box/custom/Source Sans Pro",):
    if Path(folder).is_dir():
        for font in Path(folder).glob("*.ttf"):
            font_manager.fontManager.addfont(str(font))
available = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ("Source Sans Pro", "DejaVu Sans") if f in available), "DejaVu Sans")
plt.rcParams.update({
    "font.family": FONT,
    "svg.fonttype": "path",
    "svg.hashsalt": "agent-prompt-dos-and-donts",
    "axes.unicode_minus": False,
})


def save(fig, name):
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / (name + ".png"), dpi=240, facecolor=BG)
    fig.savefig(out / (name + ".svg"), facecolor=BG, metadata={"Date": None})
    svg = out / (name + ".svg")
    svg.write_text(NL.join(line.rstrip() for line in svg.read_text().splitlines()) + NL, encoding="utf-8")
    plt.close(fig)


def pill(fig, x, y, text, fg, bg, fontsize=12.5, pad_x=0.011, height=0.036):
    """Draw a rounded pill centered at (x, y) in figure coordinates. Returns half width."""
    width = pad_x * 2 + len(text) * fontsize * 0.00062 * 1.0
    # width estimate refined below using renderer
    patch = FancyBboxPatch((x, y), 0.001, 0.001, boxstyle="round,pad=0,rounding_size=0.012",
                           transform=fig.transFigure, fc=bg, ec="none", zorder=3)
    fig.add_artist(patch)
    t = fig.text(x, y, text, ha="center", va="center", fontsize=fontsize, weight="bold", color=fg, zorder=4)
    fig.canvas.draw()
    bb = t.get_window_extent(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted())
    w = bb.width + pad_x * 2
    h = height
    patch.set_bounds(x - w / 2, y - h / 2, w, h)
    return w / 2


# (arm key or None, label, kind, note)
ROWS = [
    ("F_minimal_diff", "Minimal change", "do", "25% less follow-up work"),
    ("G_emphatic_allcaps", "ALL-CAPS rules", "neutral", "only broken old test"),
    ("D_combined", "Ownership + Step back", "neutral", ""),
    ("B_ownership", "Ownership", "neutral", ""),
    ("C_affective", "Step back", "neutral", ""),
    (None, "Plain prompt", "baseline", "starting point"),
    ("E_defensive", "Defensive rules", "dont", "+28% more work, 3x bigger code"),
]
COLOR = {"do": GREEN, "dont": CORAL, "neutral": GRAY, "baseline": AXIS}
BADGE = {"do": ("DO", GREEN, GREEN_BG), "dont": ("DON'T", CORAL, CORAL_BG),
         "neutral": ("No clear gain", MUTED, GRAY_BG), "baseline": ("Baseline", MUTED, GRAY_BG)}


def hero():
    summary = json.loads((ROOT / "v03-results/summary.json").read_text())
    comps = summary["models"]["xai/grok-4.7"]["comparisons_vs_A_baseline"]

    fig = plt.figure(figsize=(13.0, 8.6), facecolor=BG)
    fig.text(0.06, 0.925, "AI Coding Agent Prompts: Tested DOs and DON'Ts", fontsize=27, weight="bold", color=INK)
    fig.text(0.06, 0.872, "Follow-up work needed by a fresh AI to add a new feature", fontsize=15, color=MUTED)
    fig.text(0.06, 0.838, "(grok-4.7, 9 coding tasks; same null pattern on gpt-6.3-astra)", fontsize=15, color=MUTED)

    ax = fig.add_axes([0.255, 0.13, 0.36, 0.64])
    ax.set_facecolor(BG)
    n = len(ROWS)
    ys = list(range(n))[::-1]
    values = []
    for y, (arm, label, kind, note) in zip(ys, ROWS):
        v = 0.0 if arm is None else comps[arm]["round2_token_pct_delta"]["estimate"] * 100
        values.append(v)
        color = COLOR[kind]
        if arm is None:
            ax.plot([0], [y], marker="o", ms=9, color=AXIS, zorder=4)
        else:
            ax.barh(y, v, height=0.56, color=color, zorder=3)
        txt = "0%" if arm is None else f"{v:+.1f}%"
        tcolor = INK if kind in ("do", "dont") else MUTED
        if v < 0:
            ax.text(v - 1.4, y, txt, va="center", ha="right", fontsize=14, weight="bold", color=tcolor)
        else:
            ax.text(v + 1.4, y, txt, va="center", ha="left", fontsize=14, weight="bold", color=tcolor)

    ax.axvline(0, color=AXIS, lw=1.2, zorder=2)
    ax.set_yticks(ys, [r[1] for r in ROWS], fontsize=15.5, color=INK)
    for tick, row in zip(ax.get_yticklabels(), ROWS):
        if row[2] in ("do", "dont"):
            tick.set_fontweight("bold")
    ax.set_xlim(-40, 44)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xticks([-30, -20, -10, 0, 10, 20, 30], ["-30%", "-20%", "-10%", "0%", "+10%", "+20%", "+30%"])
    ax.tick_params(axis="x", length=0, colors=MUTED, labelsize=12, pad=8)
    ax.tick_params(axis="y", length=0, pad=12)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(axis="x", color=GRID, lw=1.0, zorder=0)
    ax.set_axisbelow(True)

    # zero-line caption
    top_disp = ax.transData.transform((0, n - 0.45))
    top_fig = fig.transFigure.inverted().transform(top_disp)
    fig.text(top_fig[0], 0.785, "Plain prompt", ha="center", va="bottom", fontsize=11.5, color=MUTED)

    # right-hand badges and notes, aligned to each row
    badge_x = 0.715
    for y, (arm, label, kind, note) in zip(ys, ROWS):
        yc = fig.transFigure.inverted().transform(ax.transData.transform((0, y)))[1]
        text, fg, bg = BADGE[kind]
        half = pill(fig, badge_x, yc, text, fg, bg)
        if note:
            ncol = INK if kind in ("do", "dont") else MUTED
            fig.text(badge_x + half + 0.014, yc, note, ha="left", va="center", fontsize=13,
                     color=ncol, style="italic" if kind == "neutral" else "normal",
                     weight="bold" if kind in ("do", "dont") else "normal")

    fig.text(0.06, 0.045, "127 frontier runs total (63 on grok-4.7, 64 on gpt-6.3-astra). No prompt improved test pass rate over a plain prompt.   |   nevolin.be",
             fontsize=11.5, color=MUTED)
    save(fig, "hero_prompt_dos_and_donts")
    print("wrote figures/hero_prompt_dos_and_donts.png and .svg", [round(v, 1) for v in values])


CARDS = [
    ("01", "Step 1: AI writes code", ["Solves a real coding task", "using 1 of 7 prompt styles"]),
    ("02", "Step 2: Fresh AI extends it", ["A brand-new AI opens the code", "with a plain prompt and adds a feature"]),
    ("03", "What we measure", ["Follow-up work (tokens),", "code bloat, and broken old tests"]),
]
ACCENT = ["#2563EB", "#2563EB", "#0E9F6E"]


def diagram():
    fig = plt.figure(figsize=(13.0, 5.2), facecolor=BG)
    fig.text(0.045, 0.86, "How the two-step maintainability test works", fontsize=25, weight="bold", color=INK)

    left = 0.045
    gap = 0.045
    width = (1 - 2 * left - 2 * gap) / 3
    bottom = 0.14
    height = 0.56
    for i, ((num, title, lines), accent) in enumerate(zip(CARDS, ACCENT)):
        x = left + i * (width + gap)
        card = FancyBboxPatch((x, bottom), width, height, boxstyle="round,pad=0,rounding_size=0.018",
                              transform=fig.transFigure, fc="#FBFBFC", ec="#E5E7EB", lw=1.4, zorder=2)
        fig.add_artist(card)
        pill(fig, x + 0.036, bottom + height - 0.105, num, accent, "#EAF1FE" if accent == "#2563EB" else GREEN_BG,
             fontsize=13, pad_x=0.010, height=0.062)
        fig.text(x + 0.022, bottom + height - 0.25, title, fontsize=15.0, weight="bold", color=INK, va="center")
        for j, line in enumerate(lines):
            fig.text(x + 0.022, bottom + height - 0.36 - j * 0.075, line, fontsize=12.5, color=MUTED, va="center")
        if i < 2:
            x0 = x + width + 0.012
            x1 = x + width + gap - 0.012
            yc = bottom + height / 2
            arrow = FancyArrowPatch((x0, yc), (x1, yc), transform=fig.transFigure,
                                    arrowstyle="-|>", mutation_scale=18, lw=1.8, color="#9CA3AF")
            arrow.set_zorder(5)
            fig.add_artist(arrow)
    save(fig, "how_the_test_works")
    print("wrote figures/how_the_test_works.png and .svg")


if __name__ == "__main__":
    hero()
    diagram()

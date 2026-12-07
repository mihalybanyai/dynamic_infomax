"""Figure 1: Jeffreys bets on the thick end of the cone; p* does not.

Nature lives on a 26-dimensional cone (one long, resolvable axis; the other directions
thin, tapering to the tip, each half as wide as the last). It sits on the thin half of the
long axis (left) or the thick half (right). An agent models D of its directions and
predicts with a prior; the y-axis is its excess log-loss over knowing nature's law.
Data: experiment 002, tier 2, cells hypercone/nested/D1-D4 (data/fig1.json).
"""

import json

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

import style

style.apply()
d = json.loads((style.DATA / "fig1.json").read_text())
D = d["D"]

fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 52 * style.MM), sharey=True)
fig.subplots_adjust(wspace=0.12)

TITLES = {"thin": "nature on the thin half", "thick": "nature on the thick half"}
ORDER = ("p_U", "p*", "p_J")  # draw the reference first, under the others


def cone_icon(ax, half: str) -> None:
    """A small side view of the cone, tip left, with nature's half filled."""
    ins = ax.inset_axes([0.03, 0.70, 0.26, 0.24])
    tip, base = (0.0, 0.5), (1.0, 0.0)
    ins.add_patch(Polygon([tip, (1, 0), (1, 1)], closed=True, fill=False, lw=0.7,
                          ec=style.MUTED))
    if half == "thin":
        pts = [tip, (0.5, 0.25), (0.5, 0.75)]
    else:
        pts = [(0.5, 0.25), base, (1, 1), (0.5, 0.75)]
    ins.add_patch(Polygon(pts, closed=True, fc="#E8D9C8", ec="none"))
    ins.set_xlim(-0.05, 1.05)
    ins.set_ylim(-0.1, 1.1)
    ins.axis("off")


for ax, half in zip(axes, ("thin", "thick")):
    for p in ORDER:
        s = d[half][p]
        faint = p == "p_U"
        ax.errorbar(D, s["loss"], yerr=s["se"], color=style.COLOR[p],
                    lw=1.0 if faint else 1.6, ms=3.5 if faint else 4.5,
                    marker="o", capsize=0, elinewidth=0.8, zorder=2 if faint else 3)
    ax.set_title(TITLES[half], loc="left", pad=4)
    ax.set_xticks(D)
    ax.set_xlim(0.7, 4.9)
    ax.set_xlabel(r"directions the agent models, $D$")
    cone_icon(ax, half)

axes[0].set_ylim(0, 4.3)
axes[0].set_ylabel("excess log-loss (nats)")

# Direct labels at the right end of each line.
end = {half: {p: d[half][p]["loss"][-1] for p in ORDER} for half in ("thin", "thick")}
axes[0].annotate(style.LABEL["p_J"], (4, end["thin"]["p_J"]), xytext=(6, 0),
                 textcoords="offset points", va="center", color=style.INK)
axes[0].annotate(style.LABEL["p*"], (4, end["thin"]["p*"]), xytext=(6, 5),
                 textcoords="offset points", va="center", color=style.INK)
axes[0].annotate(style.LABEL["p_U"], (4, end["thin"]["p_U"]), xytext=(6, -5),
                 textcoords="offset points", va="center", color=style.MUTED)
axes[1].annotate(style.LABEL["p_J"], (4, end["thick"]["p_J"]), xytext=(6, 0),
                 textcoords="offset points", va="center", color=style.INK)
axes[1].annotate(style.LABEL["p*"], (4, end["thick"]["p*"]), xytext=(6, 0),
                 textcoords="offset points", va="center", color=style.INK)
axes[1].annotate(style.LABEL["p_U"], (4, end["thick"]["p_U"]), xytext=(6, 9),
                 textcoords="offset points", va="center", color=style.MUTED)

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"fig1_jeffreys_bias.{ext}")

"""Figure 4: exp-decay, the same pile-up away from the line where all rates are equal.

Left, top to bottom: the predictions of a sum of D decaying exponentials (2, 3, 4 rates),
all drawn in one plane, the one along which the predictions vary most (the second direction
magnified). The line is where all rates are equal: one exponential, whatever D. Its shaded
part is the few-rates nature of figure 2 (decay times 1 to 5).
  Jeffreys (blue dots: its draws) spreads its mass evenly over the volume of predictions.
  Where two rates coincide, their columns of the Jacobian coincide (models.py, `jacobian`),
  so the volume element vanishes there; with each rate added, more directions pinch shut
  near the line, and Jeffreys' shadow pulls further into the middle.
  p* (rings, area by weight) keeps atoms on the line at every D.
Right: prior mass within one noise unit (sigma_eff, a KL of 1/2 nat) of the shaded part, in
the full prediction space. The decline of Jeffreys' and the flatness of p*'s hold at 1/2
and 2 noise units too; whether the uniform or p* holds more does not.
Data: experiment 002, tier 2, priors of cells exp_decay/base/D1-D4 (data/fig4.json).
"""

import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec

import style

style.apply()
d = json.loads((style.DATA / "fig4.json").read_text())
MAG = 2.5  # the second direction's magnification

fig = plt.figure(figsize=(style.TEXT_WIDTH, 104 * style.MM))
gs = GridSpec(3, 2, figure=fig, width_ratios=[1.75, 1], wspace=0.2, hspace=0.45)


def xy(points) -> tuple[np.ndarray, np.ndarray]:
    P = np.asarray(points)
    return P[:, 0], MAG * P[:, 1]


line, segment = xy(d["line"]), xy(d["segment"])
for i, D in enumerate(("2", "3", "4")):
    ax = fig.add_subplot(gs[i, 0])
    e = d["D"][D]
    # The few-rates nature's part of the line: a band under everything, so the atoms on it
    # stay visible.
    ax.plot(*segment, color=style.FAINT, lw=5.0, alpha=0.8, solid_capstyle="round", zorder=0)
    ax.plot(*line, color=style.INK, lw=0.7, zorder=1)
    X, Y = xy(e["jeffreys"])
    ax.scatter(X, Y, s=0.8, color=style.COLOR["p_J"], alpha=0.55, lw=0, zorder=2)
    X, Y = xy(e["pstar"])
    ax.scatter(X, Y, s=3 + 200 * np.array(e["pstar_weights"]), facecolor="none",
               edgecolor=style.COLOR["p*"], lw=0.6, zorder=4)
    ax.set_aspect("equal")
    ax.axis("off")
    title = f"{D} rates" + ("" if D == "2" else ", in the same plane")
    ax.set_title(title, pad=4)
    if i == 0:
        k = len(segment[0]) // 4
        ax.annotate("all rates equal;\nshaded: the few-rates\nnature of figure 2",
                    (segment[0][k], segment[1][k]), xytext=(-3.6, -0.45), textcoords="data",
                    ha="right", va="center", fontsize=6.5, annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=style.MUTED, lw=0.6, shrinkA=2,
                                    shrinkB=3))
        for k, text, ha, dx in ((0, "fast decay", "right", -0.25), (-1, "no decay", "left", 0.25)):
            ax.text(line[0][k] + dx, line[1][k], text, ha=ha, va="center", fontsize=6.5,
                    color=style.MUTED)
fig.text(0.02, 0.005, f"second direction drawn {MAG:g}× wider than to scale",
         fontsize=6.5, color=style.MUTED)

# Right: mass near the shaded part.
ax = fig.add_subplot(gs[:, 1])
Ds = [int(k) for k in d["D"]]
near = {p: [d["D"][str(k)]["near"][p] for k in Ds] for p in ("p*", "p_J", "p_U")}
ax.plot(Ds, near["p_U"], "--o", ms=4, lw=1.0, color=style.COLOR["p_U"], mec="white",
        mew=0.6, zorder=2)
ax.plot(Ds, near["p_J"], "-o", ms=4.5, lw=1.2, color=style.COLOR["p_J"], mec="white",
        mew=0.6, zorder=3)
ax.plot(Ds, near["p*"], "-o", ms=4.5, lw=1.6, color=style.COLOR["p*"], mec="white",
        mew=0.6, zorder=4)
ax.set_yscale("log", base=2)
ticks = [2.0 ** -k for k in (1, 2, 4, 6, 8)]
ax.set_yticks(ticks, [f"1/{2 ** k}" for k in (1, 2, 4, 6, 8)])
ax.minorticks_off()
ax.set_ylim(2 ** -9, 0.85)
ax.set_xlim(0.7, 4.4)
ax.set_xticks(Ds)
ax.set_xlabel("rates, $D$")
ax.set_title("prior mass within one noise\nunit of the shaded part")
ax.annotate(style.LABEL["p*"], (4, near["p*"][-1]), xytext=(4, 5), textcoords="offset points",
            ha="left", va="bottom")
ax.annotate("uniform", (4, near["p_U"][-1]), xytext=(4, -5), textcoords="offset points",
            ha="left", va="top", color=style.MUTED)
ax.annotate("Jeffreys", (4, near["p_J"][-1]), xytext=(-4, -4), textcoords="offset points",
            ha="right", va="top")

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"fig4_equal_rates.{ext}")

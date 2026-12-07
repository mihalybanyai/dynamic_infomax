"""Figure 2: no prior wins everywhere.

Exp-decay: data are a sum of D decaying exponentials, and the model's parameters are their
rates. Each prior is scored on two kinds of nature: the worlds of the other candidate
priors (x: mean over them) and a nature whose D rates are all equal, so that D - 1 of the
model's directions are idle (y). Each track runs from coarse data to fine
(sigma/sqrt(N) from 0.4 to 0.035). At D = 2 the uniform is best on both axes throughout; at
D = 4 and fine data, p* and the uniform trade one axis for the other, and Jeffreys leaves
the panel. Data: experiment 002, tier 2 (data/fig2.json).
"""

import json

import matplotlib.pyplot as plt
import numpy as np

import style

style.apply()
d = json.loads((style.DATA / "fig2.json").read_text())

YMAX, XMAX = 4.0, 1.95
fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 62 * style.MM), sharex=True,
                         sharey=True)
fig.subplots_adjust(wspace=0.10)

# Direct labels in the right panel, (dx, dy) in points from the fine end; the left panel is
# too crowded near its axis, so it carries the legend instead.
LABEL_OFFSET = {"p*": (6, 0), "p_J": (-6, -1), "p_U": (-6, 0)}


def track(ax, x, y, color, zorder):
    """The path from coarse to fine data: hollow at the coarse end, filled at the fine end.
    Returns where to label it, and the final value if the track leaves the panel."""
    x, y = np.asarray(x), np.asarray(y)
    inside = y <= YMAX
    ax.plot(x[0], y[0], "o", ms=4.5, mfc="white", mec=color, mew=1.2, zorder=zorder + 1)
    if inside.all():
        ax.plot(x, y, color=color, lw=1.2, alpha=0.9, zorder=zorder)
        ax.plot(x[-1], y[-1], "o", ms=5.5, color=color, mec="white", mew=0.6, zorder=zorder + 1)
        return x[-1], y[-1], None
    i = int(np.argmax(~inside))
    t = (YMAX - y[i - 1]) / (y[i] - y[i - 1])
    xe = x[i - 1] + t * (x[i] - x[i - 1])
    ax.plot(np.r_[x[:i], xe], np.r_[y[:i], YMAX], color=color, lw=1.2, zorder=zorder)
    ax.annotate("", xy=(xe, YMAX + 0.05), xytext=(xe - 0.2 * (xe - x[i - 1]), YMAX - 0.2 * (YMAX - y[i - 1])),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2, shrinkA=0, shrinkB=0,
                                mutation_scale=8), annotation_clip=False, zorder=zorder)
    return xe, YMAX, y[-1]


for ax, D in zip(axes, ("2", "4")):
    g = d["D"][D]
    for p, z in (("p_U", 2), ("p_J", 3), ("p*", 4)):
        s = g[p]
        xe, ye, last = track(ax, s["round_robin"], s["few_rates"], style.COLOR[p], z)
        if D == "2":
            continue
        dx, dy = LABEL_OFFSET[p]
        text = style.LABEL[p] if last is None else f"{style.LABEL[p]}, {last:.1f} at the finest"
        ax.annotate(text, (xe, ye), xytext=(dx, dy), textcoords="offset points",
                    ha="left" if dx > 0 else "right", va="center",
                    color=style.MUTED if p == "p_U" else style.INK, annotation_clip=False)
    ax.set_title(f"a model with {D} rates", loc="left", pad=6)
    ax.set_xlim(0, XMAX)
    ax.set_ylim(0, YMAX)
    ax.set_xlabel("excess loss when nature follows\nanother candidate prior (nats)")

# Legend and key in the left panel's empty corner.
handles = [plt.Line2D([], [], color=style.COLOR[p], lw=1.2, marker="o", ms=4.5, mec="white",
                      mew=0.6, label=style.LABEL[p]) for p in ("p*", "p_J", "p_U")]
axes[0].legend(handles=handles, loc="upper right", frameon=False, handlelength=1.8,
               borderaxespad=0.2)
key = axes[0].inset_axes([0.60, 0.04, 0.38, 0.14])
key.plot([0.12, 0.5], [0.5, 0.5], color=style.MUTED, lw=1.0)
key.plot(0.12, 0.5, "o", ms=4.5, mfc="white", mec=style.MUTED, mew=1.2)
key.plot(0.5, 0.5, "o", ms=5.5, color=style.MUTED, mec="white", mew=0.6)
key.text(0.12, 0.05, "coarse", ha="center", va="bottom", fontsize=7, color=style.MUTED)
key.text(0.5, 0.05, "fine", ha="center", va="bottom", fontsize=7, color=style.MUTED)
key.text(0.62, 0.5, "data", ha="left", va="center", fontsize=7, color=style.MUTED)
key.set_xlim(0, 1)
key.set_ylim(0, 1)
key.axis("off")

axes[0].set_ylabel("excess loss when all rates\nare equal (nats)")

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"fig2_no_winner.{ext}")

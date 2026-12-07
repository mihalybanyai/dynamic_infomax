"""Figure 3: volume piles up at the thick end, faster with every thin direction.

Left: the cone of figure 1 with D = 1, 2, 3 directions, in prediction space, thin
directions magnified. Jeffreys spreads its mass evenly over the predictions, i.e. over the
cone's volume (blue dots: its draws); p* puts atoms about one distinguishable prediction
apart along the long axis, on the edges of the cross-section (rings, area by weight).
Right: each prior's mass on the thin half of the long axis. Jeffreys': 2^-D exactly (line;
dots from the builds). p*'s: from the builds, D <= 4 only. Uniform along the long axis: 1/2.
Data: experiment 002, tier 2, priors of cells hypercone/nested/D1-D4 (data/fig3.json).
"""

import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.gridspec import GridSpec

import cone
import style

style.apply()
d = json.loads((style.DATA / "fig3.json").read_text())
assert d["W"] == cone.W and d["falloff"] == cone.FALLOFF

fig = plt.figure(figsize=(style.TEXT_WIDTH, 78 * style.MM))
gs = GridSpec(3, 2, figure=fig, width_ratios=[1.75, 1], wspace=0.28, hspace=0.25,
              height_ratios=[0.45, 1, 1.25])


def draw_shape(ax, D: int, *, top: bool) -> None:
    for e in cone.edges(D):
        X, Y = cone.screen(cone.predict(e))
        ax.plot(X, Y, color=style.MUTED, lw=0.6, zorder=1)
    for e in cone.mid_section(D):
        X, Y = cone.screen(cone.predict(e))
        ax.plot(X, Y, color=style.INK, lw=0.7, ls=(0, (2.5, 1.5)), zorder=4)
    entry = d["D"][str(D)]
    j = np.array(entry["jeffreys_draws"])
    X, Y = cone.screen(cone.predict(j))
    if D == 1:  # a line has no width to scatter in: draw the draws as a rug beneath it
        ax.vlines(X[:300], -2.6, -1.2, color=style.COLOR["p_J"], lw=0.35, alpha=0.6, zorder=2)
        ax.plot([cone.W / 2] * 2, [-2.8, 1.2], color=style.INK, lw=0.7, ls=(0, (2.5, 1.5)),
                zorder=4)
    else:
        ax.scatter(X, Y, s=0.8, color=style.COLOR["p_J"], alpha=0.55, lw=0, zorder=2)
    s = np.array(entry["pstar_states"])
    w = np.array(entry["pstar_weights"])
    X, Y = cone.screen(cone.predict(s))
    ax.scatter(X, Y, s=4 + 300 * w, facecolor="none", edgecolor=style.COLOR["p*"], lw=0.7,
               zorder=3)
    ax.set_aspect("equal")
    ax.set_xlim(-13, cone.W + 7)
    ax.axis("off")
    ax.text(-13, 0, f"$D = {D}$", ha="left", va="center")
    if top:
        ax.text(0, 2.4, "tip", ha="center", va="bottom", fontsize=7, color=style.MUTED)
        ax.text(cone.W, 2.4, "base", ha="center", va="bottom", fontsize=7, color=style.MUTED)
        ax.text(cone.W / 4, 2.4, "thin half", ha="center", va="bottom", fontsize=7,
                color=style.MUTED)
        ax.text(3 * cone.W / 4, 2.4, "thick half", ha="center", va="bottom", fontsize=7,
                color=style.MUTED)


for row, D in enumerate((1, 2, 3)):
    ax = fig.add_subplot(gs[row, 0])
    draw_shape(ax, D, top=row == 0)
    if D == 1:
        ax.set_ylim(-3, 5)
fig.text(0.05, 0.0, f"thin directions drawn {cone.MAG:.0f}× wider than to scale",
         fontsize=6.5, color=style.MUTED)

# Right: mass on the thin half.
ax = fig.add_subplot(gs[:, 1])
Dgrid = np.arange(1, 11)
built = sorted(int(k) for k in d["D"])
share = {p: [d["D"][str(k)]["thin_half"][p] for k in built] for p in ("p*", "p_J")}
ax.plot(Dgrid, 0.5 ** Dgrid, color=style.COLOR["p_J"], lw=1.0, zorder=2)
ax.plot(built, share["p_J"], "o", ms=4.5, color=style.COLOR["p_J"], mec="white", mew=0.6,
        zorder=3)
ax.plot(built, share["p*"], "-o", ms=4.5, lw=1.6, color=style.COLOR["p*"], mec="white",
        mew=0.6, zorder=3)
ax.axhline(0.5, color=style.COLOR["p_U"], lw=1.0, ls=(0, (4, 2)), zorder=1)
ax.set_yscale("log", base=2)
ticks = [2.0 ** -k for k in (1, 2, 4, 6, 8, 10)]
ax.set_yticks(ticks, [f"1/{2 ** k}" for k in (1, 2, 4, 6, 8, 10)])
ax.minorticks_off()
ax.set_ylim(2 ** -10.6, 0.85)
ax.set_xlim(0.5, 10.5)
ax.set_xticks([1, 2, 4, 6, 8, 10])
ax.set_xlabel("directions, $D$")
ax.set_title("prior mass on the thin half", loc="left", pad=6)
ax.annotate("uniform", (10.4, 0.5), xytext=(0, 4), textcoords="offset points", ha="right",
            va="bottom", color=style.MUTED)
ax.annotate(style.LABEL["p*"], (built[-1], share["p*"][-1]), xytext=(5, -6),
            textcoords="offset points", ha="left", va="center")
ax.annotate("Jeffreys", (7, 0.5 ** 7), xytext=(4, 4), textcoords="offset points", ha="left",
            va="bottom")

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"fig3_volume.{ext}")

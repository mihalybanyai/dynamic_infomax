"""Figure 3: volume piles up at the thick end, faster with every hidden direction.

Left, top to bottom: the cone of figure 1 in prediction space, thin directions magnified.
  (1) With 2 directions it is a triangle: Jeffreys spreads its mass evenly over the
      predictions, here the triangle's area (blue dots: its draws).
  (2) With 3 directions it is a pyramid, and Jeffreys fills its volume.
  (3) The same pyramid seen from the side, i.e. projected along its third direction. The
      outline is (1)'s, but the dots crowd toward the base: the hidden direction is
      thicker there, so there is more volume behind each point of the shadow.
  (4) With 10 directions, seen in 3D: the shadow of the 7 directions that cannot be drawn
      crowds the dots further. Its draws are sampled from the closed form
      (theta_1 has density proportional to theta_1^9, the thin coordinates are uniform).
  p* (rings, area by weight) puts atoms about one distinguishable prediction apart along
  the long axis, on the edges of the cross-section, in every view; it was built only up to
  D = 4, so (4) has none.
Right: mass on the thin half of the long axis. Jeffreys': exactly 2^-D (line; dots from
the builds). p*'s: from the builds. Uniform along the long axis: 1/2.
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

fig = plt.figure(figsize=(style.TEXT_WIDTH, 108 * style.MM))
gs = GridSpec(4, 2, figure=fig, width_ratios=[1.75, 1], wspace=0.25, hspace=0.5,
              height_ratios=[1, 1.25, 1, 1.25])
N_DRAWS = 1200


def jeffreys_draws(D: int, rng: np.random.Generator) -> np.ndarray:
    """Exact draws for the cone: theta_1 = W u^(1/D), thin coordinates uniform."""
    t1 = cone.W * rng.random(N_DRAWS) ** (1 / D)
    return np.c_[t1, rng.random((N_DRAWS, D - 1))]


def draw(ax, states_j, states_p, weights_p, *, view: str, title: str) -> None:
    """view: 'flat' (2 directions), '3d' (oblique), or 'side' (projected along the third)."""
    keep = 2 if view != "3d" else 3
    D_shape = 2 if view != "3d" else 3
    for e in cone.edges(D_shape):
        X, Y = cone.screen(cone.predict(e))
        ax.plot(X, Y, color=style.MUTED, lw=0.6, zorder=1)
    for e in cone.mid_section(D_shape):
        X, Y = cone.screen(cone.predict(e))
        ax.plot(X, Y, color=style.INK, lw=0.7, ls=(0, (2.5, 1.5)), zorder=4)
    # Predict with every coordinate, then keep the ones this view shows.
    X, Y = cone.screen(cone.predict(states_j)[:, :keep])
    ax.scatter(X, Y, s=0.8, color=style.COLOR["p_J"], alpha=0.55, lw=0, zorder=2)
    if states_p is not None:
        X, Y = cone.screen(cone.predict(states_p)[:, :keep])
        ax.scatter(X, Y, s=4 + 300 * weights_p, facecolor="none", edgecolor=style.COLOR["p*"],
                   lw=0.7, zorder=3)
    ax.set_aspect("equal")
    ax.set_xlim(-1, cone.W + 7)
    ax.axis("off")
    ax.set_title(title, pad=4)


rng = np.random.default_rng(20261207)
entry = {D: d["D"][str(D)] for D in (2, 3)}
rows = [
    ("flat", 2, "2 directions"),
    ("3d", 3, "3 directions"),
    ("side", 3, "3 directions, seen from the side"),
    ("3d", 10, "10 directions, seen in 3D"),
]
for i, (view, D, title) in enumerate(rows):
    ax = fig.add_subplot(gs[i, 0])
    if D <= 4:
        e = d["D"][str(D)]
        draw(ax, np.array(e["jeffreys_draws"]), np.array(e["pstar_states"]),
             np.array(e["pstar_weights"]), view=view, title=title)
    else:
        draw(ax, jeffreys_draws(D, rng), None, None, view=view, title=title)
        ax.text(0, cone.MAG * 0.95 - 3.2, r"$p^{\ast}$ not built here", ha="left",
                va="top", fontsize=7, color=style.COLOR["p*"])
    # Jeffreys' share of the thin half, the same in a view and in its shadow.
    ax.text(0, cone.MAG * 0.95, f"thin half: 1/{2 ** D}", ha="left", va="top", fontsize=7,
            color=style.COLOR["p_J"])
    if i == len(rows) - 1:
        for x, text in ((0, "tip"), (cone.W / 4, "thin half"), (3 * cone.W / 4, "thick half"),
                        (cone.W, "base")):
            ax.text(x, -2.0, text, ha="center", va="top", fontsize=6.5, color=style.MUTED)
fig.text(0.02, 0.005, f"thin directions drawn {cone.MAG:.0f}× wider than to scale",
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
ax.set_title("prior mass on the thin half")
ax.annotate("uniform", (10.4, 0.5), xytext=(0, 4), textcoords="offset points", ha="right",
            va="bottom", color=style.MUTED)
ax.annotate(style.LABEL["p*"], (built[-1], share["p*"][-1]), xytext=(5, -6),
            textcoords="offset points", ha="left", va="center")
ax.annotate("Jeffreys", (7, 0.5 ** 7), xytext=(4, 4), textcoords="offset points", ha="left",
            va="bottom")

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"fig3_volume.{ext}")

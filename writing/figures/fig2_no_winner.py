"""Figure 2: no prior wins everywhere.

Exp-decay: data are a sum of D decaying exponentials, and the model's parameters are their
rates. Each prior is scored on two kinds of nature: the worlds of the other candidate
priors (x: mean over them) and a nature whose D rates are all equal, so that D - 1 of the
model's directions are idle (y).

(a, b) Tracks from coarse data to fine (sigma/sqrt(N) from 0.4 to 0.035), for the priors
built at every resolution. With 2 rates the uniform is best on both axes throughout; with 4
rates and fine data, p* and the uniform trade one axis for the other, and Jeffreys leaves
the panel.
(c) With 4 rates at sigma/sqrt(N) = 0.1, the only resolution where the budget-conscious
relatives were built: the wider cast as points. p* built for a tenth, the true and ten
times the budget lie on one line (the budget as a dial); p* for ten times the budget, the
MDL prior and the uniform land together.
The x-axis is logarithmic (base 2) and the same in every panel, so that the cluster in (c)
comes apart and (c) reads on (b)'s scale.
Data: experiment 002, tier 2 (data/fig2.json).
"""

import json

import matplotlib.pyplot as plt
import numpy as np

import style

style.apply()
d = json.loads((style.DATA / "fig2.json").read_text())

YMAX = 4.0
XLIM = (0.25, 4.0)
fig = plt.figure(figsize=(style.TEXT_WIDTH, 126 * style.MM))
gs = fig.add_gridspec(2, 2, wspace=0.08, hspace=0.5, height_ratios=[1, 0.9])
a = fig.add_subplot(gs[0, 0])
b = fig.add_subplot(gs[0, 1], sharex=a, sharey=a)
c = fig.add_subplot(gs[1, :], sharex=a, sharey=a)
axes = [a, b, c]
plt.setp(b.get_yticklabels(), visible=False)
TRACKED = (("p_U", 2), ("p_LN", 3), ("p_J", 4), ("p*", 5))  # (prior, z-order)


def label(ax, p, xy, dxdy, *, ha=None, text=None, fontsize=None):
    dx, dy = dxdy
    ax.annotate(text or style.LABEL[p], xy, xytext=(dx, dy), textcoords="offset points",
                ha=ha or ("left" if dx >= 0 else "right"), va="center",
                fontsize=fontsize, annotation_clip=False,
                color=style.MUTED if p == "p_U" else style.INK)


def track(ax, x, y, color, zorder):
    """The path from coarse to fine data: hollow at the coarse end, filled at the fine end.
    Returns where to label it, and the final value if the track leaves the panel."""
    x, y = np.asarray(x), np.asarray(y)
    inside = y <= YMAX
    ax.plot(x[0], y[0], "o", ms=4.5, mfc="white", mec=color, mew=1.2, zorder=zorder + 1)
    if inside.all():
        ax.plot(x, y, color=color, lw=1.2, zorder=zorder)
        ax.plot(x[-1], y[-1], "o", ms=5.5, color=color, mec="white", mew=0.6, zorder=zorder + 1)
        return x[-1], y[-1], None
    i = int(np.argmax(~inside))
    t = (YMAX - y[i - 1]) / (y[i] - y[i - 1])
    xe = x[i - 1] + t * (x[i] - x[i - 1])
    ax.plot(np.r_[x[:i], xe], np.r_[y[:i], YMAX], color=color, lw=1.2, zorder=zorder)
    ax.annotate("", xy=(xe, YMAX + 0.05),
                xytext=(xe - 0.2 * (xe - x[i - 1]), YMAX - 0.2 * (YMAX - y[i - 1])),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2, shrinkA=0, shrinkB=0,
                                mutation_scale=8), annotation_clip=False, zorder=zorder)
    return xe, YMAX, y[-1]


# (a, b): tracks.
ends = {}
for ax, D in zip((a, b), ("2", "4")):
    for p, z in TRACKED:
        s = d["D"][D][p]
        ends[D, p] = track(ax, s["round_robin"], s["few_rates"], style.COLOR[p], z)
    ax.set_title(f"a model with {D} rates")

handles = [plt.Line2D([], [], color=style.COLOR[p], lw=1.2, marker="o", ms=4.5, mec="white",
                      mew=0.6, label=style.LABEL[p]) for p in ("p*", "p_J", "p_LN", "p_U")]
axes[0].legend(handles=handles, loc="upper right", frameon=False, handlelength=1.6,
               borderaxespad=0.1, fontsize=7.5)
key = axes[0].inset_axes([0.58, 0.02, 0.42, 0.14])
key.plot([0.12, 0.55], [0.6, 0.6], color=style.MUTED, lw=1.0)
key.plot(0.12, 0.6, "o", ms=4.5, mfc="white", mec=style.MUTED, mew=1.2)
key.plot(0.55, 0.6, "o", ms=5.5, color=style.MUTED, mec="white", mew=0.6)
key.text(0.12, 0.0, "coarse", ha="center", va="bottom", fontsize=6.5, color=style.MUTED)
key.text(0.55, 0.0, "fine", ha="center", va="bottom", fontsize=6.5, color=style.MUTED)
key.text(0.68, 0.6, "data", ha="left", va="center", fontsize=6.5, color=style.MUTED)
key.set_xlim(0, 1)
key.set_ylim(0, 1)
key.axis("off")

label(b, "p_U", ends["4", "p_U"][:2], (-6, 0))
label(b, "p*", ends["4", "p*"][:2], (6, 0))
label(b, "p_LN", ends["4", "p_LN"][:2], (6, 0))
xe, ye, last = ends["4", "p_J"]
label(b, "p_J", (xe, ye), (-6, -6), text=f"Jeffreys,\n{last:.1f} at the finest")

# (c): the wider cast at one resolution.
snap = d["snapshot"]["4"]
pt = {p: (snap[p]["round_robin"], snap[p]["few_rates"]) for p in snap if p != "sigma_over_sqrtN"}
# The budget dial: p* built for a tenth, the true and ten times the budget.
dial = np.array([pt["p*_N/10"], pt["p*"], pt["p*_10N"]])
c.plot(dial[:, 0], dial[:, 1], color=style.COLOR["p*"], lw=0.8, ls=(0, (3, 2)), zorder=2)
for p in ("p_U", "p_J", "p_LN", "p*", "p*_N/10", "p*_10N", "p_proj", "p_LN^*"):
    c.plot(*pt[p], "o", ms=5.5, color=style.COLOR[p], mec="white", mew=0.6, zorder=4)
label(c, "p*", pt["p*"], (4, -7))
label(c, "p*_N/10", pt["p*_N/10"], (4, -9), ha="right")
label(c, "p_J", pt["p_J"], (6, 0))
label(c, "p_LN", pt["p_LN"], (6, 0))
label(c, "p_LN^*", pt["p_LN^*"], (-6, -2), text=style.LABEL["p_LN^*"].replace(", ", ",\n"))
c.text(np.sqrt(dial[0, 0] * dial[1, 0]), np.mean(dial[:2, 1]) + 0.12, "the budget as a dial",
       ha="center", va="bottom", fontsize=7, color=style.COLOR["p*"], style="italic")
# The cluster of three: labels on leaders.
for p, (tx, ty) in (("p*_10N", (0.3, 2.7)), ("p_U", (0.3, 0.75)), ("p_proj", (0.8, 0.75))):
    c.annotate(style.LABEL[p], pt[p], xytext=(tx, ty), textcoords="data", ha="left",
               va="center", color=style.MUTED if p == "p_U" else style.INK,
               arrowprops=dict(arrowstyle="-", color=style.FAINT, lw=0.6, shrinkA=1,
                               shrinkB=3))
c.set_title(f"a model with 4 rates, at $\\sigma/\\sqrt{{N}}$ = {snap['sigma_over_sqrtN']} "
            "only: more of the cast")

a.set_xscale("log", base=2)
a.set_xlim(*XLIM)
a.set_xticks([0.25, 0.5, 1, 2, 4], ["¼", "½", "1", "2", "4"])
a.minorticks_off()
for ax in (a, b):
    ax.tick_params(labelbottom=True)
a.set_xlabel("excess loss when nature follows another candidate prior (nats)")
a.xaxis.set_label_coords(1.06, -0.14)
c.set_xlabel("excess loss when nature follows another candidate prior (nats)")
a.set_ylim(0, YMAX)
a.set_ylabel("excess loss when all\nrates are equal (nats)")
c.set_ylabel("excess loss when all\nrates are equal (nats)")

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"fig2_no_winner.{ext}")

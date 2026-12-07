"""Figure 3, animated: the companion GIF of fig3_volume.

Top left: the cone with D thin-or-long directions (the D = 3 pyramid turns about its long
edge to show its depth; beyond D = 3 it cannot be drawn). Bottom left: where each prior
puts its mass along the long axis, against a nature that sits on the thin half: Jeffreys'
density is proportional to theta_1^(D-1), p*'s comes from its atoms (built up to D = 4).
Right: the mass on the thin half, as in the still. D steps from 1 to 10.
Data: data/fig3.json. Output: fig3_volume.gif (Pillow; ffmpeg is not installed).
"""

import json

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.gridspec import GridSpec

import cone
import style

style.apply()
d = json.loads((style.DATA / "fig3.json").read_text())
BUILT = sorted(int(k) for k in d["D"])
FPS = 12

# The timeline: (D, rotation angle) per frame.
frames = []
for D in (1, 2):
    frames += [(D, 0.0)] * int(1.6 * FPS)
frames += [(3, 0.0)] * int(0.8 * FPS)
frames += [(3, a) for a in np.linspace(0, 2 * np.pi, int(4 * FPS), endpoint=False)]
for D in range(4, 11):
    frames += [(D, 0.0)] * int(1.0 * FPS)
frames += [(10, 0.0)] * int(2 * FPS)

fig = plt.figure(figsize=(7.2, 4.05), dpi=100)
gs = GridSpec(2, 2, figure=fig, width_ratios=[1.9, 1], height_ratios=[1.5, 1],
              left=0.05, right=0.97, top=0.84, bottom=0.11, wspace=0.25, hspace=0.35)
ax_shape = fig.add_subplot(gs[0, 0])
ax_mass = fig.add_subplot(gs[1, 0])
ax_share = fig.add_subplot(gs[:, 1])


def rotated_screen(states: np.ndarray, angle: float) -> tuple[np.ndarray, np.ndarray]:
    """Turn the cone about its centre line (tip to the centre of the base), then project
    obliquely. Only the D = 3 pyramid turns; the angle is 0 otherwise."""
    y = cone.predict(states)
    X = y[:, 0]
    U = cone.MAG * y[:, 1] if y.shape[1] > 1 else np.zeros(len(y))
    V = cone.MAG * y[:, 2] if y.shape[1] > 2 else np.zeros(len(y))
    if y.shape[1] > 2:
        r = X / cone.W
        cU, cV = r * cone.MAG / 2, r * cone.MAG * cone.FALLOFF / 2
        c, s = np.cos(angle), np.sin(angle)
        U, V = cU + c * (U - cU) - s * (V - cV), cV + s * (U - cU) + c * (V - cV)
    return X + cone.DEPTH[0] * V, U + cone.DEPTH[1] * V


def draw_shape(D: int, angle: float) -> None:
    ax = ax_shape
    ax.clear()
    shown = min(D, 3)
    entry = d["D"][str(shown)]
    alpha = 1.0 if D <= 3 else 0.25
    for e in cone.edges(shown):
        X, Y = rotated_screen(e, angle)
        ax.plot(X, Y, color=style.MUTED, lw=0.8, alpha=alpha)
    j = np.array(entry["jeffreys_draws"])
    X, Y = rotated_screen(j, angle)
    if shown == 1:
        ax.vlines(X[:300], -2.6, -1.0, color=style.COLOR["p_J"], lw=0.4, alpha=0.6 * alpha)
    else:
        ax.scatter(X, Y, s=1.5, color=style.COLOR["p_J"], alpha=0.6 * alpha, lw=0)
    s = np.array(entry["pstar_states"])
    w = np.array(entry["pstar_weights"])
    X, Y = rotated_screen(s, angle)
    ax.scatter(X, Y, s=6 + 400 * w, facecolor="none", edgecolor=style.COLOR["p*"], lw=0.8,
               alpha=alpha)
    ax.set_aspect("equal")
    ax.set_xlim(-4, cone.W + 9)
    ax.set_ylim(-7, 19)
    ax.axis("off")
    ax.text(-4, 18, f"$D = {D}$", fontsize=12, va="top")
    if D > 3:
        ax.text(cone.W / 2, 5, f"{D - 1} thin directions:\ntoo many to draw", ha="center",
                va="center", fontsize=9, color=style.INK)
    else:
        ax.text(0, -6, "tip", ha="center", fontsize=8, color=style.MUTED)
        ax.text(cone.W, -6, "base", ha="center", fontsize=8, color=style.MUTED)


def draw_mass(D: int) -> None:
    ax = ax_mass
    ax.clear()
    t = np.linspace(0, cone.W, 400)
    ax.axvspan(0, cone.W / 2, color="#E8D9C8", lw=0)
    ax.text(cone.W / 4, 1.02, "nature sits here", ha="center", va="bottom", fontsize=8,
            color=style.MUTED)
    dens = (t / cone.W) ** (D - 1)
    ax.fill_between(t, dens, color=style.COLOR["p_J"], alpha=0.25, lw=0)
    ax.plot(t, dens, color=style.COLOR["p_J"], lw=1.4)
    if D in BUILT:
        s = np.array(d["D"][str(D)]["pstar_states"])[:, 0]
        w = np.array(d["D"][str(D)]["pstar_weights"])
        h, edges = np.histogram(s, bins=10, range=(0, cone.W), weights=w)
        # same normalisation as Jeffreys' curve: density relative to Jeffreys' peak density
        h = h / (edges[1] - edges[0]) / (D / cone.W)
        ax.stairs(h, edges, color=style.COLOR["p*"], lw=1.4)
    else:
        ax.text(cone.W * 0.3, 0.55, r"$p^{\ast}$ built only to $D = 4$", ha="center",
                fontsize=8, color=style.COLOR["p*"])
    ax.axvline(cone.W / 2, color=style.INK, lw=0.6, ls=(0, (2.5, 1.5)))
    ax.set_xlim(0, cone.W)
    ax.set_ylim(0, 1.25)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xticks([0, cone.W / 2, cone.W], ["tip", "half way", "base"])
    ax.set_title("prior mass along the long axis", loc="left", fontsize=9, pad=3)


def draw_share(D: int) -> None:
    ax = ax_share
    ax.clear()
    grid = np.arange(1, D + 1)
    ax.axhline(0.5, color=style.COLOR["p_U"], lw=1.0, ls=(0, (4, 2)))
    ax.plot(grid, 0.5 ** grid, color=style.COLOR["p_J"], lw=1.2)
    ax.plot(grid[-1], 0.5 ** grid[-1], "o", ms=7, color=style.COLOR["p_J"], mec="white")
    b = [k for k in BUILT if k <= D]
    ax.plot(b, [d["D"][str(k)]["thin_half"]["p*"] for k in b], "-o", ms=5, lw=1.6,
            color=style.COLOR["p*"], mec="white")
    ax.set_yscale("log", base=2)
    ticks = [2.0 ** -k for k in (1, 2, 4, 6, 8, 10)]
    ax.set_yticks(ticks, [f"1/{2 ** k}" for k in (1, 2, 4, 6, 8, 10)])
    ax.minorticks_off()
    ax.set_ylim(2 ** -10.6, 0.85)
    ax.set_xlim(0.5, 10.5)
    ax.set_xticks([1, 2, 4, 6, 8, 10])
    ax.set_xlabel("directions, $D$")
    ax.set_title("mass on the thin half", loc="left", fontsize=9, pad=6)
    ax.text(10.4, 0.53, "uniform", ha="right", va="bottom", fontsize=8, color=style.MUTED)
    ax.text(0.7, 2 ** -9.6, f"Jeffreys: 1/{2 ** D}", fontsize=10, color=style.COLOR["p_J"])


fig.legend(
    handles=[
        plt.Line2D([], [], ls="none", marker="o", ms=3, color=style.COLOR["p_J"],
                   label="Jeffreys: spread evenly over the volume of predictions"),
        plt.Line2D([], [], ls="none", marker="o", ms=5, mfc="none", mec=style.COLOR["p*"],
                   label=r"$p^{\ast}$: an atom per distinguishable prediction"),
    ],
    loc="upper left", bbox_to_anchor=(0.05, 0.995), ncol=2, frameon=False, fontsize=8,
    handletextpad=0.3, columnspacing=1.5,
)


def frame(i: int):
    D, angle = frames[i]
    draw_shape(D, angle)
    draw_mass(D)
    draw_share(D)
    return []


anim = FuncAnimation(fig, frame, frames=len(frames), blit=False)
anim.save(style.HERE / "fig3_volume.gif", writer=PillowWriter(fps=FPS), dpi=110)
print(f"{len(frames)} frames, {len(frames) / FPS:.1f} s")

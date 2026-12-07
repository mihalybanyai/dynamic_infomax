"""Figure 3, animated: the companion GIF of fig3_volume.

The story, in the order the still tells it:
  1. A cone with 2 directions: Jeffreys spreads its draws evenly over the triangle.
  2. With 3 directions it is a pyramid, which turns about its centre line.
  3. The camera swings round until it looks along the third direction: the pyramid's
     shadow has the triangle's outline, but its dots crowd toward the base. The view then
     blinks between the shadow and the 2-direction triangle, so the difference shows.
  4. Back in 3D, D steps from 4 to 10: each frame shows the shadow, in 3D, of a cone with
     D directions, and the dots crowd ever further toward the base.
Bottom left: Jeffreys' mass along the long axis (proportional to theta_1^(D-1)) and p*'s
(from its atoms, built up to D = 4), with the 2-direction curve kept as a reference.
Right: the mass on the thin half, as in the still.
Jeffreys' draws: from the builds up to D = 4, from the closed form beyond (theta_1 with
density proportional to theta_1^(D-1), thin coordinates uniform).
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
FPS = 10
N_DRAWS = 1200
rng = np.random.default_rng(20261207)

JEFFREYS = {}
for D in range(2, 11):
    if D in BUILT:
        JEFFREYS[D] = np.array(d["D"][str(D)]["jeffreys_draws"])[:N_DRAWS]
    else:
        JEFFREYS[D] = np.c_[cone.W * rng.random(N_DRAWS) ** (1 / D),
                            rng.random((N_DRAWS, D - 1))]


def ease(n: int) -> np.ndarray:
    return 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))


# The timeline: one dict per frame. beta = 1 is the oblique 3D view, beta = 0 the side view.
frames = []


def hold(seconds: float, **f) -> None:
    frames.extend([dict(f)] * int(seconds * FPS))


def move(seconds: float, start: dict, **end) -> None:
    for t in ease(int(seconds * FPS)):
        frames.append({**start, **{k: start[k] + t * (v - start[k]) for k, v in end.items()}})


TITLE = {
    "flat": "2 directions",
    "3d": "3 directions",
    "side": "3 directions, seen from the side",
    "compare": "2 directions, for comparison",
    "high": "{D} directions, seen in 3D",
}
hold(2.0, D=2, alpha=0.0, beta=0.0, stage="flat")
move(1.2, dict(D=3, alpha=0.0, beta=0.0, stage="3d"), beta=1.0)  # the triangle opens up
move(4.0, dict(D=3, alpha=0.0, beta=1.0, stage="3d"), alpha=2 * np.pi)
move(1.5, dict(D=3, alpha=0.0, beta=1.0, stage="side"), beta=0.0)
hold(1.5, D=3, alpha=0.0, beta=0.0, stage="side")
for _ in range(2):
    hold(0.9, D=2, alpha=0.0, beta=0.0, stage="compare")
    hold(0.9, D=3, alpha=0.0, beta=0.0, stage="side")
move(1.0, dict(D=3, alpha=0.0, beta=0.0, stage="3d"), beta=1.0)
spin = 0.0
for D in range(4, 11):
    move(1.2, dict(D=D, alpha=spin, beta=1.0, stage="high"), alpha=spin + np.pi / 4)
    spin += np.pi / 4
hold(2.5, D=10, alpha=spin, beta=1.0, stage="high")

fig = plt.figure(figsize=(7.2, 4.05), dpi=100)
gs = GridSpec(2, 2, figure=fig, width_ratios=[1.9, 1], height_ratios=[1.5, 1],
              left=0.05, right=0.97, top=0.84, bottom=0.11, wspace=0.25, hspace=0.35)
ax_shape = fig.add_subplot(gs[0, 0])
ax_mass = fig.add_subplot(gs[1, 0])
ax_share = fig.add_subplot(gs[:, 1])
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


def view(states: np.ndarray, alpha: float, beta: float) -> tuple[np.ndarray, np.ndarray]:
    """Turn the first three coordinates about the cone's centre line by alpha, then project:
    beta = 1 obliquely, beta = 0 along the third direction (the side view)."""
    y = cone.predict(states)[:, :3]
    X = y[:, 0]
    U = cone.MAG * y[:, 1] if y.shape[1] > 1 else np.zeros(len(y))
    V = cone.MAG * y[:, 2] if y.shape[1] > 2 else np.zeros(len(y))
    if y.shape[1] > 2:
        r = X / cone.W
        cU, cV = r * cone.MAG / 2, r * cone.MAG * cone.FALLOFF / 2
        c, s = np.cos(alpha), np.sin(alpha)
        U, V = cU + c * (U - cU) - s * (V - cV), cV + s * (U - cU) + c * (V - cV)
    return X + beta * cone.DEPTH[0] * V, U + beta * cone.DEPTH[1] * V


def draw_shape(f: dict) -> None:
    ax = ax_shape
    ax.clear()
    D, alpha, beta = f["D"], f["alpha"], f["beta"]
    shape_D = 2 if D == 2 else 3
    for e in cone.edges(shape_D):
        X, Y = view(e, alpha, beta)
        ax.plot(X, Y, color=style.MUTED, lw=0.8)
    for e in cone.mid_section(shape_D):
        X, Y = view(e, alpha, beta)
        ax.plot(X, Y, color=style.INK, lw=0.7, ls=(0, (2.5, 1.5)))
    X, Y = view(JEFFREYS[D], alpha, beta)
    ax.scatter(X, Y, s=1.6, color=style.COLOR["p_J"], alpha=0.6, lw=0)
    if D in BUILT:
        e = d["D"][str(D)]
        X, Y = view(np.array(e["pstar_states"]), alpha, beta)
        ax.scatter(X, Y, s=6 + 400 * np.array(e["pstar_weights"]), facecolor="none",
                   edgecolor=style.COLOR["p*"], lw=0.8)
    else:
        ax.text(cone.W / 2, -5.5, r"$p^{\ast}$ built only up to 4 directions", ha="center",
                fontsize=8, color=style.COLOR["p*"])
    ax.set_aspect("equal")
    ax.set_xlim(-4, cone.W + 9)
    ax.set_ylim(-7, 19)
    ax.axis("off")
    ax.text(-4, 18.5, TITLE[f["stage"]].format(D=D), fontsize=11, va="top")
    ax.text(0, -5.5, "tip", ha="center", fontsize=8, color=style.MUTED)
    ax.text(cone.W, -5.5, "base", ha="center", fontsize=8, color=style.MUTED)


def draw_mass(D: int) -> None:
    ax = ax_mass
    ax.clear()
    t = np.linspace(0, cone.W, 400)
    ax.axvspan(0, cone.W / 2, color="#EFEFEF", lw=0)
    ax.text(cone.W / 4, 1.2, "thin half", ha="center", va="top", fontsize=8,
            color=style.MUTED)
    # Densities relative to Jeffreys' peak density at this D, so that areas compare.
    peak = D / cone.W
    if D > 2:
        ax.plot(t, (2 / cone.W) * (t / cone.W) / peak, color=style.COLOR["p_J"], lw=0.9,
                ls=(0, (3, 2)), alpha=0.7)
        ax.text(cone.W * 0.62, (2 / D) * 0.62 + 0.04, "2 directions", ha="right",
                va="bottom", fontsize=7, color=style.COLOR["p_J"], alpha=0.8)
    dens = (t / cone.W) ** (D - 1)
    ax.fill_between(t, dens, color=style.COLOR["p_J"], alpha=0.25, lw=0)
    ax.plot(t, dens, color=style.COLOR["p_J"], lw=1.4)
    if D in BUILT:
        s = np.array(d["D"][str(D)]["pstar_states"])[:, 0]
        w = np.array(d["D"][str(D)]["pstar_weights"])
        h, edges = np.histogram(s, bins=10, range=(0, cone.W), weights=w)
        ax.stairs(h / (edges[1] - edges[0]) / peak, edges, color=style.COLOR["p*"], lw=1.4)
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


def frame(i: int):
    f = frames[i]
    draw_shape(f)
    draw_mass(f["D"])
    draw_share(f["D"])
    return []


anim = FuncAnimation(fig, frame, frames=len(frames), blit=False)
anim.save(style.HERE / "fig3_volume.gif", writer=PillowWriter(fps=FPS), dpi=100)
print(f"{len(frames)} frames, {len(frames) / FPS:.1f} s")

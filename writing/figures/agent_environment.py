"""The agent-environment figure: where each approach puts its constraint, and what the
constraint selects.

Filled square: the constraint. Thick outline (or thick arrow): what it selects.
  Bayesian inference      no agent; N only counts the observations.
  Resource rationality    C, in the agent, selects the inference and perhaps (dashed) the
                          representation.
  Reinforcement learning  H, in the environment, selects the action.
  Anticipation            N, on the boundary, selects the representation, one of several.

Drawn at its printed size, the width of the essay's `halffigure`, so that the font sizes
below are the printed ones: include it at width=\\linewidth, unscaled. Units are mm.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch
from matplotlib.path import Path

import style

style.apply()
mpl.rcParams["savefig.bbox"] = "standard"  # keep the exact page size

WIDTH, HEIGHT = 75.0, 69.5
PANEL_W, AGENT_H, ENV_H = 36.3, 17.8, 11.4
ACCENT, TINT = style.COLOR["p*"], style.COLOR["p*_10N"]
LINE, THICK = 1.0, 2.1
TITLE, LABEL, SYMBOL = 9.0, 8.5, 9.5

R = 2.35  # node radius
TOKEN = 5.0  # side of the constraint and action squares
FRAME = (12.2, 8.3, 15.2, 6.6)  # the representation: x, y, width, height
LATENTS = ((16.7, 11.6), (22.9, 11.6))
OBS = (19.8, 0.0)  # on the agent's boundary


def box(ax: Axes, x: float, y: float, w: float, h: float, **kw) -> None:
    kw = {"fc": "none", "ec": style.INK, "lw": LINE, "zorder": 2, "r": 0.7} | kw
    r = kw.pop("r")
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", **kw))


def arrow(ax: Axes, *points: tuple[float, float], color: str = style.INK, lw: float = LINE,
          head: float = 5.5, curved: bool = False) -> None:
    codes = [Path.MOVETO] + [Path.CURVE3 if curved else Path.LINETO] * (len(points) - 1)
    ax.add_patch(FancyArrowPatch(path=Path(points, codes), arrowstyle="-|>", mutation_scale=head,
                                 color=color, lw=lw, zorder=4, capstyle="butt",
                                 joinstyle="miter"))


def token(ax: Axes, x: float, y: float, text: str, selected: bool = False) -> None:
    """A constraint (filled), or a selected decision (outlined)."""
    look = {"fc": "white", "ec": ACCENT, "lw": THICK} if selected else {"fc": TINT, "ec": TINT}
    box(ax, x - TOKEN / 2, y - TOKEN / 2, TOKEN, TOKEN, zorder=5, r=0.5, **look)
    ax.text(x, y - 0.1, text, ha="center", va="center_baseline", fontsize=SYMBOL, zorder=6)


def model(ax: Axes) -> None:
    for xy in LATENTS:
        ax.add_patch(Circle(xy, R, fc="white", ec=style.INK, lw=LINE, zorder=4))
    ax.add_patch(Circle(OBS, R, fc=style.FAINT, ec=style.INK, lw=LINE, zorder=5))
    for (x, y), dx in zip(LATENTS, (1, -1), strict=True):
        arrow(ax, (x + 0.6 * dx, y - R), (OBS[0] - 0.9 * dx, OBS[1] + R + 0.2))


def panel(ax: Axes, x: float, y: float, title: str, agent: bool = True, env: bool = False) -> Axes:
    """An inset whose origin is the left end of the agent's boundary."""
    a = ax.inset_axes((x, y - ENV_H - 1, PANEL_W + 1, AGENT_H + ENV_H + 7), transform=ax.transData)
    a.set(xlim=(-0.5, PANEL_W + 0.5), ylim=(-ENV_H - 1, AGENT_H + 6))
    a.axis("off")
    a.patch.set_visible(False)
    a.text(0, AGENT_H + 1.5, title, fontsize=TITLE, weight="bold", va="baseline")
    if agent:
        box(a, 0, 0, PANEL_W, AGENT_H, r=1.4)
        a.text(1.4, AGENT_H - 3.9, "Agent", fontsize=LABEL)
    if env:
        box(a, 0, -ENV_H, PANEL_W, ENV_H, r=1.4)
        a.text(1.4, -ENV_H + 1.7, "Environment", fontsize=LABEL)
    model(a)
    return a


fig = plt.figure(figsize=(WIDTH * style.MM, HEIGHT * style.MM))
page = fig.add_axes((0, 0, 1, 1))
page.set(xlim=(0, WIDTH), ylim=(0, HEIGHT))
page.axis("off")
LEFT, RIGHT = 0.0, WIDTH - PANEL_W - 1
UPPER, LOWER = HEIGHT - AGENT_H - 5.0, 5.6 + ENV_H

a = panel(page, LEFT, UPPER, "Bayesian inference", agent=False)
box(a, 15.6, -4.0, 13.6, 8.0)
a.text(26.4, -2.9, "N", fontsize=SYMBOL, ha="center")

a = panel(page, RIGHT, UPPER, "Resource rationality")
box(a, *FRAME)
arrow(a, (OBS[0] - R, 0.9), (14.6, 2.4), (14.6, FRAME[1]), color=ACCENT, lw=THICK, head=7.5,
      curved=True)
arrow(a, (6.6, 4.9), (14.2, 4.9), color=ACCENT, lw=1.4)
# Dashed line and solid head apart: a dashed arrow patch dashes its head's outline too.
a.plot((4.1, 4.1, FRAME[0] - 1.6), (7.4, 11.6, 11.6), color=ACCENT, lw=1.4, ls=(0, (2.2, 1.3)))
arrow(a, (FRAME[0] - 1.8, 11.6), (FRAME[0], 11.6), color=ACCENT, lw=1.4)
token(a, 4.1, 4.9, "C")

a = panel(page, LEFT, LOWER, "Reinforcement learning", env=True)
box(a, *FRAME)
arrow(a, (FRAME[0] + FRAME[2], 11.6), (31.6, 11.6), (31.6, TOKEN / 2 + 0.3))
arrow(a, (31.6, -8.1 + TOKEN / 2), (31.6, -TOKEN / 2 - 0.2), color=ACCENT, lw=1.4, head=5)
token(a, 31.6, 0, "a", selected=True)
token(a, 31.6, -8.1, "H")

a = panel(page, RIGHT, LOWER, "Anticipation", env=True)
x, y, w, h = FRAME
for k in (2, 1):
    box(a, x + 1.1 * k, y + 1.1 * k, w, h, fc="white", zorder=3 - 0.1 * k)
box(a, *FRAME, fc="white", ec=ACCENT, lw=THICK, zorder=3)
box(a, 15.6, -4.0, 13.6, 8.0)
arrow(a, (25.7, TOKEN / 2), (25.7, y - 0.3), color=ACCENT, lw=1.4)
token(a, 25.7, 0, "N")

box(page, 7.6, 0.7, 2.8, 2.8, fc=TINT, ec=TINT, r=0.4)
page.text(11.8, 1.1, "the constraint", fontsize=LABEL)
box(page, 41.0, 0.7, 2.8, 2.8, ec=ACCENT, lw=THICK, r=0.4)
page.text(45.4, 1.1, "what it selects", fontsize=LABEL)

for ext in ("pdf", "png"):
    fig.savefig(style.HERE / f"agent_environment.{ext}")

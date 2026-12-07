"""The cone of figures 1 and 3, drawn in prediction space.

A state theta = (theta_1, theta_2, ..., theta_D) predicts y = (theta_1, r theta_2,
r phi theta_3, ...), with r = theta_1 / W the taper and phi the fall-off (spec 002, §1.2).
theta_1 in [0, W] is the long axis; the thin directions theta_mu in [0, 1] are at most one
noise width across, so they are drawn magnified by MAG, and the third one obliquely.
"""

import numpy as np

W = 50.0
FALLOFF = 0.5
MAG = 14.0  # thin directions drawn this many times wider than to scale
DEPTH = np.array([0.75, 0.55])  # screen offset per magnified unit of the third direction


def predict(states: np.ndarray) -> np.ndarray:
    """y(theta) for states of shape (n, D), D <= 3."""
    s = np.atleast_2d(states)
    r = s[:, :1] / W
    y = s.copy()
    if s.shape[1] > 1:
        y[:, 1:] = r * s[:, 1:] * FALLOFF ** np.arange(s.shape[1] - 1)
    return y


def screen(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Oblique projection of predictions to the page."""
    y = np.atleast_2d(y)
    X = y[:, 0].copy()
    Y = np.zeros(len(y))
    if y.shape[1] > 1:
        Y += MAG * y[:, 1]
    if y.shape[1] > 2:
        X += MAG * y[:, 2] * DEPTH[0]
        Y += MAG * y[:, 2] * DEPTH[1]
    return X, Y


def edges(D: int) -> list[np.ndarray]:
    """The cone's edges as pairs of states, tip to base and around the base."""
    if D == 1:
        return [np.array([[0.0], [W]])]
    corners = np.array(np.meshgrid(*[[0.0, 1.0]] * (D - 1), indexing="ij")).reshape(D - 1, -1).T
    base = np.c_[np.full(len(corners), W), corners]
    tip = np.zeros(D)
    out = [np.array([tip, b]) for b in base]
    for i in range(len(base)):
        for j in range(i + 1, len(base)):
            if np.abs(base[i] - base[j]).sum() == 1:  # neighbours on the base
                out.append(np.array([base[i], base[j]]))
    return out


def mid_section(D: int, t1: float = W / 2) -> list[np.ndarray]:
    """The cross-section at theta_1 = t1, as edges, to mark the halves."""
    if D == 1:
        return []
    corners = np.array(np.meshgrid(*[[0.0, 1.0]] * (D - 1), indexing="ij")).reshape(D - 1, -1).T
    sec = np.c_[np.full(len(corners), t1), corners]
    return [np.array([sec[i], sec[j]]) for i in range(len(sec)) for j in range(i + 1, len(sec))
            if np.abs(sec[i] - sec[j]).sum() == 1]

"""The certificate of a capacity build (spec 002 §6.5; AGENTS.md, *Certificates*).

A check of the equalizer that defines `p*` and `p_lat`, by code that shares nothing with the
solver: no candidate's divergence exceeds the build's value by more than a margin. The
solver's own `max_violation` checks that condition to its tolerance, but through its own
kernel tables and stopping rule, which is how `p_lat` at the square cone `D = 3` reported
convergence with 14 nats of violation (2026-11-29). This module imports nothing from the
package: it takes the candidates' predictions, the weights, the value and the noises.

Monte Carlo over the data, with the mixture summed over every atom, on `N_X` draws common to
all candidates. Each candidate's divergence (for `p_lat`, its difference of divergences at
two noises) is compared with the atoms' weighted mean on the same draws, which cancels the
offset the draws share; a candidate fails beyond `max(GROSS, SIGMAS paired errors)`, and so
does a value farther than that from the mean. Aimed at gross failures: the defect it was
built for is tens of nats. On tier 1's old builds, 32 draws caught it with no false alarm at
a tenth of the cost of 256, and 16 raised false alarms (spec `[^6-cert]`).
"""
from __future__ import annotations

import time

import numpy as np
from scipy.special import logsumexp

N_X: int = 32
"""Draws per candidate, common to all candidates."""
GROSS: float = 1.0
"""The margin's floor, in nats: three times the sound builds' worst excess at 32 draws."""
SIGMAS: float = 5.0
"""The margin in paired Monte-Carlo errors, where that is larger than `GROSS`."""
SEED: int = 20261129
"""The draws are fixed, so a cached build's certificate is the one a fresh build computes."""
CHUNK_FLOATS: int = 1 << 22
"""Squared distances held at once (32 MB)."""


class CertificateFailed(RuntimeError):
    """A build whose certificate failed. Raised inside the build, so it is never cached."""


def _divergence_terms(Yc: np.ndarray, Ya: np.ndarray, log_w: np.ndarray, s: float, z: np.ndarray) -> np.ndarray:
    """Per candidate (rows) and draw (columns), `log N(x; y_c, s²) − log Σ_k w_k N(x; y_k, s²)`
    at `x = y_c + s z`, without the constant the two share: the Monte-Carlo terms of
    `D_KL(N(y_c, s²) ‖ m)`. Every log weight is finite (atoms only)."""
    n, d = Yc.shape
    n_x = z.shape[0]
    out = np.empty((n, n_x))
    log_p = -0.5 * np.sum(z * z, axis=1)
    na = np.sum(Ya * Ya, axis=1)
    step = max(1, CHUNK_FLOATS // (n_x * Ya.shape[0]))
    for a in range(0, n, step):
        x = (Yc[a : a + step, None, :] + s * z[None]).reshape(-1, d)
        d2 = np.sum(x * x, axis=1)[:, None] - 2.0 * (x @ Ya.T) + na[None, :]
        lse = logsumexp(log_w[None, :] - 0.5 * d2 / (s * s), axis=1)
        out[a : a + step] = log_p[None, :] - lse.reshape(-1, n_x)
    return out


def _terms(Y: np.ndarray, w: np.ndarray, noises, n_x: int, seed: int):
    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    w = np.asarray(w, dtype=float)
    if not (np.all(np.isfinite(Y)) and np.all(np.isfinite(w)) and np.all(w >= 0) and w.sum() > 0):
        raise ValueError("certificate: predictions and weights must be finite, weights non-negative and not all 0")
    keep = w > 0
    wk = w[keep] / w[keep].sum()
    Ya, log_w = Y[keep], np.log(wk)
    z = np.random.default_rng(seed).standard_normal((n_x, Y.shape[1]))
    V = _divergence_terms(Y, Ya, log_w, float(noises[0]), z)
    if len(noises) > 1:
        V = V - _divergence_terms(Y, Ya, log_w, float(noises[1]), z)
    if not np.all(np.isfinite(V)):
        raise FloatingPointError("certificate: a non-finite Monte-Carlo term")
    return Y, w, keep, wk, V


def weighted_mean_divergence(Y: np.ndarray, w: np.ndarray, noises, *, n_x: int = N_X, seed: int = SEED) -> float:
    """The atoms' weighted mean objective on the certificate's draws: the value a sound build
    of these weights has, up to Monte-Carlo error."""
    _, _, keep, wk, V = _terms(Y, w, noises, n_x, seed)
    return float(np.mean(wk @ V[keep]))


def check(Y: np.ndarray, w: np.ndarray, value: float, noises, *, n_x: int = N_X, seed: int = SEED) -> dict:
    """The certificate of a build with candidate predictions `Y` (rows), weights `w` over
    them, value `value` (nats), and `noises`: `[s]` for `p*`'s divergence at noise `s`,
    `[s_a, s_b]` for `p_lat`'s difference of divergences at `s_a` and `s_b`."""
    start = time.perf_counter()
    Y, w, keep, wk, V = _terms(Y, w, noises, n_x, seed)
    ref = wk @ V[keep]  # per draw: the atoms' weighted mean, an estimate of the value
    diff = V - ref[None, :]
    excess = diff.mean(axis=1)
    se = diff.std(axis=1, ddof=1) / np.sqrt(n_x)
    gross = excess > np.maximum(GROSS, SIGMAS * se)
    value_mc = float(ref.mean())
    value_se = float(ref.std(ddof=1) / np.sqrt(n_x))
    value_gap = value_mc - float(value)
    value_ok = abs(value_gap) <= max(GROSS, SIGMAS * value_se)
    worst = int(np.argmax(excess))
    return {
        "passed": bool(not gross.any() and value_ok), "candidates": int(len(Y)), "atoms": int(keep.sum()),
        "gross": int(gross.sum()), "worst_excess": float(excess[worst]), "worst_se": float(se[worst]),
        "worst_weight": float(w[worst]), "value": float(value), "value_mc": value_mc, "value_se": value_se,
        "value_gap": value_gap, "n_x": int(n_x), "seconds": time.perf_counter() - start,
    }


def require(rec: dict, what: str) -> None:
    """Raise `CertificateFailed` if the certificate `rec` of the build `what` failed."""
    if not rec["passed"]:
        raise CertificateFailed(
            f"{what}: certificate failed (spec 002 §6.5): {rec['gross']} of {rec['candidates']} candidates beyond "
            f"the margin, worst {rec['worst_excess']:+.2f} ± {rec['worst_se']:.2f} nats; the value is "
            f"{rec['value_gap']:+.3f} ± {rec['value_se']:.3f} nats off the atoms' mean")

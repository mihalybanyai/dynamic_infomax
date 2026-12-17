"""Exact outcome probabilities of a noisy static block tower, by quadrature along a chain.

Untrusted exploratory code for notes/block-towers.md §4. A single column of K unit-width
blocks in 2-D, numbered 0 (bottom) to K-1 (top). The observer sees the centre of block k at
x_k = c_k + sigma * eps_k, independently, as in static_tower_fisher.py. Let y_k be the
perceived centre of mass of blocks k..K-1 and M_k their mass. Interface k, between blocks k-1
and k, holds iff |y_k - x_{k-1}| <= 1/2, and

    y_{K-1} = x_{K-1},   y_{k-1} = r_{k-1} y_k + (1 - r_{k-1}) x_{k-1},   r_{k-1} = M_k / M_{k-1}.

x_{k-1} is independent of y_k, so y_k is a Markov chain and every probability is a product of
one-dimensional integrals. Masses enter only through r_1..r_{K-2}; the bottom block's mass
never matters. With H_k(y) the chance that interfaces 1..k all hold given y_k = y:

    H_0 = 1,   H_k(y) = int_{|x - y| <= 1/2} N(x; c_{k-1}, sigma^2) H_{k-1}(r y + (1-r) x) dx.

H_k is held on a uniform grid over y_k's mean +- REACH standard deviations and interpolated
cubically. Outcomes: 0 = stands; else the lowest interface that fails, and its side.
"""
import math

import numpy as np
from numba import njit, prange

REACH = 8.0                                          # half-range of the grids, in standard deviations
# Below FINE the kernels are narrow against the contact, so grid and quadrature are finer there.
FINE = 0.1
GL_FINE, GL = (np.array(np.polynomial.legendre.leggauss(n)) for n in (32, 20))
C = 1.0 / math.sqrt(2 * math.pi)


@njit(cache=True)
def Phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


@njit(cache=True)
def interp(H, lo, h, y):
    """Cubic Lagrange interpolation on a uniform grid; constant beyond its ends."""
    u = (y - lo) / h
    if u <= 0.0:
        return H[0]
    if u >= H.size - 1:
        return H[-1]
    i = min(max(int(u) - 1, 0), H.size - 4)
    t = u - i
    a, b, c, d = H[i], H[i + 1], H[i + 2], H[i + 3]
    return (-a * (t - 1) * (t - 2) * (t - 3) / 6 + b * t * (t - 2) * (t - 3) / 2
            - c * t * (t - 1) * (t - 3) / 2 + d * t * (t - 1) * (t - 2) / 6)


@njit(cache=True)
def outcome_probs(c, r, s, out):
    """Probabilities of the 1 + 2(K-1) outcomes of one tower, written to `out`.

    c[k] = true centre of block k; r[k] = M_{k+1} / M_k for k = 0..K-2; s = sigma.
    """
    K = c.size
    GRID = 201 if s < FINE else 101                  # grid points of H_k
    GLX, GLW = (GL_FINE[0], GL_FINE[1]) if s < FINE else (GL[0], GL[1])
    mu, var = np.empty(K), np.empty(K)               # mean and variance of y_k
    mu[K - 1], var[K - 1] = c[K - 1], s * s
    for k in range(K - 2, -1, -1):
        mu[k] = r[k] * mu[k + 1] + (1 - r[k]) * c[k]
        var[k] = r[k] ** 2 * var[k + 1] + (1 - r[k]) ** 2 * s * s
    H = np.ones(GRID)                                # H_{k-1}, on y_{k-1}'s grid
    for k in range(1, K):
        q = k - 1
        sd = math.sqrt(var[q])
        lo, h = mu[q] - REACH * sd, 2 * REACH * sd / (GRID - 1)
        # lowest failure at k: y_q weighted by H_q, times the chance that v = y_k - x_q is off
        vbar, vv = mu[k] - c[q], var[k] + s * s
        cov = r[q] * var[k] - (1 - r[q]) * s * s
        slope, rest = cov / var[q], math.sqrt(vv - cov * cov / var[q])
        left = right = 0.0
        for j in range(GRID):
            y = lo + j * h
            z = (y - mu[q]) / sd
            dens = C / sd * math.exp(-0.5 * z * z) * h * H[j]
            m = vbar + slope * (y - mu[q])
            left += dens * Phi((-0.5 - m) / rest)
            right += dens * Phi((m - 0.5) / rest)
        out[2 * k - 1], out[2 * k] = left, right
        # H_k on y_k's grid
        sdk = math.sqrt(var[k])
        lok, hk = mu[k] - REACH * sdk, 2 * REACH * sdk / (GRID - 1)
        new = np.empty(GRID)
        for j in range(GRID):
            y = lok + j * hk
            a, b = max(y - 0.5, c[q] - REACH * s), min(y + 0.5, c[q] + REACH * s)
            tot = 0.0
            if b > a:
                half, mid = 0.5 * (b - a), 0.5 * (a + b)
                for i in range(GLX.size):
                    x = mid + half * GLX[i]
                    z = (x - c[q]) / s
                    tot += GLW[i] * math.exp(-0.5 * z * z) * interp(H, lo, h, r[q] * y + (1 - r[q]) * x)
                tot *= half * C / s
            new[j] = tot
        H = new
    tot = 0.0
    sd = s
    h = 2 * REACH * sd / (GRID - 1)
    for j in range(GRID):
        z = -REACH + j * 2 * REACH / (GRID - 1)
        tot += C / sd * math.exp(-0.5 * z * z) * h * H[j]
    out[0] = tot


@njit(cache=True)
def fractions(logm, order, r):
    """r_k of the tower whose blocks, bottom to top, are `order`, with log masses `logm`."""
    K = order.size
    M = math.exp(logm[order[K - 1]])
    for k in range(K - 2, -1, -1):
        Mk = M + math.exp(logm[order[k]])
        r[k] = M / Mk
        M = Mk


@njit(parallel=True, cache=True)
def tower_probs(theta, orders, centres, s):
    """P[g, t, o]: outcome probabilities at log masses theta[g] for tower t."""
    G, T, K = theta.shape[0], orders.shape[0], orders.shape[1]
    P = np.empty((G, T, 2 * K - 1))
    for g in prange(G):
        r = np.empty(K - 1)
        for t in range(T):
            fractions(theta[g], orders[t], r)
            outcome_probs(centres[t], r, s, P[g, t])
    return P


@njit(parallel=True, cache=True)
def centre_probs(centres, r, s):
    """P[t, o] for towers of given centres, all with the same fractions r."""
    P = np.empty((centres.shape[0], 2 * centres.shape[1] - 1))
    for t in prange(centres.shape[0]):
        outcome_probs(centres[t], r, s, P[t])
    return P

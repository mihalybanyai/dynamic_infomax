"""The privileged-information priors `p_U` and `p_ref` (spec 002 §2.2, §3.5, §4.2).

`p_U` is uniform on `Theta` in its own coordinates (in `xi` in exp-decay). `p_ref` is
the ranked reference prior: `p_U` in the cones with the curvature knob off; otherwise
the two-group Berger–Bernardo formula of `[^3-schur]` by quadrature, once per ranking
in exp-decay.
"""
from __future__ import annotations

import numpy as np

from infomax.mixture import log0
from infomax.models import Model

RANKINGS: tuple[str, ...] = ("slowest", "fastest", "stiffest")
"""Exp-decay rankings (OQ-8); "stiffest" only at D = 2 (§4.2)."""


def rankings_at(D: int) -> tuple[str, ...]:
    """The exp-decay rankings `p_ref` is built for at dimension `D` (§4.2, OQ-8): none at
    `D = 1`, where every ranking gives Jeffreys; stiffest first at `D = 2` only."""
    if D <= 1:
        return ()
    return RANKINGS if D == 2 else ("slowest", "fastest")


def build_uniform(model: Model):
    """`p_U`: uniform on `Theta` in its own coordinates (§4.2).

    Exp-decay: uniform on the ordered cube in `xi`, density `D! / (hi - lo)^D`, i.e. each
    rate `k_mu ~ Exp(1)` before ordering on the whole manifold. Hypercone: density `1/W`.
    """
    from infomax.priors002 import ConeProductPrior, ExpDecayProductPrior, GridPrior002

    if model.family == "exp_decay":
        lo, hi = float(model.box.low[0]), float(model.box.high[0])
        width = hi - lo

        def log_h(xi):
            return np.full(np.shape(xi), -np.log(width))

        def log_H_interval(a, b):
            return np.log((np.asarray(b) - np.asarray(a)) / width)

        def inv_H(a, b, u):
            return a + (b - a) * u

        prior = ExpDecayProductPrior(
            "p_U", model, log_h, log_H_interval, lambda n, rng: model.box.sample_uniform(n, rng), inv_H=inv_H
        )
        from infomax.sampled import GRID_MAX_D, sampled_from

        return sampled_from(prior, model, "p_U") if model.D > GRID_MAX_D else prior  # §4.4, OQ-13
    if model.family == "hypercone":
        W = model.W
        if model.curvature == 1.0:
            return ConeProductPrior(
                "p_U", model, lambda t: np.full(np.shape(t), -np.log(W)), lambda n, rng: W * rng.uniform(size=n)
            )
        log_c = -float(model.box.log_volume)
        return GridPrior002(
            "p_U", model, lambda th: np.full(np.shape(th)[:-1], log_c), sampler=lambda n, rng: model.box.sample_uniform(n, rng),
            log_normaliser=0.0,
        )
    raise ValueError(f"no uniform prior for family {model.family!r}")


# ---------------------------------------------------------------------------
# Exp-decay at D = 2: the two coordinate rankings (Berger–Bernardo by quadrature)
# ---------------------------------------------------------------------------

_GL_V = np.polynomial.legendre.leggauss(64)


def _columns(model: Model, xi: np.ndarray) -> np.ndarray:
    """`dy/dxi_mu` as a function of `xi_mu` alone (exp-decay), shape (..., m)."""
    t = model.times
    return t * np.asarray(xi)[..., None] ** (t - 1.0) / model.D


def _bb_coordinate_log_density(model: Model, xi: np.ndarray, ranking: str, *, chunk: int = 8000) -> np.ndarray:
    """Unnormalised `log p_ref` at `D = 2` for slowest first (`psi = xi_2`, nuisance
    `xi_1 in [lo, psi]`) or fastest first (`psi = xi_1`, nuisance `xi_2 in [psi, hi]`):
    `j(lambda|psi) exp{∫ j(.|psi) log sqrt(Schur_psi)}` with `j` the conditional Jeffreys
    density (`[^3-schur]`). The nuisance integral uses `t = psi -+ (range) v^2`, which
    removes the logarithmic singularity of the Schur complement where the rates coincide."""
    lo, hi = float(model.box.low[0]), float(model.box.high[0])
    xi = np.atleast_2d(np.asarray(xi, dtype=float))
    v, wv = _GL_V
    v = 0.5 * (v + 1.0)
    wv = 0.5 * wv
    out = np.empty(xi.shape[0])
    for a in range(0, xi.shape[0], chunk):
        x = xi[a : a + chunk]
        if ranking == "slowest":
            psi, lam = x[:, 1], x[:, 0]
            span = psi - lo
            t = psi[:, None] - span[:, None] * v[None, :] ** 2
        else:
            psi, lam = x[:, 0], x[:, 1]
            span = hi - psi
            t = psi[:, None] + span[:, None] * v[None, :] ** 2
        jac = 2.0 * span[:, None] * v[None, :] * wv[None, :]  # dt for the GL rule in v
        # IR-3: where the nuisance range is a point (span 0) the conditional density is 0,
        # log 0 a true value; elsewhere everything is computed on the rows that have a range
        val = np.full(x.shape[0], -np.inf)
        ok = span > 0
        Jp = _columns(model, psi[ok])  # (n, m)
        Jt = _columns(model, t[ok])  # (n, q, m)
        g_tt = np.sum(Jt * Jt, axis=-1)
        if not np.all(g_tt > 0):
            raise FloatingPointError("p_ref: a nuisance node whose column vanishes")
        g_pt = np.sum(Jp[:, None, :] * Jt, axis=-1)
        # the Schur complement g_pp - g_pt^2 / g_tt as the squared residual of Jp off Jt:
        # non-negative by construction where the difference cancels to rounding
        resid = Jp[:, None, :] - (g_pt / g_tt)[..., None] * Jt
        schur = np.sum(resid * resid, axis=-1)
        if not np.all(schur > 0):
            raise FloatingPointError("p_ref: a Schur complement that vanishes at a nuisance node")
        root_t = np.sqrt(g_tt)
        norm = np.sum(jac[ok] * root_t, axis=1)
        E = np.sum(jac[ok] * root_t * 0.5 * np.log(schur), axis=1) / norm
        Jl = _columns(model, lam[ok])
        # IR-3: log0 gives -inf where lambda's column vanishes, a density truly 0
        val[ok] = 0.5 * log0(np.sum(Jl * Jl, axis=-1)) - np.log(norm) + E
        out[a : a + chunk] = val
    return out


# ---------------------------------------------------------------------------
# Exp-decay at D = 3, 4: the two coordinate rankings, tabulated in the ranked rate
# ---------------------------------------------------------------------------

NUISANCE_GL: int = 32
"""Gauss–Legendre nodes per axis of the other rates' integrals at `D >= 3` (docs DD-A2):
against 40 nodes, log-density errors below 1e-3 at `D = 4`."""
TABLE_NODES: int = 96
"""Nodes of the table in `z = log(d / (range - d))`, `d` the ranked rate's distance to the
end where the other rates' range collapses: crowded towards both ends, where `log Z` and `E`
vary fastest (docs DD-A2). Spline error below 1e-5 at `D = 3, 4`."""
TABLE_D_MIN: float = 1e-3
"""The table's smallest `d`, relative to the box's range. Below it the direct quadrature loses
precision at `D = 4` (the other rates' columns become nearly collinear); `log Z` and `E` are
extrapolated linearly in `z`, the power law they follow there, over a part of `Theta` that
holds about 1e-6 of the mass (docs DD-A2)."""
TABLE_E_MIN: float = 1e-6
"""The table's smallest distance to the far end, relative to the box's range. Within it the
values are held at the table's last: at `xi = 0`, fastest first's far end, they still move as
a small power of `psi` (the columns' `xi^(t - 1)` at times just above 1), by about 0.01 over an
interval of `psi` this narrow, which holds no measurable mass."""


def _ranked_split(model: Model, xi: np.ndarray, ranking: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The ranked rate `psi`, the other rates `lambda` (in order), and `psi`'s distance to
    the end of the box at which the other rates' range collapses: `lo` for slowest first
    (`psi = xi_D`, `lo <= lambda <= psi`), `hi` for fastest first (`psi = xi_1`,
    `psi <= lambda <= hi`)."""
    lo, hi = float(model.box.low[0]), float(model.box.high[0])
    if ranking == "slowest":
        return xi[:, -1], xi[:, :-1], xi[:, -1] - lo
    return xi[:, 0], xi[:, 1:], hi - xi[:, 0]


def _nuisance_integrals(model: Model, psi: np.ndarray, ranking: str, n: int = NUISANCE_GL) -> tuple[np.ndarray, np.ndarray]:
    """`log Z(psi)` and `E(psi)` of `[^3-schur]`'s formula for exp-decay at `D >= 3`:
    `Z = ∫ sqrt(det G(lambda)) dlambda` over the other rates' ordered range, and
    `E = ∫ sqrt(det G) (1/2) log S(psi, lambda) dlambda / Z`, with `G` the Gram matrix of the
    other rates' columns (it depends on them alone, since each column depends on its own
    rate) and `S` the Schur complement of `psi`, the squared residual of its column off theirs.

    Nested Gauss–Legendre on the ordered range: the rate next to `psi` at
    `psi -+ (range) v^2`, which removes the logarithmic singularity of `S` where it meets
    `psi` (as at `D = 2`), and each further rate a fraction `u` of the way from its neighbour
    to the far end. Every node lies strictly inside the range, so `det G` and `S` are
    positive there; a vanishing one raises."""
    lo, hi = float(model.box.low[0]), float(model.box.high[0])
    k = model.D - 1
    x, w = np.polynomial.legendre.leggauss(n)
    x, w = 0.5 * (x + 1.0), 0.5 * w
    U = np.stack([g.ravel() for g in np.meshgrid(*[x] * k, indexing="ij")], axis=-1)
    W = np.prod(np.stack([g.ravel() for g in np.meshgrid(*[w] * k, indexing="ij")], axis=-1), axis=-1)
    psi = np.atleast_1d(np.asarray(psi, dtype=float))
    logZ, E = np.empty(psi.size), np.empty(psi.size)
    for i, p in enumerate(psi):
        lam = np.empty((U.shape[0], k))
        if ranking == "slowest":
            span = p - lo
            lam[:, k - 1] = p - span * U[:, 0] ** 2
            jac = 2.0 * span * U[:, 0]
            for j in range(k - 2, -1, -1):
                reach = lam[:, j + 1] - lo
                lam[:, j] = lo + reach * U[:, k - 1 - j]
                jac = jac * reach
        else:
            span = hi - p
            lam[:, 0] = p + span * U[:, 0] ** 2
            jac = 2.0 * span * U[:, 0]
            for j in range(1, k):
                reach = hi - lam[:, j - 1]
                lam[:, j] = lam[:, j - 1] + reach * U[:, j]
                jac = jac * reach
        if not span > 0:
            raise ValueError("p_ref: the other rates' range is a point; the density there is 0")
        Q, R = np.linalg.qr(np.swapaxes(_columns(model, lam), -1, -2))  # (q, m, k)
        detG = np.prod(np.diagonal(R, axis1=-2, axis2=-1) ** 2, axis=-1)
        cp = _columns(model, p)
        resid = cp - np.einsum("qmk,qk->qm", Q, np.einsum("qmk,m->qk", Q, cp))
        S = np.sum(resid * resid, axis=-1)
        if not (np.all(detG > 0) and np.all(S > 0)):
            raise FloatingPointError("p_ref: a Gram determinant or Schur complement that vanishes inside the range")
        weight = W * jac * np.sqrt(detG)
        Z = float(np.sum(weight))
        logZ[i] = np.log(Z)
        E[i] = float(np.sum(weight * 0.5 * np.log(S))) / Z
    return logZ, E


class _RankedTable:
    """`log Z` and `E` (`_nuisance_integrals`) for one ranking, tabulated at `TABLE_NODES`
    points evenly spaced in `z = log(d / (range - d))` from `d = TABLE_D_MIN` to
    `range - d = TABLE_E_MIN` (both relative to the box's range) and interpolated by cubic
    splines in `z`; extrapolated linearly in `z` below the table and held at its last values
    beyond it (docs DD-A2)."""

    def __init__(self, model: Model, ranking: str) -> None:
        from scipy.interpolate import CubicSpline

        lo, hi = float(model.box.low[0]), float(model.box.high[0])
        self.lo, self.hi, self.span = lo, hi, hi - lo
        self.ranking = ranking
        self.d_min, self.e_min = TABLE_D_MIN * self.span, TABLE_E_MIN * self.span
        self.z_min = float(np.log(TABLE_D_MIN / (1.0 - TABLE_D_MIN)))
        self.z_max = float(np.log((1.0 - TABLE_E_MIN) / TABLE_E_MIN))
        z = np.linspace(self.z_min, self.z_max, TABLE_NODES)
        d = self.span / (1.0 + np.exp(-z))
        psi = lo + d if ranking == "slowest" else hi - d
        logZ, E = _nuisance_integrals(model, psi, ranking)
        self._splines = (CubicSpline(z, logZ), CubicSpline(z, E))

    def z_of(self, psi: np.ndarray) -> np.ndarray:
        """`z` at `psi`, `psi` strictly between the box's ends."""
        d = psi - self.lo if self.ranking == "slowest" else self.hi - psi
        return np.log(d) - np.log(self.span - d)

    def __call__(self, psi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """`(log Z, E)` at `psi`, at a positive distance from the collapsing end."""
        psi = np.asarray(psi, dtype=float)
        d = psi - self.lo if self.ranking == "slowest" else self.hi - psi
        if not np.all(d > 0):
            raise ValueError("p_ref: psi at the end where the other rates' range collapses")
        far = self.span - d <= self.e_min  # held at the table's last values (TABLE_E_MIN)
        z = np.full(psi.shape, self.z_max)
        z[~far] = self.z_of(psi[~far])
        below = z < self.z_min
        out = []
        for spline in self._splines:
            v = spline(np.maximum(z, self.z_min))
            v[below] += spline(self.z_min, 1) * (z[below] - self.z_min)
            out.append(v)
        return out[0], out[1]


PSI_CDF_NODES: int = 20001
"""Nodes of the ranked rate's distribution function (`_RankedLaw`), evenly spaced in `z`."""
PSI_Z_BELOW: float = 12.0
"""How far below the table, in `z`, the ranked rate's law runs: to `d` about `6e-9` of the
range, past which it holds no measurable mass (`exp(E)` falls as a power of `d` there)."""
REJECTION_BATCH: int = 200_000
"""Proposals per batch of `_RankedLaw.sample`."""
PREF_N_ANNEAL: int = 1000
"""Particles of `p_ref`'s annealed estimate at `D = 4` (§4.4, 2026-12-04): on 24 of fastest
first's thin points in tier 2a's cell they sat at -0.007 +- 0.066 nats from 8000 particles,
against +0.003 +- 0.049 for 2000, at half the cost."""


def _log_trapezoid(lf: np.ndarray, x: np.ndarray) -> float:
    """`log ∫ exp(lf) dx` by the trapezoid rule on the nodes `x`."""
    top = float(np.max(lf))
    g = np.exp(lf - top)
    return top + float(np.log(np.sum(0.5 * (g[1:] + g[:-1]) * np.diff(x))))


class _RankedLaw:
    """The normaliser and an exact sampler of exp-decay `p_ref` at `D >= 3` (docs DD-A2).

    Integrating the other rates out of `[^3-schur]`'s formula leaves `exp(E(psi))`, since the
    conditional Jeffreys factor `sqrt(det G) / Z(psi)` integrates to one over their range. So
    the normaliser is `log ∫ exp(E(psi)) dpsi`, by the trapezoid rule in `z` on
    `PSI_CDF_NODES` points.

    A draw proposes the others uniformly on their ordered range, of volume `V(psi)`, and
    accepts with probability `sqrt(det G(lambda)) / c_max^(D-1)`, where `c_max` is the largest
    column norm on the range. By Hadamard's inequality `sqrt(det G) <= prod |c_i|`, and with
    every observation time at least 1 the column norm increases with the rate, so `c_max` is
    the norm at the range's upper end. Given `psi` the accepted others follow the conditional
    Jeffreys law, and `psi` is accepted at the rate `a(psi) = Z(psi) / (V(psi) c_max^(D-1))`.
    So `psi` is proposed from `exp(E(psi)) / a(psi)` (inverse distribution function, linear
    between nodes), and the accepted draws' `psi` follow `exp(E(psi))`."""

    def __init__(self, model: Model, ranking: str, table: _RankedTable) -> None:
        if not np.all(model.times >= 1.0):
            raise ValueError("p_ref's sampler bounds the columns' norms assuming every observation time is at least 1")
        self.model, self.ranking, self.table = model, ranking, table
        z = np.linspace(table.z_min - PSI_Z_BELOW, table.z_max, PSI_CDF_NODES)
        d = table.span / (1.0 + np.exp(-z))
        psi = self._psi(d)
        logZ, E = table(psi)
        log_dpsi = np.log(d) + np.log1p(-d / table.span)  # dpsi/dz
        self.log_normaliser = _log_trapezoid(E + log_dpsi, z)
        k = model.D - 1
        _, b = self._range(psi)
        log_accept = (logZ - k * np.log(d) + float(np.sum(np.log(np.arange(1, k + 1))))
                      - k * np.log(np.linalg.norm(_columns(model, b), axis=-1)))
        lq = E + log_dpsi - log_accept
        g = np.exp(lq - np.max(lq))
        cdf = np.concatenate([[0.0], np.cumsum(0.5 * (g[1:] + g[:-1]) * np.diff(z))])
        self._z, self._cdf = z, cdf / cdf[-1]

    def _range(self, psi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The other rates' range `[a, b]` given `psi`; its length is `d`."""
        t = self.table
        if self.ranking == "slowest":
            return np.full(psi.shape, t.lo), psi
        return psi, np.full(psi.shape, t.hi)

    def _psi(self, d: np.ndarray) -> np.ndarray:
        t = self.table
        return t.lo + d if self.ranking == "slowest" else t.hi - d

    def sample(self, n: int, rng: np.random.Generator) -> np.ndarray:
        model, t, k = self.model, self.table, self.model.D - 1
        out, have = [], 0
        while have < n:
            z = np.interp(rng.random(REJECTION_BATCH), self._cdf, self._z)
            psi = self._psi(t.span / (1.0 + np.exp(-z)))
            a, b = self._range(psi)
            lam = np.sort(a[:, None] + (b - a)[:, None] * rng.random((psi.size, k)), axis=1)
            cols = _columns(model, lam)  # (n, k, m)
            log_cmax = np.log(np.linalg.norm(_columns(model, b), axis=-1))
            log_norms = np.log(np.linalg.norm(cols, axis=-1))
            # two stages, one acceptance `sqrt(det G) / c_max^k`: the norms' product first
            # (cheap), then the Gram determinant's share of it, for the survivors only
            keep = np.log(rng.random(psi.size)) < np.sum(log_norms, axis=1) - k * log_cmax
            _, R = np.linalg.qr(np.swapaxes(cols[keep], -1, -2))
            log_vol = np.sum(np.log(np.abs(np.diagonal(R, axis1=-2, axis2=-1))), axis=-1)
            second = np.log(rng.random(int(keep.sum()))) < log_vol - np.sum(log_norms[keep], axis=1)
            idx = np.flatnonzero(keep)[second]
            draws = np.column_stack([lam[idx], psi[idx]]) if self.ranking == "slowest" else np.column_stack([psi[idx], lam[idx]])
            out.append(draws)
            have += draws.shape[0]
        return np.concatenate(out)[:n]


def _bb_ranked_log_density(model: Model, xi: np.ndarray, ranking: str, table: _RankedTable,
                           *, chunk: int = 20000) -> np.ndarray:
    """Unnormalised `log p_ref` at `D >= 3` for slowest or fastest first:
    `(1/2) log det G(lambda) - log Z(psi) + E(psi)`, the formula of `[^3-schur]` with the
    conditional Jeffreys factor `sqrt(det G) / Z` (docs DD-A2)."""
    xi = np.atleast_2d(np.asarray(xi, dtype=float))
    out = np.empty(xi.shape[0])
    for a in range(0, xi.shape[0], chunk):
        psi, lam, d = _ranked_split(model, xi[a : a + chunk], ranking)
        # IR-3: where two rates coincide, sqrt(det G) vanishes, and where the other rates'
        # range is a point (d = 0) so does the conditional density: log 0, a true value
        # (the density is 0 on these sets of measure zero); everything else on the rows
        # that have neither
        val = np.full(psi.size, -np.inf)
        ok = (d > 0) & np.all(np.diff(lam, axis=1) > 0, axis=1)
        _, R = np.linalg.qr(np.swapaxes(_columns(model, lam[ok]), -1, -2))
        r = np.abs(np.diagonal(R, axis1=-2, axis2=-1))
        if not np.all(r > 0):
            raise FloatingPointError("p_ref: a Gram determinant that vanishes off the diagonal")
        logZ, E = table(psi[ok])
        val[ok] = np.sum(np.log(r), axis=-1) - logZ + E
        out[a : a + chunk] = val
    return out


# ---------------------------------------------------------------------------
# Exp-decay at D = 2: stiffest first, along the sloppy eigenvector's integral curves
# ---------------------------------------------------------------------------

THETA_RANGE: tuple[float, float] = (-4.0, 9.0)
"""Log decay times beyond which a rate is frozen (`xi = 1`) or gone (`xi = 0`) at every
observation time: the integral curves are traced inside this range (DD-R1)."""


def _theta_range(model: Model) -> tuple[float, float]:
    """Log decay times inside which the integral curves are traced: `THETA_RANGE`, cut to the
    model's `Theta` (the matched box spans `[0, log 5]`). Curves are clipped to `Theta` before
    their lengths are taken, so the matched box's prior is its own Berger–Bernardo prior, not
    the whole manifold's (red team F4). On the whole manifold the range is `THETA_RANGE`."""
    def log_time(xi: float) -> float:
        # IR-3: -inf and +inf at the box's edges 0 and 1 are true limits, read only by max/min
        return -np.inf if xi <= 0 else (np.inf if xi >= 1 else float(-np.log(-np.log(xi))))

    b_lo, b_hi = log_time(float(model.box.low[0])), log_time(float(model.box.high[0]))
    return max(THETA_RANGE[0], b_lo), min(THETA_RANGE[1], b_hi)


def _xi_of(theta):
    return np.exp(-np.exp(-np.asarray(theta, float)))


def _theta_of(xi):
    xi = np.clip(np.asarray(xi, float), 1e-300, 1.0 - 1e-16)
    return -np.log(-np.log(xi))


def _g_theta(model: Model, th: np.ndarray) -> np.ndarray:
    """The metric in log decay times (noise 1), shape (n, 2, 2)."""
    xi = _xi_of(th)
    dxi = xi * np.exp(-th)
    J = _columns(model, xi) * dxi[..., None]  # (n, 2, m)
    return np.einsum("nam,nbm->nab", J, J)


def _eig(g: np.ndarray):
    a, b, c = g[:, 0, 0], g[:, 0, 1], g[:, 1, 1]
    phi = 0.5 * np.arctan2(2.0 * b, a - c)
    tr, det = a + c, a * c - b * b
    disc = np.sqrt(np.maximum(0.25 * (a - c) ** 2 + b * b, 0.0))
    return phi, 0.5 * tr + disc, np.maximum(0.5 * tr - disc, 0.0)


def _grad_phi(model: Model, th: np.ndarray, h: float = 1e-5) -> np.ndarray:
    out = np.empty_like(th)
    for d in range(2):
        e = np.zeros(2)
        e[d] = h
        dp = _eig(_g_theta(model, th + e))[0] - _eig(_g_theta(model, th - e))[0]
        dp = (dp + 0.5 * np.pi) % np.pi - 0.5 * np.pi
        out[:, d] = dp / (2 * h)
    return out


def _trace(model: Model, seeds: np.ndarray, *, h: float = 0.02, max_steps: int = 1500,
           bounds: tuple[float, float] | None = None):
    """Integral curves of the sloppy eigenvector field through each seed (log-time
    coordinates), both ways, until the diagonal or `bounds` (`_theta_range`). Returns, per seed, the
    positions and the running `log a` (the integrating factor, `d log a/ds = v_1 . grad phi`)
    and eigenvalues along the curve, ordered from one end to the other."""
    lo, hi = _theta_range(model) if bounds is None else bounds

    def direction(th, prev):
        phi, _, _ = _eig(_g_theta(model, th))
        u = np.column_stack([-np.sin(phi), np.cos(phi)])
        flip = np.sum(u * prev, axis=1) < 0
        u[flip] *= -1.0
        return u

    curves = []
    for sign in (1.0, -1.0):
        th = seeds.copy()
        n = th.shape[0]
        phi0, _, _ = _eig(_g_theta(model, th))
        u0 = np.column_stack([-np.sin(phi0), np.cos(phi0)])
        # orient: forward runs toward theta_2 - theta_1 growing (away from the diagonal)
        u0 *= np.where((u0[:, 1] - u0[:, 0]) >= 0, 1.0, -1.0)[:, None]
        prev = sign * u0
        pts = [th.copy()]
        alive = np.ones(n, dtype=bool)
        for _ in range(max_steps):
            if not np.any(alive):
                break
            k1 = direction(th, prev)
            k2 = direction(th + 0.5 * h * k1, k1)
            k3 = direction(th + 0.5 * h * k2, k2)
            k4 = direction(th + h * k3, k3)
            step = (k1 + 2 * k2 + 2 * k3 + k4) / 6.0
            step /= np.linalg.norm(step, axis=1, keepdims=True)
            new = np.where(alive[:, None], th + h * step, th)
            out = (new[:, 1] - new[:, 0] <= 1e-6) | np.any(new < lo, axis=1) | np.any(new > hi, axis=1)
            alive &= ~out
            th = np.where(alive[:, None], new, th)
            prev = np.where(alive[:, None], step, prev)
            pts.append(np.where(alive[:, None], th, np.nan))
        curves.append(np.stack(pts, axis=1))  # (n, steps, 2)
    fwd, bwd = curves
    result = []
    for i in range(seeds.shape[0]):
        b = bwd[i][~np.isnan(bwd[i][:, 0])][::-1]
        f = fwd[i][~np.isnan(fwd[i][:, 0])][1:]
        result.append(np.concatenate([b, f], axis=0))
    return result


def _curve_fields(model: Model, curve: np.ndarray):
    """`r = log n - mean_g(log n) - log L` at each point of one curve (DD-R1)."""
    g = _g_theta(model, curve)
    phi, l1, l2 = _eig(g)
    seg = np.diff(curve, axis=0)
    ds = np.linalg.norm(seg, axis=1)
    u = seg / np.maximum(ds[:, None], 1e-300)
    v1 = np.column_stack([u[:, 1], -u[:, 0]])
    mid = 0.5 * (curve[1:] + curve[:-1])
    dlog_a = np.sum(v1 * _grad_phi(model, mid), axis=1) * ds
    log_a = np.concatenate([[0.0], np.cumsum(dlog_a)])
    log_n = log_a - 0.5 * np.log(np.maximum(l1, 1e-300))
    speed = np.sqrt(l2)
    dsg = 0.5 * (speed[1:] + speed[:-1]) * ds
    L = float(np.sum(dsg))
    mean_log_n = float(np.sum(0.5 * (log_n[1:] + log_n[:-1]) * dsg) / L)
    return log_n - mean_log_n - np.log(L)


class _StiffestField:
    """`log(p_ref / p_J)` for stiffest first at `D = 2`, interpolated in log decay times
    from a family of integral curves seeded along the diagonal and inside the domain."""

    def __init__(self, model: Model) -> None:
        from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator

        lo, hi = self._bounds = _theta_range(model)
        c = np.linspace(lo + 0.05, hi - 0.05, 160)
        seeds = [np.column_stack([c - 1e-3, c + 1e-3])]
        width = hi - lo
        offsets = (1.5, 4.0, 8.0) if width >= THETA_RANGE[1] - THETA_RANGE[0] else tuple(f * width for f in (0.15, 0.4, 0.8))
        for off in offsets:
            cc = c[(c + off) < hi]
            seeds.append(np.column_stack([cc, cc + off]))
        seeds = np.concatenate(seeds)
        pts, vals = [], []
        for curve in _trace(model, seeds):
            if curve.shape[0] < 3:
                continue
            r = _curve_fields(model, curve)
            ok = np.isfinite(r)
            pts.append(curve[ok][::2])
            vals.append(r[ok][::2])
        P, V = np.concatenate(pts), np.concatenate(vals)
        self._lin = LinearNDInterpolator(P, V)
        self._near = NearestNDInterpolator(P, V)

    def __call__(self, xi: np.ndarray) -> np.ndarray:
        th = np.clip(_theta_of(xi), self._bounds[0], self._bounds[1])
        out = self._lin(th)
        bad = ~np.isfinite(out)
        if np.any(bad):
            out[bad] = self._near(th[bad])
        return out


def _segment_param(p0, p1, a, b):
    """Parameter along `p0 -> p1` where segment `a -> b` crosses it, or NaN."""
    d1, d2 = p1 - p0, b - a
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-15:
        return np.nan
    w = a - p0
    t = (w[0] * d2[1] - w[1] * d2[0]) / den
    u = (w[0] * d1[1] - w[1] * d1[0]) / den
    return t if (0.0 <= t <= 1.0 and 0.0 <= u <= 1.0) else np.nan


DEFAULT_TRANSVERSAL = np.array([[0.05, 0.6], [0.6, 0.95]])
"""A segment in `xi` across the sloppy curves (used when none is given)."""


def build_pref(model: Model, ranking: str | None = None, *, transversal: np.ndarray | None = None):
    """`p_ref` for the cones (`ranking=None`) or one exp-decay ranking (§4.2).

    `transversal` chooses the curve from which the stiffest-direction coordinate is
    traced; the prior must not depend on it (T15(e)). The stiffest-first density is
    computed from the labelling-free form of the Berger–Bernardo formula,
    `p_ref / p_J ∝ n(theta) / (L(psi) G(psi))` with `n = |d psi|_{g^-1}`, `L` the curve's
    Fisher length and `G` the Fisher-length geometric mean of `n` along it, in which any
    relabelling of `psi` cancels (DD-R1); the transversal enters `ranking_coordinate` only.
    """
    from infomax.jeffreys import build_jeffreys
    from infomax.priors002 import GridPrior002

    if model.family == "hypercone":
        if ranking is not None:
            raise ValueError("the cones have one ranking (relevant direction first)")
        if model.curvature == 1.0:
            prior = build_uniform(model)
            prior.name = "p_ref"
            return prior
        return _cone_pref_with_curvature(model)
    if model.family != "exp_decay":
        raise ValueError(f"no reference prior for family {model.family!r}")
    if ranking not in RANKINGS:
        raise ValueError(f"ranking must be one of {RANKINGS}")
    if model.D == 1:
        prior = build_jeffreys(model)
        prior.name = f"p_ref[{ranking}]"
        return prior
    if model.D >= 3:
        if ranking == "stiffest":
            raise ValueError("stiffest first enters at D = 2 only: its hyperplane field does not integrate (§4.2)")
        if model.D > 4:
            raise ValueError("exp-decay p_ref is built by quadrature at D <= 4 (coverage table, §4.2)")
        name = f"p_ref[{ranking}]"
        table = _RankedTable(model, ranking)
        law = _RankedLaw(model, ranking, table)
        prior = GridPrior002(name, model, lambda xi: _bb_ranked_log_density(model, xi, ranking, table),
                             sampler=law.sample, log_normaliser=law.log_normaliser)
        prior.table = table
        if model.D == 3:
            return prior
        # at D = 4 the grid loses 2-6% of the mass, as it does Jeffreys' (5%), and the prior is
        # carried as a cloud of its exact draws, as Jeffreys is (docs DD-A2, DD-Q4)
        from infomax.sampled import sampled_from

        # its density stays finite where the ranked rate meets another: slowest first's thin
        # points take the per-point estimate in ordered coordinates, fastest first's the
        # annealed one, since neither per-point form holds at its faces (§4.4, 2026-12-03);
        # its annealed estimate takes PREF_N_ANNEAL particles (§4.4, 2026-12-04)
        cloud = sampled_from(prior, model, name, thin_route="ordered" if ranking == "slowest" else "annealed",
                             n_anneal=PREF_N_ANNEAL)
        cloud.table = table
        return cloud
    if ranking in ("slowest", "fastest"):
        prior = GridPrior002(f"p_ref[{ranking}]", model, lambda xi: _bb_coordinate_log_density(model, xi, ranking))
        return prior
    field = _StiffestField(model)
    p_J = build_jeffreys(model)

    def log_unnorm(xi):
        return p_J._log_density_unnorm(xi) + field(xi)

    prior = GridPrior002("p_ref[stiffest]", model, log_unnorm)
    prior.transversal = DEFAULT_TRANSVERSAL if transversal is None else np.asarray(transversal, float)
    return prior


def ranking_coordinate(
    model: Model, ranking: str, theta: np.ndarray, *, transversal: np.ndarray | None = None
) -> np.ndarray:
    """`psi(theta)`, the coordinate a ranking names (§3.5, §4.2): `xi_D` for slowest first,
    `xi_1` for fastest first, and for stiffest first the label of the sloppy eigenvector's
    integral curve through `theta`, traced from `transversal`: the parameter in `[0, 1]`
    along the transversal segment (in `xi`) where the curve crosses it, or, for a curve
    that misses it, that of the transversal point closest to the curve (DD-R1)."""
    theta = np.atleast_2d(np.asarray(theta, dtype=float))
    if ranking == "slowest":
        return theta[:, -1]
    if ranking == "fastest":
        return theta[:, 0]
    if ranking != "stiffest" or model.D != 2:
        raise ValueError("stiffest first is defined at D = 2 only")
    tr = DEFAULT_TRANSVERSAL if transversal is None else np.asarray(transversal, float)
    p0, p1 = tr[0], tr[1]
    lo, hi = _theta_range(model)
    seeds = np.clip(_theta_of(theta), lo + 1e-3, hi - 1e-3)
    seeds[:, 1] = np.maximum(seeds[:, 1], seeds[:, 0] + 2e-6)
    out = np.empty(theta.shape[0])
    d = p1 - p0
    for i, curve in enumerate(_trace(model, seeds)):
        xi = _xi_of(curve)
        hit = np.nan
        for k in range(xi.shape[0] - 1):
            hit = _segment_param(p0, p1, xi[k], xi[k + 1])
            if np.isfinite(hit):
                break
        if not np.isfinite(hit):
            t = np.clip(((xi - p0) @ d) / (d @ d), 0.0, 1.0)
            dist = np.linalg.norm(p0 + t[:, None] * d - xi, axis=1)
            hit = float(t[np.argmin(dist)])
        out[i] = hit
    return out


# ---------------------------------------------------------------------------
# The cone with the curvature knob on
# ---------------------------------------------------------------------------


def _cone_pref_with_curvature(model: Model):
    """Berger–Bernardo with `theta_1` first and the cross-section as the rest, by
    quadrature over each cross-section (`[^3-schur]`); `norm(theta_1)` and the exponent are
    interpolated in `theta_1` between Gauss–Legendre nodes."""
    from infomax.models import require_curvature_range
    from infomax.priors002 import GridPrior002
    from infomax.quadrature import cone_theta1_rule

    require_curvature_range(model)  # 2 <= D <= 4; at D = 1 this crashed on an empty stack (red team F7)
    D = model.D
    t1, _ = cone_theta1_rule(model.W, model.sigma_eff, q=4, cell=0.5)
    gx, gw = np.polynomial.legendre.leggauss(2)
    axes, wts = [], []
    for d in range(1, D):
        n_cells = 24 if d == 1 else 4
        edges = np.linspace(0.0, 1.0, n_cells + 1)
        h = np.diff(edges)
        axes.append((edges[:-1, None] + 0.5 * h[:, None] * (gx + 1.0)).ravel())
        wts.append((0.5 * h[:, None] * gw).ravel())
    mesh = np.meshgrid(*axes, indexing="ij")
    wmesh = np.meshgrid(*wts, indexing="ij")
    cross = np.stack([g.ravel() for g in mesh], axis=-1)
    cw = np.prod(np.stack([g.ravel() for g in wmesh], axis=-1), axis=-1)

    def parts(theta):
        g = model.fim(theta)
        _, logdet = np.linalg.slogdet(g)
        _, logdet_perp = np.linalg.slogdet(g[..., 1:, 1:])
        return 0.5 * logdet_perp, 0.5 * (logdet - logdet_perp)

    log_norm = np.empty(t1.size)
    E = np.empty(t1.size)
    for k, t in enumerate(t1):
        th = np.column_stack([np.full(cross.shape[0], t), cross])
        half_ld_perp, half_log_schur = parts(th)
        root = np.exp(half_ld_perp - half_ld_perp.max())
        nrm = np.sum(cw * root)
        log_norm[k] = np.log(nrm) + half_ld_perp.max()
        E[k] = np.sum(cw * root * half_log_schur) / nrm

    # interpolate the smooth remainder of log norm: the cross-section's volume scales as
    # r(theta_1)^(D-1) outside the warped ball, which is singular in log at the tip
    log_r = lambda x: (D - 1) * np.log(np.maximum(model.taper_r(x), 1e-300))
    rem = log_norm - log_r(t1)

    def log_unnorm(theta):
        theta = np.atleast_2d(theta)
        half_ld_perp, _ = parts(theta)
        x = theta[:, 0]
        return half_ld_perp - (np.interp(x, t1, rem) + log_r(x)) + np.interp(x, t1, E)

    return GridPrior002("p_ref", model, log_unnorm)

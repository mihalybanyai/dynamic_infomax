"""Continuous priors beyond the quadrature grids (spec 002 §4.2, §4.4, OQ-13; DD-Q4).

Exp-decay's tensor grids in `xi` grow combinatorially with `D`, and Jeffreys' grid loses mass
where rates nearly coincide from `D = 4` (2026-11-26). There a continuous prior is a weighted
cloud of its own draws (`SampledPrior`, a `CloudPrior`). Its marginal is the mixture over the
cloud where the cloud has draws near `x`. Where the prior is thin near `x`, the cloud has none,
and `per_point_log_marginal` estimates `log m(x)` by importance sampling from the posterior
itself, found by optimisation in log decay times (OQ-14). `_lmn` routes between the two, so
`log_marginal` and `log_predictive` both use the routed marginal.

Jeffreys is sampled by adaptive importance sampling in unordered log decay times
`theta = -log(-log xi)`, where its density is `sqrt(det g)` times the Jacobian of `xi`
(Jeffreys is invariant) and symmetric under swapping rates. The first round draws independent
Student-t log times (`T_DF` degrees of freedom); each later round draws from a Gaussian kernel
density of the previous weighted cloud, with `ALPHA` of the first law as the defensive part.
Toward slow rates (`theta -> +inf`) Jeffreys' density in log time falls only exponentially, so
a normal defensive part left the weights unbounded there: at `D = 7` one final draw took
about 5000 times the mean weight and left 15 effective draws of 20000 (2026-11-26). The t's
polynomial tails bound them. Rounds stop once `log Z` has varied by less than `LOGZ_TOL` over
three rounds; a last round of `N_CLOUD` draws gives the cloud and the normaliser. A last round
whose effective sample share falls below `FINAL_ESS_SHARE` of the adaptive rounds' median is
redrawn, at most `FINAL_REDRAWS` times. A build that stays collapsed, or whose last round keeps
less than `JEFFREYS_ANNEAL_BELOW` effective, anneals from the first law to Jeffreys instead
(`_anneal_jeffreys`). Builds are deterministic
(`SAMPLED_SEED`), since the builders take no generator (`skills/manage-randomness.md`, rule 7).
"""
from __future__ import annotations

import hashlib
import itertools
import math
import warnings
from math import lgamma

import numpy as np
import scipy.optimize
import scipy.special
import scipy.stats

from infomax.mixture import log0, log_normal_iso, mixture_logpdf
from infomax.models import Model
from infomax.priors002 import CloudPrior, _model_key

SAMPLED_SEED: int = 20261126
N_CLOUD: int = 20000
N_ROUND: int = 8000
ALPHA: float = 0.1
T_DF: float = 3.0
"""Degrees of freedom of the defensive Student-t in log time: tails heavier than Jeffreys'."""
LOGZ_TOL: float = 0.02
MAX_ROUNDS: int = 15
FINAL_ESS_SHARE: float = 0.5
FINAL_REDRAWS: int = 3
JEFFREYS_SAMPLED_FROM_D: int = 4
"""Exp-decay `p_J` is sampled from this `D` (its grid misses 5% of the mass at `D = 4`)."""
JEFFREYS_ANNEAL_BELOW: float = 0.02
"""A Jeffreys build whose last importance-sampling round keeps less than this share effective
is redone by annealing from the first law (`_anneal_jeffreys`): at `D = 11` importance
sampling kept 0.1-0.2% (2026-11-26)."""
JEFFREYS_MIN_INSIDE: int = 1000
"""A Jeffreys build raises when fewer of its first law's draws than this fall inside `Theta`
(of `N_ROUND` for importance sampling, of `N_CLOUD` for annealing). The law is truncated to
`Theta`'s range, so this guards the construction itself: untruncated on the matched box, 59
of 20000 fell inside at `D = 6` and `log Z` came out 6 nats off (red team F3, 2026-11-27)."""
JEFFREYS_WARN_ESS: float = 20.0
"""A Jeffreys cloud warns when it keeps fewer effective draws than this: `1 / sum w^2`, and for
an annealed cloud of equal weights its number of distinct particles (DD-Q4; red team m8). At
`D = 7` one build kept 15 effective draws and said nothing (2026-11-26)."""
GRID_MAX_D: int = 5
"""Exp-decay product laws (`p_U`, `p_LN`) keep their grids up to this `D` (843k nodes at `D = 5`)."""
N_PROPOSAL: int = 1000
N_CENTRES: int = 200
LOCAL_SHARE: float = 0.8
"""The superseded kernel estimator's settings (`kernel_log_marginal`)."""

# the per-point estimate (§4.4, OQ-14)
N0_THIN: float = 300.0
"""A point is thin, and estimated per point, when the cloud weighted by its likelihood keeps
fewer effective draws than this. The cloud's mixture is an importance-sampling estimate of
`m(x)` with the prior as proposal, so its relative error is about `1 / sqrt(n0)`. At `D = 3`,
over 896 data at thin and typical states, the cloud's error per datum was at most 0.056 nats
for `n0 >= 300` and up to 0.26 for `n0 >= 100` (2026-11-26)."""
N_PER_POINT: int = 1000
N_STARTS: int = 3
MAX_MODES: int = 3
T_NU: tuple[float, float] = (5.0, 3.0)
CORE_SCALE: tuple[float, float] = (1.5, 2.0)
WIDE_SCALE: float = 3.0
WIDE_SHARE: float = 0.2
THETA_RANGE: tuple[float, float] = (-8.0, 35.0)
"""Log decay times the mode search may visit: beyond them `xi` rounds to 0 or 1 in double
precision."""
EIG_FLOOR: float = 1e-2
"""Laplace precision floor: a flat direction gets a scale of 10 log-time units."""
CLUSTER_GAP: float = 6.0
"""Neighbouring sorted mode coordinates closer than this many core scales share a block."""
MAX_GROUP: int = 5040
"""At most this many relabellings (7!); larger blocks are split at their widest gap."""
PERM_CHUNK: int = 256
PER_POINT_MAX_D: int = 5
"""Above this `D` the routed marginal is not validated (OQ-14); it runs there with a warning."""
MEMO_MAX: int = 200_000
"""Thin points' routed `log m` kept per sampled prior, keyed by model, noise and the point's
bytes; the estimates are deterministic functions of the point, so the memo changes no number.
`log_predictive` asks again for the marginal at `x-bar` that `log_marginal` has computed."""
ANNEAL_BELOW: float = 50.0
"""A per-point estimate with fewer effective draws than this is replaced by the annealed one
(at `D = 5` the bell-shaped proposal kept 0.1% on one of Jeffreys' faces, 2026-11-26)."""
PER_POINT_WALL: float = 1e6
"""In the ordered per-point estimate's mode search, a state of zero target stands as a wall
this far above the best start's objective (§4.4): finite, so the optimisers' arithmetic stays
finite where a 1e300 stand-in overflowed in Powell's line search (2026-12-04, IR-3), and far
above any objective the search meets near a mode (under 1e4 at `D = 4`)."""
THIN_ROUTES: tuple[str, ...] = ("unordered", "ordered", "annealed")
"""The estimates a sampled prior's thin points can take first (`SampledPrior.thin_route`; §4.4,
2026-12-03)."""

# the annealed per-point estimate (§4.4, OQ-14)
N_ANNEAL: int = 2000
"""Particles of the annealed estimate."""
ANNEAL_ESS: float = 0.8
"""Each tempering step is chosen so that its incremental weights keep this share effective."""
ANNEAL_MOVES: int = 10
"""Random-walk Metropolis moves per tempering step."""
ANNEAL_MAX_STEPS: int = 2000
"""Settings chosen at D = 5 against p_LN's exact grid and at D = 7 on two-run agreement, among
(particles, ESS share, moves) in {(1000, .5, 5), (1000, .9, 5), (1000, .5, 20), (1000, .9, 20),
(2000, .8, 10), (500, .95, 20)}: run-to-run spread 0.06-0.08 nats at D = 5 faces, 1.2 s per
point (2026-11-26). A sampled prior may take fewer particles (`SampledPrior.n_anneal`)."""
POSTERIOR_MEMO_MAX: int = 2048
"""Final particles of the annealed runs at `x-bar` kept per sampled prior whose thin points
anneal directly, for the predictive's continuation (§4.4, 2026-12-04): about 32 KB each at
1000 particles and `D = 4`. The runs are deterministic functions of the point, so a particle
set dropped from the memo is drawn again, identically."""


def _theta_of(xi):
    """Log decay time `-log(-log xi)`, finite at the faces (`xi` clipped to (1e-300, 1 - 1e-16))."""
    return -np.log(-np.log(np.clip(xi, 1e-300, 1.0 - 1e-16)))


def _laplace_cov(obj, mu: np.ndarray, h: float = 1e-3) -> np.ndarray:
    """The inverse of `obj`'s finite-difference Hessian at `mu`, eigenvalues floored at
    `EIG_FLOOR`; a unit covariance if the Hessian is not finite (a mode on a bound)."""
    D = mu.size
    E = np.eye(D) * h
    H = np.empty((D, D))
    for i in range(D):
        for j in range(i, D):
            H[i, j] = H[j, i] = (obj(mu + E[i] + E[j]) - obj(mu + E[i] - E[j]) - obj(mu - E[i] + E[j])
                                 + obj(mu - E[i] - E[j])) / (4 * h * h)
    if not np.all(np.isfinite(H)) or np.max(np.abs(H)) > 1e250:
        return np.eye(D)
    w, V = np.linalg.eigh(H)
    return (V / np.maximum(w, EIG_FLOOR)) @ V.T


def _clusters(mu: np.ndarray, scale: np.ndarray) -> list[np.ndarray]:
    """Blocks of consecutive coordinates of the sorted `mu` closer than `CLUSTER_GAP` scales,
    split at their widest gap until the within-block permutations number at most `MAX_GROUP`."""
    gaps = np.diff(mu) / (CLUSTER_GAP * np.maximum(scale[:-1], scale[1:]))
    cuts = set((np.flatnonzero(gaps >= 1.0) + 1).tolist())
    while True:
        edges = [0] + sorted(cuts) + [mu.size]
        blocks = [np.arange(a, b) for a, b in zip(edges[:-1], edges[1:])]
        if np.prod([math.factorial(len(b)) for b in blocks]) <= MAX_GROUP:
            return blocks
        inner = max(blocks, key=len)[1:]
        cuts.add(int(inner[np.argmax(gaps[inner - 1])]))


def _laplace_cov_of(log_f, mu: np.ndarray, h: float = 1e-3) -> np.ndarray:
    """`_laplace_cov` for `-log_f`, its probes evaluated in one call: the inverse of the
    finite-difference Hessian at `mu`, eigenvalues floored at `EIG_FLOOR`; a unit covariance,
    by an explicit branch, where a probe meets a state of zero target (a mode on a wall)."""
    D = mu.size
    E = np.eye(D) * h
    pairs = [(i, j) for i in range(D) for j in range(i, D)]
    probes = np.array([mu + a * E[i] + b * E[j] for i, j in pairs for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1))])
    v = log_f(probes)
    if not np.all(np.isfinite(v)):
        return np.eye(D)
    H = np.empty((D, D))
    for k, (i, j) in enumerate(pairs):
        pp, pm, mp, mm = v[4 * k: 4 * k + 4]
        H[i, j] = H[j, i] = -(pp - pm - mp + mm) / (4 * h * h)
    w, V = np.linalg.eigh(H)
    return (V / np.maximum(w, EIG_FLOOR)) @ V.T


def _block_permutations(blocks: list[np.ndarray]) -> np.ndarray:
    """Every permutation of the coordinates that permutes within each block, as index rows."""
    parts = [list(itertools.permutations(b.tolist())) for b in blocks]
    return np.array([sum((list(q) for q in combo), []) for combo in itertools.product(*parts)], dtype=int)


def _u_of_theta(th: np.ndarray) -> np.ndarray:
    """Ordered log decay times to `u = (theta_(1), log gaps)`; gaps floored at `1e-13`."""
    th = np.sort(np.atleast_2d(th), axis=-1)
    return np.concatenate([th[:, :1], np.log(np.maximum(np.diff(th, axis=-1), 1e-13))], axis=-1)


def _theta_of_u(u: np.ndarray) -> np.ndarray:
    """`u = (theta_(1), log gaps)` to ordered log decay times. The log gaps of the states the
    samplers reach are a few units at most (`THETA_RANGE` spans 13); one large enough for
    `exp` to overflow is a bug and raises (IR-3)."""
    u = np.atleast_2d(u)
    steps = np.exp(u[:, 1:])
    return u[:, :1] + np.concatenate([np.zeros((len(u), 1)), np.cumsum(steps, axis=-1)], axis=-1)


TH_MIN: float = -700.0
"""Below this log decay time `exp(-theta)` overflows (IR-3): the rate is 0 to double
precision, and the density in log time, which carries `dxi/dtheta = exp(-e^-theta - theta)`,
is truly 0 there."""


def _log_time_edges(xi: np.ndarray) -> np.ndarray:
    """`-log(-log xi)` for box edges in `[0, 1]`: `-inf` at 0 and `+inf` at 1, true limits
    (IR-3), read by `np.isinf`, comparisons and the t law's cdf, which is exact there."""
    xi = np.asarray(xi, dtype=float)
    out = np.where(xi <= 0, -np.inf, np.inf)
    inner = (xi > 0) & (xi < 1)
    out[inner] = -np.log(-np.log(xi[inner]))
    return out


def _xi_and_log_jac(th: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Rates `xi = exp(-e^-theta)` and `sum_mu log dxi_mu/dtheta_mu = sum_mu (-e^-theta_mu -
    theta_mu)` for rows of log decay times. A row with a log time below `TH_MIN` has rate 0
    there and log Jacobian `-inf`, the true limit, set without computing `e^-theta` (IR-3)."""
    th = np.atleast_2d(np.asarray(th, dtype=float))
    low = th < TH_MIN
    e = np.exp(-np.where(low, 0.0, th))
    xi = np.where(low, 0.0, np.exp(-e))
    lj = np.sum(np.where(low, 0.0, -e - th), axis=-1)
    lj[np.any(low, axis=-1)] = -np.inf
    return xi, lj


def _systematic(w: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Systematic resampling indices for normalised weights `w`."""
    n = w.size
    c = np.cumsum(w)
    c[-1] = 1.0
    return np.searchsorted(c, (rng.uniform() + np.arange(n)) / n)


def _mvt_logpdf(z: np.ndarray, mu: np.ndarray, L: np.ndarray, nu: float) -> np.ndarray:
    """Multivariate t log density over the last axis, scale `L L^T`."""
    d = mu.size
    u = np.linalg.solve(L, (z - mu).reshape(-1, d).T).T.reshape(z.shape)
    return (scipy.special.gammaln((nu + d) / 2) - scipy.special.gammaln(nu / 2) - 0.5 * d * np.log(nu * np.pi)
            - np.sum(np.log(np.diag(L))) - 0.5 * (nu + d) * np.log1p(np.sum(u * u, -1) / nu))


class SampledPrior(CloudPrior):
    """A continuous prior carried as a weighted cloud of its draws in `xi`, with its
    normalised log density (`log_density`), for the per-point marginal (§4.4)."""

    def __init__(self, name: str, model: Model, atoms: np.ndarray, weights: np.ndarray, log_density, *,
                 log_normaliser: float = 0.0, log_normaliser_se: float = 0.0,
                 thin_route: str = "unordered", n_anneal: int = N_ANNEAL) -> None:
        super().__init__(name, atoms, weights)
        if thin_route not in THIN_ROUTES:
            raise ValueError(f"thin_route is one of {THIN_ROUTES}, not {thin_route!r}")
        if int(n_anneal) != n_anneal or n_anneal < 2:
            raise ValueError(f"n_anneal is an integer of at least 2 (a covariance), not {n_anneal!r}")
        self.n_anneal = int(n_anneal)
        """Particles of this prior's annealed estimate: `N_ANNEAL`, or 1000 for `p_ref` at
        `D = 4`, where they sat at -0.007 +- 0.066 nats from 8000 particles against +0.003 +-
        0.049 for 2000 (§4.4, 2026-12-04)."""
        self.thin_route = thin_route
        """The estimate a thin point takes first (§4.4): the per-point estimate in unordered
        log decay times, for a prior whose density vanishes where two rates meet (Jeffreys);
        in ordered ones, for one whose density stays finite there and whose posterior the
        ordered form fits (`p_ref[slowest]` at `D = 4`); or the annealed estimate directly,
        where neither form holds (`p_ref[fastest]` at `D = 4`). A per-point estimate keeping
        fewer than `ANNEAL_BELOW` effective draws still hands its point to the annealed one.
        Where the thin points anneal directly, the predictive's thin points continue from
        `x-bar`'s posterior (`continued_log_predictive`)."""
        self.model = model
        self._log_density = log_density
        self.log_normaliser = float(log_normaliser)
        self.log_normaliser_se = float(log_normaliser_se)
        rng = np.random.default_rng(SAMPLED_SEED + 7)
        n_kde = min(2000, self.atoms.shape[0])
        self._kde_atoms = self.atoms[rng.choice(self.atoms.shape[0], size=n_kde, p=self.weights)]
        D = self.atoms.shape[1]
        sd = np.sqrt(self.weights @ (self.atoms - self.weights @ self.atoms) ** 2)
        self._kde_bw = np.maximum(1.06 * sd * n_kde ** (-1.0 / (D + 4)), 1e-6)
        self._memo: dict = {}
        self._posterior: dict = {}

    def log_density(self, theta: np.ndarray) -> np.ndarray:
        return self._log_density(np.atleast_2d(np.asarray(theta, dtype=float)))

    def _kde_logpdf(self, z: np.ndarray) -> np.ndarray:
        D = z.shape[1]
        d = (z[:, None, :] - self._kde_atoms[None]) / self._kde_bw
        return (scipy.special.logsumexp(-0.5 * np.sum(d * d, -1), axis=1) - np.log(len(self._kde_atoms))
                - 0.5 * D * np.log(2 * np.pi) - np.sum(np.log(self._kde_bw)))

    def _in_box(self, z: np.ndarray) -> np.ndarray:
        box = self.model.box
        ok = np.all((z >= np.asarray(box.low)) & (z <= np.asarray(box.high)), axis=1)
        if box.ordered:
            ok &= np.all(np.diff(z, axis=1) >= 0, axis=1)
        return ok

    def cloud(self) -> CloudPrior:
        """The plain weighted cloud, whose marginal is the mixture over its draws everywhere:
        cheap, and accurate wherever the prior has draws near `x` (screens, §4.5)."""
        return CloudPrior(self.name, self.atoms, self.weights)

    def _lmn(self, model: Model, x: np.ndarray, s: float) -> np.ndarray:
        """`log m(x)` at noise `s`, routed (§4.4, OQ-14): the cloud's mixture where the cloud
        weighted by the likelihood keeps at least `N0_THIN` effective draws; elsewhere the
        per-point estimate, or the annealed one where that keeps fewer than `ANNEAL_BELOW`
        effective draws. `log_marginal` and `log_predictive` both come through here; thin points'
        values are memoised (`MEMO_MAX`)."""
        x = np.atleast_2d(np.asarray(x, dtype=float))
        out, thin = self._cloud_and_thin(model, x, s)
        if thin.any():
            if model.D > PER_POINT_MAX_D:
                warnings.warn(f"{self.name}: the per-point estimate is not validated above D = {PER_POINT_MAX_D} "
                              f"(OQ-14); {int(thin.sum())} thin points at D = {model.D}")
            idx = np.flatnonzero(thin)
            head = (_model_key(model), round(float(s), 14))
            keys = [head + (x[i].tobytes(),) for i in idx]
            todo = np.array([k not in self._memo for k in keys], dtype=bool)
            if todo.any() and self.thin_route == "annealed":
                lm = self.annealed_log_marginal(model, x[idx[todo]], s)[0]
            elif todo.any():
                lm, ess = self.per_point_log_marginal(model, x[idx[todo]], s)
                weak = ~np.isfinite(lm) | (ess * N_PER_POINT < ANNEAL_BELOW)
                if weak.any():
                    lm[weak] = self.annealed_log_marginal(model, x[idx[todo]][weak], s)[0]
            if todo.any():
                if len(self._memo) + int(todo.sum()) > MEMO_MAX:
                    self._memo.clear()
                for k, v in zip((k for k, t in zip(keys, todo) if t), lm):
                    self._memo[k] = float(v)
            lm = np.array([self._memo.get(k, np.nan) for k in keys])
            ok = np.isfinite(lm)
            if not ok.all():
                warnings.warn(f"{self.name}: the annealed estimate failed at {int((~ok).sum())} of "
                              f"{int(thin.sum())} thin points; the cloud's value is used there")
            out[idx[ok]] = lm[ok]
        return out

    def _cloud_and_thin(self, model: Model, x: np.ndarray, s: float) -> tuple[np.ndarray, np.ndarray]:
        """The cloud's `log m(x)` at noise `s`, and where it is thin: where the cloud weighted
        by the likelihood keeps fewer than `N0_THIN` effective draws (§4.4)."""
        keep = self.weights > 0
        Y, lw = model.y(self.atoms[keep]), self.log_weights[keep]
        m = x.shape[-1]
        lse1 = mixture_logpdf(x, Y, lw, s) + 0.5 * m * np.log(2.0 * np.pi * s**2)
        lse2 = mixture_logpdf(x, Y, 2.0 * lw, s / np.sqrt(2.0)) + 0.5 * m * np.log(np.pi * s**2)
        return lse1 - 0.5 * m * np.log(2.0 * np.pi * s**2), np.exp(2.0 * lse1 - lse2) < N0_THIN

    def log_predictive(self, model: Model, x_prime: np.ndarray, xbar: np.ndarray) -> np.ndarray:
        """`log m(x' | x-bar)` (§4.4): the routed marginals' difference, as for any prior; where
        the thin points anneal directly, the predictive's thin points (those whose combined
        point `c` is thin) by continuation from `x-bar`'s posterior instead."""
        if self.thin_route != "annealed" or not np.isfinite(model.sigma_eff):
            return super().log_predictive(model, x_prime, xbar)
        x_prime = np.asarray(x_prime, dtype=float)
        xbar = np.asarray(xbar, dtype=float)
        lead = xbar.shape[:-1]
        xp = x_prime.reshape(-1, x_prime.shape[-1])
        xb = xbar.reshape(-1, xbar.shape[-1])
        a, b = model.sigma_eff**2, model.sigma**2
        c = (b * xb + a * xp) / (a + b)
        _, thin = self._cloud_and_thin(model, c, np.sqrt(a * b / (a + b)))
        out = np.empty(len(xb))
        if (~thin).any():
            out[~thin] = super().log_predictive(model, xp[~thin], xb[~thin])
        if thin.any():
            out[thin] = self.continued_log_predictive(model, xp[thin], xb[thin])[0]
        return out.reshape(lead)

    def continued_log_predictive(self, model: Model, x_prime: np.ndarray, xbar: np.ndarray, *,
                                 replicate: int = 0, n_particles: int | None = None
                                 ) -> tuple[np.ndarray, np.ndarray]:
        """`log m(x' | x-bar)` for each pair of rows by continuation (§4.4, 2026-12-04), and
        each pair's number of tempering steps. The predictive is the mean of
        `N(x'; y(theta), sigma^2)` over `x-bar`'s posterior at noise `sigma_eff`, so the
        estimate starts from particles of that posterior and tempers in `x'`'s likelihood
        alone, with the annealed estimate's steps and moves; `x-bar`'s likelihood stays in the
        target throughout. The particles are the annealed run's own where `x-bar` is thin (the
        routed marginal's run, from the memo or drawn again), and otherwise the cloud weighted
        by `x-bar`'s likelihood, resampled. Each pair's draws come from a generator seeded by
        the pair itself; `replicate` selects an independent continuation."""
        x_prime = np.atleast_2d(np.asarray(x_prime, dtype=float))
        xbar = np.atleast_2d(np.asarray(xbar, dtype=float))
        n = self.n_anneal if n_particles is None else int(n_particles)
        sa, sb = float(model.sigma_eff), float(model.sigma)
        _, thin = self._cloud_and_thin(model, xbar, sa)
        keep = self.weights > 0
        Y, atoms, lw0 = model.y(self.atoms[keep]), self.atoms[keep], self.log_weights[keep]
        out, steps = np.empty(len(xbar)), np.empty(len(xbar))
        for i in range(len(xbar)):
            digest = hashlib.blake2b(xbar[i].tobytes() + x_prime[i].tobytes() + b"continue" + bytes([replicate]),
                                     digest_size=16).digest()
            rng = np.random.default_rng(np.frombuffer(digest, dtype=np.uint32))
            if thin[i]:
                start = self._posterior_particles(model, xbar[i], sa, n)
            else:
                lw = lw0 + log_normal_iso(xbar[i], Y, sa)
                w = np.exp(lw - lw.max())
                start = _u_of_theta(_theta_of(np.sort(atoms[rng.choice(len(atoms), size=n, p=w / w.sum())], axis=-1)))
            out[i], _, steps[i], _ = self._annealed_one(model, x_prime[i], sb, rng, n, start=start, base=(xbar[i], sa))
        if not np.all(np.isfinite(out)):
            raise FloatingPointError(f"{self.name}: a non-finite continued predictive")
        return out, steps

    def _posterior_particles(self, model: Model, x: np.ndarray, s: float, n: int) -> np.ndarray:
        """The final particles of the annealed run at `x` (replicate 0): the routed marginal's
        own, from the memo, or the same run drawn again."""
        key = (_model_key(model), round(float(s), 14), x.tobytes())
        u = self._posterior.get(key)
        if u is not None and len(u) == n:
            return u
        rng = np.random.default_rng(np.frombuffer(
            hashlib.blake2b(x.tobytes() + b"anneal" + bytes([0]), digest_size=16).digest(), dtype=np.uint32))
        return self._annealed_one(model, x, s, rng, n)[3]

    def per_point_log_marginal(self, model: Model, x: np.ndarray, s: float | None = None, *,
                               variant: int = 0) -> tuple[np.ndarray, np.ndarray]:
        """`log m(x)` at noise `s` (default `sigma_eff`) for each row of `x`, by importance
        sampling from the posterior itself (§4.4, OQ-14), and each point's ESS share.

        In unordered log decay times `theta = -log(-log xi)` the faces of `Theta` lie at
        infinity, and the target is `pi(sorted xi) / D!` times the Jacobian times the
        likelihood. The posterior's modes are found by L-BFGS from the `N_STARTS` cloud draws
        that best explain `x`, sorted, and given Laplace scales (a finite-difference Hessian,
        eigenvalues floored at `EIG_FLOOR`). The proposal mixes, per mode weighted by its
        Laplace mass, a Student-t core at `CORE_SCALE` times the Laplace scale and a wide t at
        `WIDE_SCALE` (share `WIDE_SHARE`), symmetrised over the permutations within blocks of
        near-equal coordinates of the main mode. Only draws whose blocks keep the main mode's
        order count, and the mean is multiplied by `D! / |G|`, which is exact for any blocking;
        the blocking sets only the efficiency. Validated to `D = PER_POINT_MAX_D` (OQ-14).
        `variant=1` changes the t's degrees of freedom and core scale (T4's second version).
        Each point's draws come from a generator seeded by its own bytes, so the estimate is a
        deterministic function of `x`, shared by every caller (common random numbers)."""
        s = model.sigma_eff if s is None else float(s)
        x = np.atleast_2d(np.asarray(x, dtype=float))
        keep = self.weights > 0
        atoms, lw = self.atoms[keep], self.log_weights[keep]
        Y = model.y(atoms)
        out, ess = np.empty(len(x)), np.empty(len(x))
        for i in range(len(x)):
            digest = hashlib.blake2b(x[i].tobytes() + bytes([variant]), digest_size=16).digest()
            rng = np.random.default_rng(np.frombuffer(digest, dtype=np.uint32))
            l0 = lw + log_normal_iso(x[i], Y, s)
            one = self._per_point_one_ordered if self.thin_route == "ordered" else self._per_point_one
            out[i], ess[i] = one(model, x[i], s, atoms[np.argsort(-l0)[:N_STARTS]], rng, variant)
        return out, ess

    def _per_point_one(self, model: Model, x: np.ndarray, s: float, starts: np.ndarray,
                       rng: np.random.Generator, variant: int) -> tuple[float, float]:
        D = self.atoms.shape[1]
        nu, core = T_NU[variant], CORE_SCALE[variant]
        box = model.box
        lo_t = [max(THETA_RANGE[0], float(_theta_of(b))) for b in np.asarray(box.low, float)]
        hi_t = [min(THETA_RANGE[1], float(_theta_of(b))) for b in np.asarray(box.high, float)]
        log_dfact = lgamma(D + 1)

        def log_f(th):
            # IR-3: -inf where the prior's density is 0 (coinciding rates for Jeffreys), a
            # true value; the log times stay inside the optimiser's bounds, so nothing overflows
            xi, lj = _xi_and_log_jac(th)
            xi = np.sort(xi, axis=-1)
            v = self.log_density(xi) - log_dfact + lj + log_normal_iso(x, model.y(xi), s)
            if np.any(np.isnan(v)) or np.any(v == np.inf):
                raise FloatingPointError("per-point estimate: a NaN or +inf log posterior")
            return v

        best = {"f": None, "x": None}

        def obj(t):
            v = -float(log_f(t)[0])
            if not np.isfinite(v):  # a state of zero density: the optimiser takes a large finite value
                return 1e300
            if best["f"] is None or v < best["f"]:
                best["f"], best["x"] = v, np.array(t, dtype=float)
            return v

        # L-BFGS can step onto states where the density vanishes numerically (Jeffreys at
        # coinciding rates, or rates that round to xi = 1) and stop there; the best state seen
        # is kept, and a derivative-free polish runs from it when L-BFGS ends worse.
        bounds = list(zip(lo_t, hi_t))
        modes = []
        for t0 in np.clip(_theta_of(np.sort(starts, axis=-1)), lo_t, hi_t):
            best["f"], best["x"] = None, None
            r = scipy.optimize.minimize(obj, t0, method="L-BFGS-B", bounds=bounds)
            if best["x"] is not None and r.fun > best["f"] + 1e-9:
                scipy.optimize.minimize(obj, best["x"], method="Powell", bounds=bounds,
                                        options={"maxfev": 400 * D, "xtol": 1e-4, "ftol": 1e-10})
            if best["x"] is not None:
                modes.append((float(best["f"]), np.sort(best["x"])))
        modes.sort(key=lambda m: m[0])
        uniq = []
        for val, mu in modes:
            if all(np.max(np.abs(mu - u)) > 1e-3 for _, u in uniq):
                uniq.append((val, mu))
        if not uniq:
            return -np.inf, 0.0
        comps, log_a = [], []
        for val, mu in uniq[:MAX_MODES]:
            Sigma = _laplace_cov(obj, mu)
            comps.append((mu, np.linalg.cholesky(core**2 * Sigma), np.linalg.cholesky(WIDE_SCALE**2 * Sigma)))
            log_a.append(-val + 0.5 * np.linalg.slogdet(Sigma)[1])
        log_a = np.asarray(log_a) - scipy.special.logsumexp(log_a)
        blocks = _clusters(comps[0][0], np.sqrt(np.diag(comps[0][1] @ comps[0][1].T)))
        group = _block_permutations(blocks)
        # draws: a mode by its Laplace mass, core or wide, then a random relabelling within blocks
        k = rng.choice(len(comps), size=N_PER_POINT, p=np.exp(log_a))
        wide = rng.uniform(size=N_PER_POINT) < WIDE_SHARE
        z = np.empty((N_PER_POINT, D))
        for j, (mu, Lc, Lw) in enumerate(comps):
            for L, sel in ((Lc, (k == j) & ~wide), (Lw, (k == j) & wide)):
                n = int(sel.sum())
                z[sel] = mu + (rng.standard_normal((n, D)) @ L.T) * np.sqrt(nu / rng.chisquare(nu, (n, 1)))
        z = np.take_along_axis(z, group[rng.integers(0, len(group), N_PER_POINT)], axis=1)
        log_q = np.full(N_PER_POINT, -np.inf)  # IR-3: log of the empty sum, logaddexp's identity
        for a in range(0, len(group), PERM_CHUNK):
            zp = z[:, group[a:a + PERM_CHUNK]]  # (n, perms, D)
            for j, (mu, Lc, Lw) in enumerate(comps):
                for L, share in ((Lc, 1.0 - WIDE_SHARE), (Lw, WIDE_SHARE)):
                    lp = _mvt_logpdf(zp, mu, L, nu)
                    log_q = np.logaddexp(log_q, log_a[j] + np.log(share) + scipy.special.logsumexp(lp, axis=1))
        log_q -= np.log(len(group))
        in_order = np.ones(N_PER_POINT, dtype=bool)
        for b0, b1 in zip(blocks[:-1], blocks[1:]):
            in_order &= z[:, b0].max(axis=1) < z[:, b1].min(axis=1)
        lw = np.where(in_order, log_f(z) - log_q, -np.inf)
        if not np.isfinite(lw).any():
            return -np.inf, 0.0
        w = np.exp(lw - lw.max())
        share = float(1.0 / np.sum((w / w.sum()) ** 2) / N_PER_POINT)
        lm = log_dfact - np.log(len(group)) + scipy.special.logsumexp(lw) - np.log(N_PER_POINT)
        return float(lm), share

    def _per_point_one_ordered(self, model: Model, x: np.ndarray, s: float, starts: np.ndarray,
                               rng: np.random.Generator, variant: int) -> tuple[float, float]:
        """The per-point estimate in ordered coordinates `u = (theta_(1), log gaps)`, those of the
        annealed estimate (§4.4, 2026-12-03), for a prior whose density stays finite where two
        of its rates meet. There a posterior mode can sit on the wall between two orderings,
        where the unordered form's Laplace fit fails; in `u` the walls lie at infinity. The
        target is the ordered density times the Jacobians of `xi(theta)` and `theta(u)`, times
        the likelihood, so no relabelling is summed and no `D!` enters. Modes, Laplace scales
        and the proposal are the unordered form's (`_per_point_one`)."""
        D = self.atoms.shape[1]
        nu, core = T_NU[variant], CORE_SCALE[variant]
        lo_t = max(THETA_RANGE[0], float(_theta_of(float(np.min(model.box.low)))))
        hi_t = min(THETA_RANGE[1], float(_theta_of(float(np.max(model.box.high)))))
        gap_lo, gap_hi = np.log(1e-13), np.log(hi_t - lo_t)

        def log_f(u):
            # IR-3: the target is -inf, a true value, (a) outside the search region, where
            # every rate is 0 or 1 or two rates are one value in double precision, so the
            # estimate counts no mass there (THETA_RANGE; gaps below _u_of_theta's floor),
            # and (b) where the prior's density is 0 (two of p_ref's other rates meeting) or
            # xi leaves Theta. The bounds keep exp(log gap) from overflowing in _theta_of_u.
            u = np.atleast_2d(np.asarray(u, dtype=float))
            out = np.full(len(u), -np.inf)
            idx = np.flatnonzero((u[:, 0] >= lo_t) & np.all((u[:, 1:] >= gap_lo) & (u[:, 1:] <= gap_hi), axis=-1))
            th = _theta_of_u(u[idx])
            keep = th[:, -1] <= hi_t
            idx, th = idx[keep], th[keep]
            if idx.size:
                xi, lj = _xi_and_log_jac(th)
                fin = np.isfinite(lj)  # a rate below TH_MIN: 0 exactly, the density in log time 0
                idx, xi, lj = idx[fin], xi[fin], lj[fin]
                if idx.size:
                    out[idx] = (self.log_density(xi) + lj + np.sum(u[idx, 1:], axis=-1)
                                + log_normal_iso(x, model.y(xi), s))
            if np.any(np.isnan(out)) or np.any(out == np.inf):
                raise FloatingPointError("ordered per-point estimate: a NaN or +inf log posterior")
            return out

        bounds = [(lo_t, hi_t)] + [(gap_lo, gap_hi)] * (D - 1)
        lo_b, hi_b = np.array([b[0] for b in bounds]), np.array([b[1] for b in bounds])
        u_starts = np.clip(_u_of_theta(_theta_of(np.sort(starts, axis=-1))), lo_b, hi_b)
        f_starts = -log_f(u_starts)
        if not np.isfinite(f_starts).any():
            return -np.inf, 0.0  # IR-3: no start of positive target, the search has nowhere to begin; the routed marginal anneals
        wall = float(np.min(f_starts[np.isfinite(f_starts)])) + PER_POINT_WALL
        best = {"f": None, "x": None}

        def obj(t):
            v = -float(log_f(t)[0])
            if not np.isfinite(v):
                # a state of zero target is a wall of finite height for the search alone, so
                # the optimisers' arithmetic stays finite (IR-3, PER_POINT_WALL); the estimate
                # below reads log_f's true -inf
                return wall
            if best["f"] is None or v < best["f"]:
                best["f"], best["x"] = v, np.array(t, dtype=float)
            return v

        modes = []
        for u0 in u_starts:
            best["f"], best["x"] = None, None
            r = scipy.optimize.minimize(obj, u0, method="L-BFGS-B", bounds=bounds)
            if best["x"] is not None and r.fun > best["f"] + 1e-9:
                scipy.optimize.minimize(obj, best["x"], method="Powell", bounds=bounds,
                                        options={"maxfev": 400 * D, "xtol": 1e-4, "ftol": 1e-10})
            if best["x"] is not None:
                modes.append((float(best["f"]), best["x"]))
        modes.sort(key=lambda m: m[0])
        uniq = []
        for val, mu in modes:
            if all(np.max(np.abs(mu - w)) > 1e-3 for _, w in uniq):
                uniq.append((val, mu))
        if not uniq:
            return -np.inf, 0.0  # IR-3: no state of positive target found; the routed marginal anneals
        comps, log_a = [], []
        for val, mu in uniq[:MAX_MODES]:
            Sigma = _laplace_cov_of(log_f, mu)
            comps.append((mu, np.linalg.cholesky(core**2 * Sigma), np.linalg.cholesky(WIDE_SCALE**2 * Sigma)))
            log_a.append(-val + 0.5 * np.linalg.slogdet(Sigma)[1])
        log_a = np.asarray(log_a) - scipy.special.logsumexp(log_a)
        k = rng.choice(len(comps), size=N_PER_POINT, p=np.exp(log_a))
        wide = rng.uniform(size=N_PER_POINT) < WIDE_SHARE
        z = np.empty((N_PER_POINT, D))
        for j, (mu, Lc, Lw) in enumerate(comps):
            for L, sel in ((Lc, (k == j) & ~wide), (Lw, (k == j) & wide)):
                n = int(sel.sum())
                z[sel] = mu + (rng.standard_normal((n, D)) @ L.T) * np.sqrt(nu / rng.chisquare(nu, (n, 1)))
        log_q = np.full(N_PER_POINT, -np.inf)  # IR-3: log of the empty sum, logaddexp's identity
        for j, (mu, Lc, Lw) in enumerate(comps):
            for L, share in ((Lc, 1.0 - WIDE_SHARE), (Lw, WIDE_SHARE)):
                log_q = np.logaddexp(log_q, log_a[j] + np.log(share) + _mvt_logpdf(z, mu, L, nu))
        lw = log_f(z) - log_q  # -inf where the target is 0: a draw of zero weight
        if not np.isfinite(lw).any():
            return -np.inf, 0.0  # IR-3: every draw of zero weight, the estimate truly 0; the routed marginal anneals
        w = np.exp(lw - lw.max())
        share = float(1.0 / np.sum((w / w.sum()) ** 2) / N_PER_POINT)
        return float(scipy.special.logsumexp(lw) - np.log(N_PER_POINT)), share

    def annealed_log_marginal(self, model: Model, x: np.ndarray, s: float | None = None, *,
                              replicate: int = 0, n_particles: int | None = None) -> tuple[np.ndarray, np.ndarray]:
        """`log m(x)` at noise `s` for each row of `x` by annealed importance sampling with
        resampling (a sequential Monte Carlo sampler), and each point's number of tempering
        steps (§4.4, OQ-14).

        It needs no proposal near the posterior. `n_anneal` particles start from the cloud,
        resampled by weight, as draws from the prior. The likelihood is raised to a power `beta`
        that climbs from 0 to 1, each step chosen so that the incremental weights keep
        `ANNEAL_ESS` of the particles effective; `log m` is the sum of the steps' log mean
        incremental weights. After each step the particles are resampled and moved by
        `ANNEAL_MOVES` random-walk Metropolis steps on the tempered target, with the particles'
        own covariance, scaled to about a quarter accepted. The coordinates are the ordered log
        decay times written as the smallest and the logs of the gaps, which are unconstrained
        and free of relabelling symmetry; the target is the ordered density times the
        Jacobians. `replicate` selects an independent run (a different seed); each point's
        draws come from a generator seeded by the point itself. `n_particles` defaults to the
        prior's `n_anneal`. Where the thin points anneal directly, replicate 0's final particles
        at the prior's own count are kept for the predictive's continuation."""
        s = model.sigma_eff if s is None else float(s)
        x = np.atleast_2d(np.asarray(x, dtype=float))
        n = self.n_anneal if n_particles is None else int(n_particles)
        keep_posterior = self.thin_route == "annealed" and replicate == 0 and n == self.n_anneal
        out, steps = np.empty(len(x)), np.empty(len(x))
        for i in range(len(x)):
            digest = hashlib.blake2b(x[i].tobytes() + b"anneal" + bytes([replicate]), digest_size=16).digest()
            rng = np.random.default_rng(np.frombuffer(digest, dtype=np.uint32))
            out[i], _, steps[i], u = self._annealed_one(model, x[i], s, rng, n)
            if keep_posterior:
                if len(self._posterior) >= POSTERIOR_MEMO_MAX:
                    self._posterior.clear()
                self._posterior[(_model_key(model), round(float(s), 14), x[i].tobytes())] = u
        return out, steps

    def annealed_bracket(self, model: Model, x: np.ndarray, s: float | None = None, *,
                         replicate: int = 0) -> tuple[np.ndarray, np.ndarray]:
        """The forward and backward annealed estimates of `log m(x)` from one run (§4.4): the
        forward one, `sum_i log mean p(x|theta)^(beta_i - beta_{i-1})` over the particles before
        each step's reweighting, errs low; the backward one, `-sum_i log mean
        p(x|theta)^-(beta_i - beta_{i-1})` over the particles after each step's moves, errs high.
        When the moves equilibrate they bracket `log m` in expectation, as Bennett's forward and
        backward estimates do for A&M [read: A&M App. A.4]; the bracket's width measures the
        estimate's own error."""
        s = model.sigma_eff if s is None else float(s)
        x = np.atleast_2d(np.asarray(x, dtype=float))
        lo, hi = np.empty(len(x)), np.empty(len(x))
        for i in range(len(x)):
            digest = hashlib.blake2b(x[i].tobytes() + b"anneal" + bytes([replicate]), digest_size=16).digest()
            rng = np.random.default_rng(np.frombuffer(digest, dtype=np.uint32))
            lo[i], hi[i], _, _ = self._annealed_one(model, x[i], s, rng, self.n_anneal)
        return lo, hi

    def _annealed_one(self, model: Model, x: np.ndarray, s: float, rng: np.random.Generator, n: int, *,
                      start: np.ndarray | None = None, base: tuple | None = None
                      ) -> tuple[float, float, int, np.ndarray]:
        """One annealed run tempering in `x`'s likelihood at noise `s`: the forward and backward
        estimates, the step count and the final particles. It starts from `n` draws of the
        cloud, or from the particles `start` (in `u`), drawn from the prior times `base`'s
        likelihood; `base = (x0, s0)` keeps `N(x0; y, s0^2)` in the target throughout (the
        predictive's continuation)."""
        D = self.atoms.shape[1]
        lo, hi = np.asarray(model.box.low, float), np.asarray(model.box.high, float)

        def prior_and_lik(u):
            # IR-3: lp is -inf outside Theta and where the prior's density is 0, true values;
            # ll is computed where lp is finite, and the acceptance below reads neither elsewhere
            th = _theta_of_u(u)
            xi, lj = _xi_and_log_jac(th)
            inside = np.all((xi >= lo) & (xi <= hi), axis=-1)
            lp = np.full(len(u), -np.inf)
            if inside.any():
                lp[inside] = self.log_density(xi[inside]) + lj[inside] + np.sum(u[inside, 1:], axis=-1)
            if np.any(np.isnan(lp)) or np.any(lp == np.inf):
                raise FloatingPointError("annealed estimate: a NaN or +inf log prior")
            ok = np.isfinite(lp)
            ll = np.zeros(len(u))
            if ok.any():
                y = model.y(xi[ok])
                ll[ok] = log_normal_iso(x, y, s)
                if base is not None:
                    lp[ok] += log_normal_iso(base[0], y, base[1])
            return lp, ll, ok

        if start is None:
            keep = self.weights > 0
            atoms, w0 = self.atoms[keep], self.weights[keep] / self.weights[keep].sum()
            u = _u_of_theta(_theta_of(np.sort(atoms[rng.choice(len(atoms), size=n, p=w0)], axis=-1)))
        else:
            u = np.array(start, dtype=float)
            n = len(u)
        lp, ll, ok = prior_and_lik(u)
        if not ok.any():
            raise RuntimeError("annealed estimate: no particle inside the prior's support")
        if not ok.all():  # draws that lose their density on the way to u (rates within 1e-13)
            j = rng.choice(np.flatnonzero(ok), size=n)
            u, lp, ll = u[j], lp[j], ll[j]
        beta, log_z, log_z_back, n_steps, scale = 0.0, 0.0, 0.0, 0, 2.38 / np.sqrt(D)

        def ess(d):
            a = d * ll
            w = np.exp(a - a.max())
            return w.sum() ** 2 / np.sum(w * w)

        while beta < 1.0:
            n_steps += 1
            if n_steps > ANNEAL_MAX_STEPS:
                raise RuntimeError(f"annealed estimate: beta did not reach 1 in {ANNEAL_MAX_STEPS} steps")
            d_hi = 1.0 - beta
            if ess(d_hi) >= ANNEAL_ESS * n:
                d = d_hi
            else:
                a, b = 0.0, d_hi
                for _ in range(40):
                    mid = 0.5 * (a + b)
                    a, b = (mid, b) if ess(mid) >= ANNEAL_ESS * n else (a, mid)
                d = max(a, 1e-12)
            inc = d * ll
            log_z += float(scipy.special.logsumexp(inc) - np.log(n))
            beta = 1.0 if d == d_hi else beta + d
            w = np.exp(inc - inc.max())
            j = _systematic(w / w.sum(), rng)
            u, lp, ll = u[j], lp[j], ll[j]
            L = np.linalg.cholesky(np.atleast_2d(np.cov(u.T)) + 1e-10 * np.eye(D))
            for _ in range(ANNEAL_MOVES):
                prop = u + scale * (rng.standard_normal((n, D)) @ L.T)
                lp_p, ll_p, ok_p = prior_and_lik(prop)
                log_u = np.log(rng.uniform(size=n))
                acc = np.zeros(n, dtype=bool)  # a proposal of zero density is never accepted
                acc[ok_p] = log_u[ok_p] < (lp_p[ok_p] + beta * ll_p[ok_p]) - (lp[ok_p] + beta * ll[ok_p])
                u[acc], lp[acc], ll[acc] = prop[acc], lp_p[acc], ll_p[acc]
                scale = float(np.clip(scale * np.exp(acc.mean() - 0.25), 0.02, 3.0))
            log_z_back -= float(scipy.special.logsumexp(-d * ll) - np.log(n))
        return log_z, log_z_back, n_steps, u

    def kernel_log_marginal(self, model: Model, x: np.ndarray, rng: np.random.Generator, *,
                            kernel: str = "full") -> tuple[np.ndarray, np.ndarray]:
        """Superseded (OQ-14): the first per-point estimate, kept for the thin-states figure
        (`diagrams/002-foreign-q-prediction-thin-states.py`). Its centres come from the cloud,
        so at thin states it misses the posterior. `log m(x)` and each point's ESS share.

        The cloud weighted by the likelihood gives posterior draws; the proposal is a Gaussian
        kernel density around up to `N_CENTRES` of them (`kernel="full"`: their covariance at
        Scott's bandwidth; `"diagonal"`: its diagonal, 1.5 times wider), with
        `1 - LOCAL_SHARE` of a kernel density of the whole cloud as the defensive part, which
        bounds the weights. `N_PROPOSAL` draws per point; draws outside `Theta` weigh 0."""
        x = np.atleast_2d(np.asarray(x, dtype=float))
        s = model.sigma_eff
        Yc = model.y(self.atoms)
        D = self.atoms.shape[1]
        out, ess = np.empty(len(x)), np.empty(len(x))
        for i in range(len(x)):
            l0 = np.log(np.maximum(self.weights, 1e-300)) + log_normal_iso(x[i], Yc, s)
            w0 = np.exp(l0 - l0.max())
            w0 /= w0.sum()
            n0 = 1.0 / np.sum(w0**2)
            top, counts = np.unique(rng.choice(len(w0), size=N_CENTRES, p=w0), return_counts=True)
            wt = counts / counts.sum()
            C = np.cov(self.atoms.T, aweights=w0) if n0 > 2 else np.diag(self._kde_bw**2)
            C = np.atleast_2d(C)
            h = n0 ** (-1.0 / (D + 4)) * (1.0 if kernel == "full" else 1.5)
            K = (C if kernel == "full" else np.diag(np.diag(C))) * h**2 + 1e-12 * np.eye(D)
            L = np.linalg.cholesky(K)
            n_loc = rng.binomial(N_PROPOSAL, LOCAL_SHARE)
            z = np.concatenate([
                self.atoms[top[rng.choice(len(top), n_loc, p=wt)]] + rng.standard_normal((n_loc, D)) @ L.T,
                self._kde_atoms[rng.integers(0, len(self._kde_atoms), N_PROPOSAL - n_loc)]
                + self._kde_bw * rng.standard_normal((N_PROPOSAL - n_loc, D)),
            ])
            Kinv, ldK = np.linalg.inv(K), np.linalg.slogdet(K)[1]
            d = z[:, None, :] - self.atoms[top][None]
            l_loc = (scipy.special.logsumexp(np.log(wt)[None] - 0.5 * np.einsum("nkd,de,nke->nk", d, Kinv, d), axis=1)
                     - 0.5 * D * np.log(2 * np.pi) - 0.5 * ldK)
            log_q = np.logaddexp(np.log(LOCAL_SHARE) + l_loc, np.log1p(-LOCAL_SHARE) + self._kde_logpdf(z))
            # IR-3: lt is -inf outside Theta and where the density is 0, true values; log_q is
            # finite at its own draws, so lw is -inf exactly there, and logsumexp and exp read it
            lt = np.full(len(z), -np.inf)
            ok = self._in_box(z)
            if ok.any():
                lt[ok] = self.log_density(z[ok]) + log_normal_iso(x[i], model.y(z[ok]), s)
            lw = lt - log_q
            if np.any(np.isnan(lw)) or np.any(lw == np.inf) or not np.any(np.isfinite(lw)):
                raise FloatingPointError("kernel estimate: a NaN or +inf weight, or no draw with positive weight")
            out[i] = scipy.special.logsumexp(lw) - np.log(len(z))
            w = np.exp(lw - lw.max())
            w /= w.sum()
            ess[i] = 1.0 / np.sum(w**2) / len(z)
        return out, ess


def _log_sqrt_det_g(model: Model, xi: np.ndarray) -> np.ndarray:
    """`log sqrt(det g(xi))` at `sigma_eff`, `-inf` where `g` is singular.

    Exp-decay with equally spaced times goes through `_log_sqrt_det_g_newton`, which is
    stable where rates nearly coincide or approach a face. The direct determinant of
    `J^T J` in double precision is not: against 80-digit arithmetic it was off by up to 43
    nats at `D = 7` and 260 at `D = 11` at near-corner and near-coincident states, and
    non-finite at some states from `D = 5` (2026-11-26). Other models use the direct form."""
    xi = np.atleast_2d(np.asarray(xi, dtype=float))
    t = np.asarray(getattr(model, "times", ()), dtype=float)
    if model.family == "exp_decay" and t.size >= 2 and np.allclose(np.diff(t), t[1] - t[0], rtol=1e-12, atol=0.0):
        return _log_sqrt_det_g_newton(t, model.D, model.sigma_eff, xi)
    J = model.jacobian(xi)
    sign, ld = np.linalg.slogdet(np.swapaxes(J, -1, -2) @ J / model.sigma_eff**2)
    if np.any(sign < 0) or np.any(np.isnan(ld)):  # J^T J is positive semi-definite (IR-3)
        raise FloatingPointError(f"log sqrt det g: {int(np.sum(sign < 0))} negative determinants")
    # IR-3: sign 0 is an exactly singular metric (coinciding rates), density truly 0; slogdet
    # gives -inf there, the true log 0
    return 0.5 * ld


def _log_sqrt_det_g_newton(t: np.ndarray, D: int, sigma: float, xi: np.ndarray) -> np.ndarray:
    """`log sqrt(det g)` for exp-decay, `y_t = mean_mu xi_mu^t`, at equally spaced times.

    With `c` the time step and `z = xi^c`, the Jacobian is `J_{a mu} = (t_a / D) xi_mu^(t_0 - 1)
    z_mu^a`: a row scaling, a column scaling and a tall Vandermonde matrix `V_{a mu} = z_mu^a`.
    In the Newton basis `V = P Omega`, with `Omega` upper triangular of determinant
    `prod_{i<j} (z_j - z_i)` and `P_{a j} = h_{a-j}(z_0, ..., z_j)`, complete homogeneous
    symmetric polynomials built by `h_r(z_0..z_j) = h_r(z_0..z_{j-1}) + z_j h_{r-1}(z_0..z_j)`, a
    sum of non-negative terms. So `log sqrt det g = sum_{i<j} log(z_j - z_i) + (t_0 - 1) sum log
    xi + 1/2 logdet(P^T W P) - D log sigma`, `W = diag((t_a / D)^2)`, with `z_j - z_i` taken
    as `z_i expm1(c (log xi_j - log xi_i))`. The near-singular part is the exact product; the
    rest is well conditioned. Against 80-digit arithmetic the error was at most 1.4e-9 nats
    at `D = 7` and 5.7e-5 at `D = 11`, and 3.2 at `D = 13`, where `P^T W P` itself loses
    double precision (2026-11-26)."""
    xi = np.sort(np.atleast_2d(xi), axis=-1)
    n, m = xi.shape[0], t.size
    c = float(t[1] - t[0])
    if np.any(np.isnan(xi)) or np.any(xi < 0):
        raise FloatingPointError("log sqrt det g: a NaN or negative rate")
    if t[0] < 1.0 and np.any(xi == 0):
        raise FloatingPointError("log sqrt det g: Jeffreys' density is singular at a zero rate when t_0 < 1")
    # IR-3: log 0 = -inf at a rate of exactly 0, a true value; its z is exp(-inf) = 0
    lx = log0(xi)
    z = np.exp(c * lx)
    lv = np.zeros(n)
    for j in range(1, D):
        for i in range(j):
            d = z[:, j].copy()  # z_j - z_i where z_i = 0
            pos = z[:, i] > 0
            d[pos] = z[pos, i] * np.expm1(c * (lx[pos, j] - lx[pos, i]))
            # IR-3: d = 0 at coinciding rates, where det g and the density are truly 0
            lv += log0(d)
    P = np.zeros((n, m, D))
    h_prev = z[:, :1] ** np.arange(m)[None, :]
    P[:, :, 0] = h_prev
    for j in range(1, D):
        h = np.empty((n, m))
        h[:, 0] = 1.0
        for k in range(1, m):
            h[:, k] = h_prev[:, k] + z[:, j] * h[:, k - 1]
        P[:, j:, j] = h[:, : m - j]
        h_prev = h
    M = np.einsum("nai,a,naj->nij", P, (t / D) ** 2, P)
    sign, ld = np.linalg.slogdet(M)
    if np.any(sign <= 0) or not np.all(np.isfinite(ld)):  # P has a unit diagonal: M is positive definite
        raise FloatingPointError("log sqrt det g: P^T W P is not positive definite in double precision")
    # IR-3: (t_0 - 1) sum log xi is -inf at a zero rate when t_0 > 1, the density truly 0
    lead = 0.0 if t[0] == 1.0 else (t[0] - 1.0) * np.sum(lx, axis=-1)
    out = lv + lead + 0.5 * ld - D * np.log(sigma)
    return out


def _kde_logpdf(x: np.ndarray, centres: np.ndarray, w: np.ndarray, bw: np.ndarray, chunk: int = 1000) -> np.ndarray:
    D = x.shape[1]
    out = np.empty(len(x))
    lw = np.log(w)
    norm = -0.5 * D * np.log(2 * np.pi) - np.sum(np.log(bw))
    for a in range(0, len(x), chunk):
        z = (x[a:a + chunk, None, :] - centres[None]) / bw
        out[a:a + chunk] = scipy.special.logsumexp(lw[None] - 0.5 * np.sum(z * z, -1), axis=1) + norm
    return out


def _sampled_jeffreys_arrays(model: Model, anneal: bool | None):
    """The sampled Jeffreys build's arrays: ordered atoms, weights, `log Z` over ordered `xi`
    and its standard error (`build_sampled_jeffreys`, which caches them, DD-B1)."""
    D = model.D
    rng = np.random.default_rng(SAMPLED_SEED + D)
    lo, hi = np.asarray(model.box.low, float), np.asarray(model.box.high, float)
    mu0, sd0 = 0.8, 1.5
    th_lo, th_hi = _log_time_edges(lo), _log_time_edges(hi)  # Theta's range in log time
    if np.all(np.isinf(th_lo)) and np.all(np.isinf(th_hi)):
        # the whole manifold: the untruncated law, exactly as before
        log_q0 = lambda th: np.sum(scipy.stats.t.logpdf(th, T_DF, mu0, sd0), axis=-1)  # noqa: E731

        def draw_q0(n):
            return mu0 + sd0 * rng.standard_t(T_DF, size=(n, D))
    else:
        # a finite range, as on the matched box: each log time's t truncated to it (red team F3)
        law = scipy.stats.t(T_DF, mu0, sd0)
        c_lo, c_hi = law.cdf(th_lo), law.cdf(th_hi)
        log_mass = np.log(c_hi - c_lo)

        def log_q0(th):
            inside = np.all((th >= th_lo) & (th <= th_hi), axis=-1)
            out = np.sum(law.logpdf(th) - log_mass, axis=-1)
            return np.where(inside, out, -np.inf)  # IR-3: the truncated law's density is 0 outside, log 0

        def draw_q0(n):
            return law.ppf(c_lo + (c_hi - c_lo) * rng.uniform(size=(n, D)))

    def xi_of(th):
        return _xi_and_log_jac(th)[0]

    def log_target(th):
        # IR-3: -inf outside Theta and where Jeffreys' density is 0, true values
        xi, lj = _xi_and_log_jac(th)
        xi = np.sort(xi, axis=-1)
        out = _log_sqrt_det_g(model, xi) + lj
        out[~np.all((xi >= lo) & (xi <= hi), axis=1)] = -np.inf
        return out

    def one_round(n, cloud, w):
        if cloud is None:
            th = draw_q0(n)
            return th, log_q0(th)
        sd = np.sqrt(w @ (cloud - w @ cloud) ** 2)
        bw = np.maximum(sd * (1.0 / np.sum(w**2)) ** (-1.0 / (D + 4)), 1e-6)
        th = cloud[rng.choice(len(cloud), size=n, p=w)] + bw * rng.standard_normal((n, D))
        base = rng.uniform(size=n) < ALPHA
        th[base] = draw_q0(int(base.sum()))
        keep = w > 1e-12
        log_q = np.logaddexp(np.log1p(-ALPHA) + _kde_logpdf(th, cloud[keep], w[keep] / w[keep].sum(), bw),
                             np.log(ALPHA) + log_q0(th))
        return th, log_q

    def weigh(th, log_q):
        # IR-3: log_q is finite at its own draws, so lw is -inf exactly where the target is 0
        lw = log_target(th) - log_q
        if np.any(np.isnan(lw)) or np.any(lw == np.inf) or not np.any(np.isfinite(lw)):
            raise FloatingPointError("sampled Jeffreys: a NaN or +inf weight, or no draw with positive weight")
        top = lw.max()
        r = np.exp(lw - top)
        log_z = top + np.log(r.mean())
        se = r.std() / (r.mean() * np.sqrt(len(r)))
        return lw, log_z, se

    cloud, w, hist, ess_hist = None, None, [], []
    for rnd in range(MAX_ROUNDS):
        th, log_q = one_round(N_ROUND, cloud, w)
        lw, log_z, _ = weigh(th, log_q)
        if rnd == 0:
            _require_inside(int(np.isfinite(lw).sum()), N_ROUND, D)
        w = np.exp(lw - lw.max())
        w /= w.sum()
        cloud = th
        hist.append(log_z)
        ess_hist.append(1.0 / np.sum(w**2) / len(w))
        if rnd >= 3 and np.std(hist[-3:]) < LOGZ_TOL:
            break
    floor = FINAL_ESS_SHARE * float(np.median(ess_hist[-3:]))
    for _ in range(FINAL_REDRAWS + 1):
        th, log_q = one_round(N_CLOUD, cloud, w)
        lw, log_z, se = weigh(th, log_q)
        wf = np.exp(lw - lw.max())
        wf /= wf.sum()
        share = 1.0 / np.sum(wf**2) / len(wf)
        if share >= floor:
            break
    else:
        share = 0.0  # the last round stayed collapsed over its redraws: anneal instead (below)
    keep = wf > 0
    atoms = np.sort(xi_of(th[keep]), axis=-1)
    log_z_ordered = log_z - lgamma(D + 1)
    weights = wf[keep]
    if anneal or (anneal is None and share < JEFFREYS_ANNEAL_BELOW):
        # importance sampling has collapsed (D = 11: 0.1-0.2% effective); anneal from the first
        # law to Jeffreys instead, with moves that rejuvenate the particles (§4.2)
        atoms, log_z_ordered, se = _anneal_jeffreys(model, log_q0, draw_q0, lo, hi, rng)
        weights = np.full(len(atoms), 1.0 / len(atoms))

    return atoms, weights, log_z_ordered, se


def build_sampled_jeffreys(model: Model, *, anneal: bool | None = None) -> SampledPrior:
    """Exp-decay Jeffreys by adaptive importance sampling (§4.2): a cloud of `N_CLOUD`
    weighted draws in ordered `xi`, its normaliser over ordered `xi` and that estimate's
    standard error. `anneal=None` anneals from the first law only when importance sampling
    keeps less than `JEFFREYS_ANNEAL_BELOW` effective; `True` always anneals (T4 checks the
    annealed build at `D = 7`, where brute force is a reference)."""
    if model.family != "exp_decay":
        raise ValueError("the sampled Jeffreys path is exp-decay's (§4.2)")
    from infomax import buildcache

    D = model.D
    lo, hi = np.asarray(model.box.low, float), np.asarray(model.box.high, float)
    key = (_model_key(model), round(float(model.sigma_eff), 14), anneal, JEFFREYS_MIN_INSIDE)
    atoms, weights, log_z_ordered, se = buildcache.cached("jeffreys", key, lambda: _sampled_jeffreys_arrays(model, anneal))

    def log_density(xi):
        out = _log_sqrt_det_g(model, xi) - log_z_ordered
        # IR-3: the ordered density is 0 outside Theta and off the ordering, log 0 a true value
        out[~(np.all((xi >= lo) & (xi <= hi), axis=1) & np.all(np.diff(xi, axis=1) >= 0, axis=1))] = -np.inf
        return out

    effective = min(1.0 / float(np.sum(weights**2)), float(len(np.unique(atoms, axis=0))))
    if effective < JEFFREYS_WARN_ESS:
        warnings.warn(f"p_J at D = {D}: the cloud keeps only {effective:.0f} effective draws of {len(atoms)} "
                      "(DD-Q4)", UserWarning, stacklevel=2)
    return SampledPrior("p_J", model, atoms, weights, log_density, log_normaliser=log_z_ordered, log_normaliser_se=se)


def _require_inside(n_inside: int, n_drawn: int, D: int) -> None:
    """Raise when too few of the first law's draws fall inside `Theta` (red team F3; Rule 1 of
    `skills/write-implementation.md`): a build on a handful of points is not Jeffreys."""
    if n_inside < JEFFREYS_MIN_INSIDE:
        raise ValueError(f"p_J at D = {D}: only {n_inside} of {n_drawn} first-law draws fall inside Theta "
                         f"(at least {JEFFREYS_MIN_INSIDE} needed, DD-Q4)")


def _anneal_jeffreys(model: Model, log_q0, draw_q0, lo: np.ndarray, hi: np.ndarray,
                     rng: np.random.Generator) -> tuple[np.ndarray, float, float]:
    """Jeffreys by annealing from the first law (§4.2): `N_CLOUD` particles drawn from the
    Student-t first law, sorted, in `u = (theta_(1), log gaps)`, tempered toward Jeffreys'
    ordered density in steps that keep `ANNEAL_ESS` of them effective, each followed by
    resampling and `ANNEAL_MOVES` random-walk Metropolis moves with the particles' covariance.
    Returns the final particles in ordered `xi` (equal weights), `log Z` over ordered `xi` and a
    delta-method standard error that ignores the steps' correlation."""
    D = model.D
    log_dfact = lgamma(D + 1)

    def parts(u):
        # IR-3: lt is -inf outside Theta and where Jeffreys' density is 0, lb outside the
        # first law's range; true values, which the acceptance below never reads
        th = _theta_of_u(u)
        xi, lj = _xi_and_log_jac(th)
        jac = np.sum(u[:, 1:], axis=-1)
        inside = np.all((xi >= lo) & (xi <= hi), axis=-1)
        lt = np.full(len(u), -np.inf)
        if inside.any():
            lt[inside] = _log_sqrt_det_g(model, xi[inside]) + lj[inside] + jac[inside]
        lb = log_dfact + log_q0(th) + jac  # the first law, sorted: D! times the product
        if np.any(np.isnan(lt)) or np.any(np.isnan(lb)) or np.any(lt == np.inf) or np.any(lb == np.inf):
            raise FloatingPointError("annealed Jeffreys: a NaN or +inf log density")
        return lt, lb

    u = _u_of_theta(draw_q0(N_CLOUD))
    lt, lb = parts(u)
    ok = np.isfinite(lt) & np.isfinite(lb)
    _require_inside(int(ok.sum()), N_CLOUD, D)
    u, lt, lb = u[ok], lt[ok], lb[ok]
    n = len(u)
    beta, log_z, var, scale = 0.0, 0.0, 0.0, 2.38 / np.sqrt(D)
    for _ in range(ANNEAL_MAX_STEPS):
        lam = lt - lb

        def ess(d):
            a = d * lam
            w = np.exp(a - a.max())
            return w.sum() ** 2 / np.sum(w * w)

        d_hi = 1.0 - beta
        if ess(d_hi) >= ANNEAL_ESS * n:
            d = d_hi
        else:
            a_, b_ = 0.0, d_hi
            for _ in range(40):
                mid = 0.5 * (a_ + b_)
                a_, b_ = (mid, b_) if ess(mid) >= ANNEAL_ESS * n else (a_, mid)
            d = max(a_, 1e-12)
        inc = d * lam
        log_z += float(scipy.special.logsumexp(inc) - np.log(n))
        w = np.exp(inc - inc.max())
        var += float(np.var(w) / np.mean(w) ** 2 / n)
        beta = 1.0 if d == d_hi else beta + d
        j = _systematic(w / w.sum(), rng)
        u, lt, lb = u[j], lt[j], lb[j]
        L = np.linalg.cholesky(np.atleast_2d(np.cov(u.T)) + 1e-10 * np.eye(D))
        for _ in range(ANNEAL_MOVES):
            prop = u + scale * (rng.standard_normal((n, D)) @ L.T)
            lt_p, lb_p = parts(prop)
            ok_p = np.isfinite(lt_p) & np.isfinite(lb_p)  # outside either support, never accepted
            log_u = np.log(rng.uniform(size=n))
            acc = np.zeros(n, dtype=bool)
            acc[ok_p] = log_u[ok_p] < ((beta * lt_p[ok_p] + (1 - beta) * lb_p[ok_p])
                                       - (beta * lt[ok_p] + (1 - beta) * lb[ok_p]))
            u[acc], lt[acc], lb[acc] = prop[acc], lt_p[acc], lb_p[acc]
            scale = float(np.clip(scale * np.exp(acc.mean() - 0.25), 0.02, 3.0))
        if beta >= 1.0:
            break
    else:
        raise RuntimeError(f"annealed Jeffreys at D = {D} did not reach beta = 1")
    atoms = np.sort(_xi_and_log_jac(_theta_of_u(u))[0], axis=-1)
    return atoms, log_z, float(np.sqrt(var))


def sampled_from(prior, model: Model, name: str, *, thin_route: str = "unordered",
                 n_anneal: int = N_ANNEAL) -> SampledPrior:
    """A continuous prior with a direct sampler and a normalised density (`p_U`, `p_LN`)
    carried as an equal-weight cloud of `N_CLOUD` of its draws (§4.4); `thin_route` and
    `n_anneal` as `SampledPrior`'s."""
    rng = np.random.default_rng(SAMPLED_SEED + 100 + model.D)
    atoms = prior.sample(N_CLOUD, rng)
    return SampledPrior(name, model, atoms, np.full(len(atoms), 1.0 / len(atoms)), prior.log_density,
                        log_normaliser=getattr(prior, "log_normaliser", 0.0), thin_route=thin_route,
                        n_anneal=n_anneal)

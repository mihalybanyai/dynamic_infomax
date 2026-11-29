"""The log-normal priors `p_LN` and `p_LN^*`, exp-decay only (spec 002 §4.2, OQ-3).

`p_LN`: each log decay time normal with `(theta_bar, tau) = (0, 1)`, as A&M, sorted.
`p_LN^*`: the member of the same family whose `(theta_bar, tau)` maximise
`I_pi(Theta; X_{1:N})`, found by Nelder–Mead with common random numbers.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.stats

from infomax.models import Model


def _theta_xi(xi):
    """The log decay time `theta = -log(-log xi)` of a rate `xi` in `[0, 1]`. At the edges it
    is `-inf` (`xi = 0`) and `+inf` (`xi = 1`), true limits (IR-3): they reach only the normal
    law's cdf and logpdf, which are exact there."""
    xi = np.asarray(xi, dtype=float)
    if np.any(np.isnan(xi)) or np.any((xi < 0) | (xi > 1)):
        raise FloatingPointError("_theta_xi: a rate outside [0, 1]")
    out = np.where(xi <= 0, -np.inf, np.inf)
    inner = (xi > 0) & (xi < 1)
    out[inner] = -np.log(-np.log(xi[inner]))
    return out


def build_pln(model: Model, theta_bar: float = 0.0, tau: float = 1.0):
    """`p_LN` with the given parameters (A&M's are the default).

    Each log decay time `theta_mu = -log(-log xi_mu)` is `N(theta_bar, tau^2)`, sorted: an
    `ExpDecayProductPrior` with per-rate density `h(xi) = phi_tau(theta) / (xi (-log xi))`.
    On the matched box each rate's law is truncated to the box and renormalised."""
    from infomax.priors002 import ExpDecayProductPrior, log_diff_ndtr

    if model.family != "exp_decay":
        raise ValueError("p_LN is carried in exp-decay only (§4.2)")
    if not tau > 0:
        raise ValueError("tau must be positive")
    lo, hi = float(model.box.low[0]), float(model.box.high[0])
    # IR-3: an untruncated side is the true bound -inf or +inf, exact in log_diff_ndtr
    z_lo = -np.inf if lo <= 0 else (_theta_xi(lo) - theta_bar) / tau
    z_hi = np.inf if hi >= 1 else (_theta_xi(hi) - theta_bar) / tau
    log_mass = float(log_diff_ndtr(np.array(z_hi), np.array(z_lo)))

    def log_h(xi):
        xi = np.asarray(xi, dtype=float)
        if np.any(np.isnan(xi)):
            raise FloatingPointError("p_LN: a NaN rate")
        # IR-3: the density is 0 outside (0, 1), and tends to 0 at its edges (the normal's
        # tail in theta beats the Jacobian), so -inf there is a true value; it is computed on
        # the open interval only
        out = np.full(xi.shape, -np.inf)
        inner = (xi > 0) & (xi < 1)
        lx = np.log(xi[inner])
        out[inner] = scipy.stats.norm.logpdf(-np.log(-lx), theta_bar, tau) - lx - np.log(-lx) - log_mass
        return out

    def log_H_interval(a, b):
        za = np.where(np.asarray(a) <= 0, -np.inf, (_theta_xi(np.maximum(a, 1e-300)) - theta_bar) / tau)
        zb = np.where(np.asarray(b) >= 1, np.inf, (_theta_xi(np.minimum(b, 1 - 1e-16)) - theta_bar) / tau)
        return log_diff_ndtr(zb, za) - log_mass

    def sampler(n, rng):
        z = rng.standard_normal((n, model.D))
        if np.isfinite(z_lo) or np.isfinite(z_hi):
            u = scipy.stats.norm.cdf(z)
            p_lo, p_hi = scipy.stats.norm.cdf(z_lo), scipy.stats.norm.cdf(z_hi)
            z = scipy.stats.norm.ppf(p_lo + (p_hi - p_lo) * u)
        th = np.sort(theta_bar + tau * z, axis=-1)
        return np.exp(-np.exp(-th))

    def inv_H(a, b, u):
        za = np.where(np.asarray(a) <= 0, -np.inf, (_theta_xi(np.maximum(a, 1e-300)) - theta_bar) / tau)
        zb = np.where(np.asarray(b) >= 1, np.inf, (_theta_xi(np.minimum(b, 1 - 1e-16)) - theta_bar) / tau)
        # quantiles in the tail-stable direction: the survival side for positive z
        pa, pb = scipy.stats.norm.cdf(za), scipy.stats.norm.cdf(zb)
        z = scipy.stats.norm.ppf(pa + (pb - pa) * u)
        sa, sb = scipy.stats.norm.sf(za), scipy.stats.norm.sf(zb)
        z_sf = scipy.stats.norm.isf(sa - (sa - sb) * u)
        z = np.where(np.broadcast_to(za, z.shape) > 0, z_sf, z)
        return np.exp(-np.exp(-(theta_bar + tau * z)))

    prior = ExpDecayProductPrior("p_LN", model, log_h, log_H_interval, sampler, inv_H=inv_H)
    prior.theta_bar, prior.tau = float(theta_bar), float(tau)
    from infomax.sampled import GRID_MAX_D, sampled_from

    if model.D > GRID_MAX_D:  # beyond the grids: a cloud of its draws (§4.4, OQ-13)
        cloud = sampled_from(prior, model, "p_LN")
        cloud.theta_bar, cloud.tau = prior.theta_bar, prior.tau
        return cloud
    return prior


@dataclass(frozen=True)
class TunedLogNormal:
    """`p_LN^*` and the information it reaches."""

    prior: object
    theta_bar: float
    tau: float
    information: float


def search_information(model: Model, theta_bar: float, tau: float, *, rng: np.random.Generator, n: int = 4096) -> float:
    """The information `p_LN^*`'s search maximises (§4.2, DD-L1). Up to `GRID_MAX_D` it is
    `mutual_information` of the log-normal on its grid. Above, where the log-normal is a cloud
    of its draws, it is the information of the plain cloud's mixture, which uses the same
    draws in every trial: the routed marginal reseeds its per-point estimates with every
    datum, and at `D = 6` moved the objective by 1.2e-3 nats for a step of 1e-6 in `tau`,
    against Nelder–Mead's `fatol` of 1e-5 (red team F6)."""
    from infomax.score import mutual_information

    prior = build_pln(model, theta_bar, tau)
    if hasattr(prior, "per_point_log_marginal"):
        prior = prior.cloud()
    return mutual_information(prior, model, rng=rng, n=n)


def build_pln_star(model: Model, rng: np.random.Generator, *, n: int = 4096) -> TunedLogNormal:
    """`p_LN^*`, the budget-tuned log-normal (§4.2).

    Nelder–Mead over `(theta_bar, log tau)` from A&M's `(0, 1)`, maximising
    `search_information` with common random numbers: one generator state, drawn once from
    `rng`, is reused for every trial, so the objective is a smooth function of the parameters
    (DD-L1). Above `GRID_MAX_D` the reported information is the routed one, on the same
    draws."""
    import scipy.optimize

    from infomax.score import mutual_information

    seed = int(rng.integers(0, 2**63 - 1))

    def neg_info(params):
        bar, log_tau = params
        return -search_information(model, bar, float(np.exp(log_tau)), rng=np.random.default_rng(seed), n=n)

    res = scipy.optimize.minimize(
        neg_info, x0=np.array([0.0, 0.0]), method="Nelder-Mead",
        options={"xatol": 1e-2, "fatol": 1e-5, "initial_simplex": np.array([[0.0, 0.0], [0.5, 0.0], [0.0, 0.5]]), "maxiter": 200},
    )
    bar, tau = float(res.x[0]), float(np.exp(res.x[1]))
    prior = build_pln(model, bar, tau)
    prior.name = "p_LN^*"
    information = float(-res.fun)
    if hasattr(prior, "per_point_log_marginal"):
        information = mutual_information(prior, model, rng=np.random.default_rng(seed), n=n)
    return TunedLogNormal(prior=prior, theta_bar=bar, tau=tau, information=information)

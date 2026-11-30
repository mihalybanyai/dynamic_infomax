"""The capacity solver behind `p*` and `p_lat` on a candidate set (spec 002 §4.2).

Spec: specs/002-foreign-q-prediction.md §4.2 ("Blahut–Arimoto on a candidate set ...
reusing spec 000's loop"; the `p_lat` update; the two-sided stopping bound). New in
spec 002.

The fixed point sought is the Blahut–Arimoto one: weights `w` on the candidates with the
per-state objective `f_i(w)` equal to its average `lambda = sum_i w_i f_i` on the support
and at most `lambda` off it. For `p*`, `f_i` is the divergence
`D_KL(p(.|theta_i) || m_w)`; for `p_lat` it is the difference of two such divergences at
budgets `N + M` and `N` (§4.2). The solver (design decision DD-S1) runs

1. spec 000's overrelaxed Blahut–Arimoto loop (`infomax.ba.blahut_arimoto`, with the
   per-cell divergence injected as a callable, §4.6) as a warm start, on a cheap
   objective over a subset of the candidates;
2. an active-set Newton method on the fixed-point equations `f_i(w) = lambda` (`i` in the
   support), `sum w = 1`, with the accurate objective; atoms whose weight is driven to zero
   leave the support;
3. a sweep over every candidate: those with `f_c > lambda + add_tol` join the support,
   and steps 2–3 repeat until none does.

At the end `max_c f_c - lambda`, the Csiszár gap over the candidates, is below `add_tol`,
unless the round cap stops the solve first (`ROUND_CAP` beyond one-dimensional data). The
solution says which: `converged`, and `max_violation`, the gap it ends with (DD-S1).
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import scipy.linalg
import scipy.special
import scipy.stats
from scipy.spatial import cKDTree

from infomax.ba import blahut_arimoto
from infomax.mixture import DEFAULT_NQ, FIXED_SEED, GH_TOP_FAST, KernelTable, elk_divergence, log0


# ---------------------------------------------------------------------------
# Objectives
# ---------------------------------------------------------------------------


class GaussianObjective:
    """`f_i(w) = D_KL(N(Y_i, s^2 1) || sum_j w_j N(Y_j, s^2 1))` over candidate predictions `Y`."""

    def __init__(self, Y: np.ndarray, s: float, *, n_q: int = DEFAULT_NQ, seed: int = FIXED_SEED, fast: bool = False) -> None:
        self.Y = np.atleast_2d(np.asarray(Y, dtype=float))
        self.s = float(s)
        self.n_q = n_q
        self.seed = seed
        self.n = self.Y.shape[0]
        self.one_d = self.Y.shape[1] == 1
        self.dtype = np.float32 if (fast and not self.one_d) else np.float64
        self.precision = 0.0 if self.dtype == np.float64 else 2e-7  # float32 for the fast objective (DD-K1)
        self.gh_top = GH_TOP_FAST if fast else None
        self._cache: dict = {}

    def _table(self, states: np.ndarray, atoms: np.ndarray) -> KernelTable:
        key = (states.tobytes(), atoms.tobytes())
        hit = self._cache.get(key)
        if hit is None:
            if len(self._cache) > 8:
                self._cache.clear()
            hit = KernelTable(self.Y[states], self.Y[atoms], self.s, n_q=self.n_q, seed=self.seed, dtype=self.dtype, gh_top=self.gh_top)
            self._cache[key] = hit
        return hit

    true_infinities = False
    """The divergence to a Gaussian mixture is finite: no infinity is a value here (IR-3)."""

    def isolated(self, S: np.ndarray, w: np.ndarray) -> np.ndarray:
        """Members of `S` with no weighted neighbour in the table: no divergence is defined
        for them there (`KernelTable.empty`)."""
        return self._table(S, S).empty(w)

    def f_and_jac(self, S: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return self._table(S, S).f_and_jacobian(w)

    def f_S(self, S: np.ndarray, w: np.ndarray) -> np.ndarray:
        return self._table(S, S).f(log0(w))

    def f(self, states: np.ndarray, S: np.ndarray, w: np.ndarray, *, chunk: int = 256) -> np.ndarray:
        lw = log0(w)
        out = np.empty(states.size)
        for a in range(0, states.size, chunk):
            st = states[a : a + chunk]
            table = KernelTable(self.Y[st], self.Y[S], self.s, n_q=self.n_q, seed=self.seed, dtype=self.dtype, gh_top=self.gh_top)
            out[a : a + chunk] = table.f(lw)
        return out

    def cheap_f(self, S: np.ndarray, w: np.ndarray) -> np.ndarray:
        """Warm-start objective: exact in 1-D, A&M's kernel approximation otherwise (DD-K2)."""
        if self.one_d:
            return self.f_and_jac(S, w)[0]
        return elk_divergence(self.Y[S], self.Y[S], log0(w), self.s)

    def upper_bound(self, states: np.ndarray, S: np.ndarray, w: np.ndarray) -> np.ndarray:
        """`-log sum_j w_j exp(-|Y_c - Y_j|^2 / 2 s^2) >= f_c` (Jensen), to skip candidates."""
        lw = log0(w)
        tree = cKDTree(self.Y[S] / self.s)
        k = min(32, S.size)
        d, j = tree.query(self.Y[states] / self.s, k=k)
        d, j = np.atleast_2d(d).reshape(states.size, k), np.atleast_2d(j).reshape(states.size, k)
        return -scipy.special.logsumexp(lw[j] - 0.5 * d**2, axis=1)


class DifferenceObjective:
    """`f^(a) - f^(b)`: the `p_lat` update's difference of divergences at two noises (§4.2).
    `b = None` stands for budget 0, whose divergence is 0."""

    def __init__(self, a, b=None) -> None:
        self.a, self.b = a, b
        self.n = a.n
        self.one_d = getattr(a, "one_d", True)
        # with no second term the objective is exactly `a`, on exactly `a`'s path (T16(c))
        self.precision = getattr(a, "precision", 0.0) * (1 if b is None else 2)
        # the difference of two divergences keeps the light damping it was tuned with
        # (p_lat's solve stalled at MU_FLOOR); with no second term it is `a` exactly
        self.mu_floor = getattr(a, "mu_floor", MU_FLOOR) if b is None else 1e-10
        if b is None and hasattr(a, "upper_bound"):
            self.upper_bound = a.upper_bound
        self.true_infinities = a.true_infinities

    def isolated(self, S, w):
        """Members isolated in either table: the two noises' cut-offs differ."""
        out = self.a.isolated(S, w)
        return out if self.b is None else out | self.b.isolated(S, w)

    def f_and_jac(self, S, w):
        fa, ja = self.a.f_and_jac(S, w)
        if self.b is None:
            return fa, ja
        fb, jb = self.b.f_and_jac(S, w)
        return _difference(fa, fb), ja - jb

    def f(self, states, S, w, **kw):
        out = self.a.f(states, S, w, **kw)
        return out if self.b is None else _difference(out, self.b.f(states, S, w, **kw))

    def f_S(self, S, w):
        out = self.a.f_S(S, w)
        return out if self.b is None else _difference(out, self.b.f_S(S, w))

    def cheap_f(self, S, w):
        out = self.a.cheap_f(S, w)
        return out if self.b is None else out - self.b.cheap_f(S, w)

    def upper_bound(self, states, S, w):
        return None


class BinomialObjective:
    """Binomial divergences `D_KL(Bin(n, theta_i) || sum_j w_j Bin(n, theta_j))`, exact."""

    mu_floor = 1e-10
    true_infinities = True
    """A state that can produce a count the mixture cannot has an infinite divergence, a true
    value (IR-3); see `_parts`."""

    def __init__(self, theta: np.ndarray, n: int) -> None:
        theta = np.asarray(theta, dtype=float).reshape(-1)
        k = np.arange(n + 1)
        self.P = scipy.stats.binom.pmf(k[None, :], n, theta[:, None])  # (n_cand, n+1)
        self.L = log0(self.P)  # -inf where theta is 0 or 1 and the count impossible, a true value
        self.n = theta.size
        self.one_d = True

    def _parts(self, states, S, w):
        px = w @ self.P[S]
        P, L = self.P[states], self.L[states]
        on = P > 0  # a count the state can produce; elsewhere its term is 0, not 0 * log 0
        empty = on & (px[None, :] == 0)  # a count the state produces and the mixture cannot
        ok = on & ~empty
        logpx = log0(px)
        terms = np.zeros(P.shape)
        terms[ok] = P[ok] * (L[ok] - np.broadcast_to(logpx, P.shape)[ok])
        f = terms.sum(axis=1)
        # IR-3: the divergence is then truly infinite, a true value. Only a weightless or
        # outside state can have it (an atom produces no count the mixture lacks). In the
        # candidate sweep comparisons and the ordering of violators read it, and
        # `max_violation` is then truly infinite; inside the support such a state is isolated
        # and leaves before Newton (`isolated`, `_drop_isolated`), so no sum receives it.
        f[np.any(empty, axis=1)] = np.inf
        return f, px

    def isolated(self, S, w):
        """Members of `S` that can produce a count the mixture cannot."""
        px = w @ self.P[S]
        return np.any((self.P[S] > 0) & (px[None, :] == 0), axis=1)

    def f_and_jac(self, S, w):
        f, px = self._parts(S, S, w)
        ratio = np.divide(self.P[S], px, out=np.zeros(self.P[S].shape), where=px > 0)  # (|S|, n+1)
        jac = -self.P[S] @ ratio.T
        return f, jac

    def f(self, states, S, w, **kw):
        return self._parts(states, S, w)[0]

    def f_S(self, S, w):
        return self._parts(S, S, w)[0]

    def cheap_f(self, S, w):
        return self._parts(S, S, w)[0]

    def upper_bound(self, states, S, w):
        return None


# ---------------------------------------------------------------------------
# The solver
# ---------------------------------------------------------------------------


@dataclass
class CapacitySolution:
    """Weights over every candidate, the value `lambda = sum w f`, and the objective at
    every candidate (the two sides of the stopping bound are `lambda` and `max f`)."""

    masses: np.ndarray
    value: float
    f_all: np.ndarray
    n_outer: int
    support_residual: float = 0.0
    converged: bool = True
    max_violation: float = 0.0


ROUND_CAP: int = 24
"""Outer rounds after which a solve beyond one-dimensional data stops, converged or not, and
says so (DD-S1). Was 12, which stopped three of five instrumented builds short of the rule;
in a trace the cone `D = 4` `p_lat` converged in 24 rounds, the cheap cell's `p*_{10N}` in 14
and the cone `D = 4` `p*` in 15 (red team F2, MB, 2026-11-27)."""


def _wdot(w: np.ndarray, f: np.ndarray) -> float:
    """`sum w f`. Every objective that reaches it is finite (IR-3): members with an empty
    mixture leave the support first (`_drop_isolated`). A non-finite entry, weighted or not,
    is a bug and raises; a matrix product would turn `0 * inf` into a NaN unseen."""
    f = np.asarray(f, dtype=float)
    if not np.all(np.isfinite(f)):
        raise FloatingPointError(f"capacity: {int(np.sum(~np.isfinite(f)))} non-finite objectives in a weighted sum")
    return float(np.asarray(w, dtype=float) @ f)


def _difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """`a - b` for `p_lat`'s difference of divergences (IR-3): both must be finite. A state
    with an empty mixture in a table never gets here (`_drop_isolated`); in the candidate
    sweep every support weight is positive, so no Gaussian table is empty. An infinity here,
    in either term, raises: for the binomial, `inf - inf` has no value."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        raise FloatingPointError("capacity: a non-finite divergence in p_lat's difference")
    return a - b


MU_FLOOR = 1e-5
"""Floor of the Newton step's Levenberg–Marquardt damping, relative to the Hessian's scale
(DD-S1). With near-duplicate candidates the system is near-singular; at a floor of `1e-8`
rounding-level differences in the divergences sent the steps in different directions and
the solve stalled. `1e-5` was the fastest robust value at the cheap cell (`1e-6`: 9.3 s,
`1e-5`: 6.8 s, `1e-4`: 16.8 s and a residual of 2e-3)."""


ENTRANT_WEIGHT: float = 1e-12
"""An entrant with no weighted neighbour joins the support with this weight relative to the
largest, the floor `_ba_on` uses, not with weight 0: at weight 0 its mixture in the kernel
table is empty and its objective infinite, which stalled every Newton step on `p_lat` at the
square cone `D = 3`, while the stopping rule did not look at the support's weightless
members, and the solve reported convergence with 320 candidates uncovered (2026-11-29,
IR-3). Until Newton or a Blahut–Arimoto step gives it weight, such an entrant is `seeded`,
and on the simplex's boundary (`_on_boundary`). Every other entrant joins with weight 0, as
before (`_admit`)."""


def _admit(obj, S: np.ndarray, w: np.ndarray, add: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The support with the entrants `add` admitted, sorted, and its `seeded` mask. Every
    member of `S` has weight. An entrant with a weighted neighbour joins with weight 0, on the
    simplex's boundary, where its objective and its Jacobian column are finite. One without
    (`obj.isolated`) joins seeded at `ENTRANT_WEIGHT`, so that its mixture is not empty.

    Seeding every entrant was tried first: at the hypercone `D = 4`, an entrant seeded beside
    atoms of weight `1e-13` has a Jacobian entry near `-1/w`, `1e12` times the others', which
    sets the damping's scale (`MU_FLOOR`). Newton crawled, its linear systems reached a
    condition number of `1e19` (`LinAlgWarning`), and the solve stopped at the round cap
    with 0.92 nats of violation (2026-11-29)."""
    S = np.concatenate([S, add])
    w = np.concatenate([w, np.zeros(add.size)])
    seeded = obj.isolated(S, w)
    if np.any(seeded[: S.size - add.size]):
        raise FloatingPointError("capacity: a weighted member of the support with an empty mixture")
    w[seeded] = ENTRANT_WEIGHT * w.max()
    w /= w.sum()
    srt = np.argsort(S)
    return S[srt], w[srt], seeded[srt]


def _on_boundary(w: np.ndarray, seeded: np.ndarray) -> np.ndarray:
    """Members on the simplex's boundary, for Newton and for the stopping rule: weight 0 (up to
    underflow), or an entrant still `seeded` at `ENTRANT_WEIGHT`. On the boundary a member is
    pinned when the step would lower it, and leaves when its objective lies below lambda.
    Otherwise a seeded entrant that Newton wants out caps the step at its own weight by the
    ratio test, and each one costs a Newton iteration (2026-11-29).

    The state is a mask, not a weight threshold (IR-3: no value as a flag). A threshold of
    `1e-10` of the largest weight also caught the atoms a solution legitimately holds below
    it: the converged `p_lat` at the hypercone `D = 4` has 13, down to `7e-13`. They left the
    support before every sweep and re-entered from it, and the solve stopped at the round
    cap with a violation of 20.5 nats (slow suite, 2026-11-29)."""
    return seeded | (w <= 1e-300)


def _drop_isolated(obj, S: np.ndarray, w: np.ndarray, *aligned: np.ndarray) -> tuple[np.ndarray, ...]:
    """Members of the support whose mixture is empty in the objective (no weighted neighbour
    in a kernel table; for the binomial, a count the mixture cannot produce) leave it before
    the objective is evaluated (IR-3): there is no finite value for them to carry. Such a
    member is weightless, since an atom is its own neighbour, and dropping weightless
    members leaves every other member's weighted neighbours in place. If it still violates,
    the outer sweep finds it and it re-enters seeded (`_admit`). Arrays in `aligned`
    (one entry per member) lose the same entries."""
    iso = obj.isolated(S, w)
    if not np.any(iso):
        return (S, w, *aligned)
    if np.any(w[iso] > 0):
        raise FloatingPointError("capacity: a weighted member of the support with an empty mixture")
    keep = ~iso
    return (S[keep], w[keep] / w[keep].sum(), *(a[keep] for a in aligned))


def _solve_bordered(B: np.ndarray, g: np.ndarray) -> np.ndarray:
    """The `x` with `B x + nu 1 = g` and `sum x = 0`: Newton's step on the simplex, for `B` the
    damped Hessian on the free members (negative definite). Solved after symmetric diagonal
    equilibration, `x = d y` with `d = |diag B|^(-1/2)`, which leaves a unit diagonal and every
    off-diagonal entry below 1 in size, and the constraint's row scaled to a largest entry of 1.

    Unscaled, a member whose mixture is almost all its own weight, or nearly empty, has a
    Hessian entry near `-1/w` (to `1e80` at the square cone `D = 3`), and scipy reports the
    system as near-singular (`LinAlgWarning`, rcond to `1e-80`), though the spread is only
    one of scale. The solve before 2026-11-29 used `np.linalg.solve`, which does not report
    it. scipy still warns on a system that equilibration leaves near-singular, such as
    near-duplicate candidates (`MU_FLOOR`), and checks its inputs are finite (IR-3)."""
    d = 1.0 / np.sqrt(np.abs(np.diag(B)))  # every diagonal entry is at most -mu * scale < 0
    b = d / d.max()
    k = B.shape[0]
    A = np.zeros((k + 1, k + 1))
    A[:k, :k] = d[:, None] * B * d[None, :]
    A[:k, k] = b
    A[k, :k] = b
    rhs = np.concatenate([d * g, [0.0]])
    try:
        y = scipy.linalg.solve(A, rhs)[:k]
    except scipy.linalg.LinAlgError:
        y = scipy.linalg.lstsq(A, rhs, cond=1e-14)[0][:k]
    return d * y


def _newton(obj, S: np.ndarray, w: np.ndarray, *, tol: float, seeded: np.ndarray | None = None,
            max_iter: int = 40):
    """Projected Newton ascent on `I(w) = sum_i w_i f_i(w)` over the simplex (DD-S1).

    The model is `f` for the gradient (constant shifts do not matter on the simplex) and
    the symmetrised Jacobian `(J + J^T)/2`, minus a Levenberg–Marquardt shift so that it is
    negative definite: the Hessian of the information is `-∫ p_i p_l / m <= 0`. Steps are
    taken by an Armijo line search on `I`, so `I` never falls. A step that drives a weight
    to zero stops at the boundary, that weight exactly zero, and that atom leaves the support
    if its `f` lies below `lambda = sum w f`; so does a `seeded` entrant (`_on_boundary`),
    which leaves `seeded` once a step raises it. Atoms may sit at weight 0 while a weighted neighbour gives them a
    divergence; one without leaves (`_drop_isolated`). Stops when
    `max_S |f_i - lambda| < tol` (floored at the objective's precision) or `I` stalls.
    Returns the support, its weights, lambda, `f` on the support and its `seeded` mask."""
    S = S.copy()
    w = np.asarray(w, dtype=float).copy()
    seeded = np.zeros(S.size, dtype=bool) if seeded is None else np.asarray(seeded, dtype=bool).copy()
    prec = getattr(obj, "precision", 0.0)
    tol = max(tol, prec)
    S, w, seeded = _drop_isolated(obj, S, w, seeded)
    f, J = obj.f_and_jac(S, w)
    I = _wdot(w, f)
    mu_floor = getattr(obj, "mu_floor", MU_FLOOR)
    mu = mu_floor
    stall = 0
    for _ in range(max_iter):
        lam = _wdot(w, f)
        out = _on_boundary(w, seeded) & (f <= lam)
        if np.any(out) and np.sum(~out) >= 1:
            keep = ~out
            S, w, seeded = _drop_isolated(obj, S[keep], w[keep] / w[keep].sum(), seeded[keep])
            f, J = obj.f_and_jac(S, w)
            lam = _wdot(w, f)
        active = ~_on_boundary(w, seeded)
        if float(np.max(np.abs(f[active] - lam))) < tol and not np.any(f[~active] > lam + tol):
            break
        k = S.size
        H = 0.5 * (J + J.T)
        scale = max(1e-300, float(np.max(np.abs(np.diag(H)))))
        free = np.ones(k, dtype=bool)
        at0 = ~active
        for _rep in range(3):
            idx = np.flatnonzero(free)
            kf = idx.size
            sol = _solve_bordered(H[np.ix_(idx, idx)] - mu * scale * np.eye(kf), -(f[idx] - lam))
            dw = np.zeros(k)
            dw[idx] = sol
            pinned = at0 & (dw < 0)
            if not np.any(pinned):
                break
            free &= ~pinned  # atoms on the boundary that the step would push lower stay where they are
        dw[at0 & (dw < 0)] = 0.0
        slope = float(f @ dw)
        if slope <= 0:  # not an ascent direction: fall back to the projected gradient
            dw = f - lam
            dw[at0 & (dw < 0)] = 0.0
            dw -= np.where(dw != 0, 1.0, 0.0) * dw.sum() / max(1, np.count_nonzero(dw))
            slope = float(f @ dw)
            if slope <= 0:
                break
        neg = dw < 0
        if np.any(neg):
            ratio = -w[neg] / dw[neg]
            a_max = float(np.min(ratio))
            blocking = np.flatnonzero(neg)[ratio == a_max]  # the weights a step of a_max takes to zero
        else:
            a_max, blocking = None, np.empty(0, dtype=int)  # None: no weight bounds the step
        if a_max is not None and a_max <= 0:
            break
        alpha = 1.0 if a_max is None else min(1.0, a_max)
        raised = seeded & (dw > 0)  # seeded entrants this step gives weight
        improved = False
        for _ls in range(40):
            w_try = np.maximum(w + alpha * dw, 0.0)
            if alpha == a_max:
                # the step ends where these weights reach zero: exactly zero, not the rounding
                # residue (up to 1e-19) that `w + a_max dw` leaves, which would block the next step
                w_try[blocking] = 0.0
            w_try /= w_try.sum()
            # a step to the boundary can leave a member weightless among weightless neighbours
            S_try, w_try, seeded_try, raised_try = _drop_isolated(obj, S, w_try, seeded, raised)
            f_try = obj.f_S(S_try, w_try)
            I_try = _wdot(w_try, f_try)
            if I_try >= I + 1e-6 * alpha * slope or (alpha == a_max and I_try >= I):
                improved = True
                break
            alpha *= 0.5
        if not improved:
            mu = min(mu * 100.0, 1e2)
            stall += 1
            if stall >= 4:
                break
            continue
        stall = 0
        mu = max(mu / 10.0, mu_floor)
        gain = I_try - I
        # a step cut short at the boundary changes which members sit there, and is progress
        # however little it gains: a light member blocks a step of its own weight's size
        to_boundary = alpha == a_max
        S, w, seeded = S_try, w_try, seeded_try & ~raised_try
        lam = _wdot(w, f_try)
        # an atom at zero stays free only while its f exceeds lambda
        drop = _on_boundary(w, seeded) & (f_try <= lam)
        dropped = bool(np.any(drop) and np.sum(~drop) >= 1)
        if dropped:
            S, w, seeded = S[~drop], w[~drop] / w[~drop].sum(), seeded[~drop]
        S, w, seeded = _drop_isolated(obj, S, w, seeded)
        f, J = obj.f_and_jac(S, w)
        I = _wdot(w, f)
        if not dropped and not to_boundary and gain < 1e-15 * max(1.0, abs(I)):
            break
    lam = _wdot(w, f)
    return S, w, lam, f, seeded


def _separated(obj, order: np.ndarray, *, min_sep: float, cap: int) -> np.ndarray:
    """The strongest violators, at least `min_sep` noise units apart, at most `cap`."""
    Y = getattr(obj, "Y", None)
    if Y is None and hasattr(obj, "a"):
        Y = getattr(obj.a, "Y", None)
    if Y is None:
        return order[:cap]
    s = obj.s if hasattr(obj, "s") else obj.a.s
    chosen = []
    for i in order:
        if all(np.sum((Y[i] - Y[j]) ** 2) >= (min_sep * s) ** 2 for j in chosen):
            chosen.append(i)
            if len(chosen) >= cap:
                break
    return np.array(chosen, dtype=int)


def _ba_on(obj, S: np.ndarray, w: np.ndarray, *, cheap: bool, iters: int, eps: float = 1e-10) -> np.ndarray:
    """Spec 000's overrelaxed Blahut–Arimoto loop with the per-cell divergence injected."""
    fn = (lambda p: obj.cheap_f(S, p)) if cheap else (lambda p: obj.f_S(S, p))
    init = np.maximum(w, 1e-12 * max(w.max(), 1e-300))
    res = blahut_arimoto(f_kl=fn, n_cells=S.size, init=init / init.sum(), eps_i=eps, tau_min=2, tau_max=iters)
    return res.prior.masses()


def solve_capacity(
    obj,
    *,
    fast=None,
    initial: np.ndarray | None = None,
    tol: float = 1e-8,
    add_tol: float | None = None,
    max_outer: int = 80,
    ba_iters: int = 400,
    keep_threshold: float = 1e-6,
) -> CapacitySolution:
    """Maximise over weights on `obj`'s candidates (DD-S1); `initial` is an optional
    starting support (candidate indices), by default every candidate. `fast`, if given, is
    a cheaper version of `obj` (fewer quadrature points) used to reach the neighbourhood
    of the fixed point and to screen the candidate sweep."""
    fast = obj if fast is None else fast
    n = obj.n
    add_tol = tol if add_tol is None else add_tol
    support_tol = add_tol
    if not getattr(obj, "one_d", True):
        # quadrature-based divergences beyond 1-D (DD-S1): violations below 1e-3 nats are
        # not chased, and the equalizer on the support is accepted at 2e-3 nats once the
        # information has stopped rising (near-duplicate candidates make the last digits
        # of the split between them ill-determined and irrelevant to I)
        add_tol = max(add_tol, 1e-3)
        support_tol = 2e-3
        max_outer = min(max_outer, ROUND_CAP)
    lam_prev: float | None = None  # the previous round's value; none before the first
    final_resid = 0.0  # set in every round
    converged = False
    S = np.arange(n) if initial is None else np.unique(np.asarray(initial, dtype=int))
    w = np.full(S.size, 1.0 / S.size)
    # 1. warm start on the cheap objective
    w = _ba_on(obj, S, w, cheap=True, iters=ba_iters)
    keep = w > keep_threshold * w.max()
    S, w = S[keep], w[keep] / w[keep].sum()
    f_all = None
    lam = 0.0
    # 2a. accurate-enough BA steps and Newton on the fast objective
    w = _ba_on(fast, S, w, cheap=False, iters=40)
    keep = w > 1e-14
    S, w = S[keep], w[keep] / w[keep].sum()
    seeded = np.zeros(S.size, dtype=bool)  # entrants not yet given weight (`_on_boundary`); none yet
    if fast is not obj:
        S, w, _, _, seeded = _newton(fast, S, w, tol=1e-6)
    for outer in range(max_outer):
        # 2b. Newton on the fixed-point equations of the accurate objective
        tol_round = 0.1 * add_tol
        S, w, lam, f_S, seeded = _newton(obj, S, w, tol=tol_round, seeded=seeded)
        for _again in range(2):
            act = ~_on_boundary(w, seeded)
            if float(np.max(np.abs(f_S[act] - lam))) <= support_tol:
                break
            w = _ba_on(obj, S, w, cheap=False, iters=30)
            seeded = np.zeros(S.size, dtype=bool)  # BA gives every member weight
            S, w, lam, f_S, seeded = _newton(obj, S, w, tol=tol_round, seeded=seeded)
        # members on the boundary (weightless, or entrants never given weight) leave the support
        # before the sweep, so that none can violate unseen inside it; any that still violate
        # are found below and re-enter seeded
        pos = ~_on_boundary(w, seeded)
        if not np.all(pos):
            S, w, f_S = S[pos], w[pos] / w[pos].sum(), f_S[pos]
        seeded = np.zeros(S.size, dtype=bool)
        # 3. sweep every candidate: the Jensen bound first, then the fast objective, then
        # the accurate one only where a violation is still possible
        f_all = np.empty(n)  # every entry is set below: S's from f_S, the others' by the sweep
        f_all[S] = f_S
        others = np.setdiff1d(np.arange(n), S)
        if others.size:
            ub = obj.upper_bound(others, S, w)
            if ub is None:
                check = others
                if fast is not obj:
                    f_fast = fast.f(others, S, w)
                    f_all[others] = f_fast
                    check = others[f_fast > lam + add_tol - 0.02]
                if check.size:
                    f_all[check] = obj.f(check, S, w)
            else:
                f_all[others] = ub
                check = others[ub > lam + add_tol]
                if check.size and fast is not obj:
                    f_fast = fast.f(check, S, w)
                    f_all[check] = f_fast
                    check = check[f_fast > lam + add_tol - 0.02]
                if check.size:
                    f_all[check] = obj.f(check, S, w)
        # IR-3: every support weight is positive, so no Gaussian table is empty and every value
        # is finite. Only the binomial has true infinities (a count the mixture cannot produce,
        # `BinomialObjective._parts`); they are read below by comparisons, by the ordering of
        # violators, and by `max_violation`, which is then truly infinite. Anything else raises.
        if np.any(np.isnan(f_all)) or (not obj.true_infinities and not np.all(np.isfinite(f_all))):
            raise FloatingPointError(f"capacity: {int(np.sum(~np.isfinite(f_all)))} candidates with a non-finite objective")
        viol = np.setdiff1d(np.flatnonzero(f_all > lam + add_tol), S)
        resid = float(np.max(np.abs(f_S - lam)))  # every member is off the boundary here
        final_resid = resid
        support_ok = resid <= max(add_tol, 10 * getattr(obj, "precision", 0.0)) or (
            resid <= support_tol and lam_prev is not None and lam - lam_prev < 1e-7
        )
        lam_prev = lam
        if viol.size == 0 and support_ok:
            converged = True
            break
        if viol.size == 0:
            # Newton stalled on the support: a few BA steps there, then Newton again
            w = _ba_on(obj, S, w, cheap=False, iters=50)
            keep = w > 1e-14
            S, w = S[keep], w[keep] / w[keep].sum()
            seeded = np.zeros(S.size, dtype=bool)
            continue
        order = viol[np.argsort(-f_all[viol])]
        add = _separated(obj, order, min_sep=2.0, cap=32)
        S, w, seeded = _admit(obj, S, w, add)
    masses = np.zeros(n)
    masses[S] = w
    max_violation = float(np.max(f_all) - lam)
    if not converged:
        warnings.warn(
            f"solve_capacity stopped at the round cap ({max_outer} rounds) unconverged: largest "
            f"violation {max_violation:.3g} nats (DD-S1)", UserWarning, stacklevel=2)
    return CapacitySolution(masses=masses, value=lam, f_all=f_all, n_outer=outer + 1,
                            support_residual=final_resid, converged=converged, max_violation=max_violation)

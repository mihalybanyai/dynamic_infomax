"""Does a prior built for the number of towers watched differ from Jeffreys, over hidden masses?

K blocks of hidden mass, no block more than R times another; N towers with known overhangs, seen
with position noise sigma. The learner sees whether each stands, or how it falls (the lowest
failing interface and its side). p* is solved by Blahut-Arimoto on a candidate set: all vertices
of the mass range, 700 random states on its faces and 500 interior ones. The uniform (over log
masses) is a cloud of 4000 other states, and Jeffreys the same cloud reweighted by sqrt(det g).
The solver works on one shared, importance-weighted sample of datasets. Everything reported is
estimated afresh, with datasets drawn from the nature or state in question; the uniform nature's
states are fresh draws that no prior holds.

Designs: "shuffled" puts the K blocks in random order in every tower; "fixed" stacks them always
in the same order on a base of known mass.

Run from the repo root: uv run python notes/block-towers/priors_masses.py
"""
import itertools
import time

import numpy as np
from geometry import basis, describe, make_towers, metric, stand_fall, stand_rate
from tower_chain import tower_probs

np.seterr(divide="raise", invalid="raise", over="raise")
SEED = 20261214
S = 30_000                                           # datasets in the solver's shared sample
N_EVAL = 10_000                                      # datasets per direct estimate
N_MAX = 100
CLOUD, FRESH = 4000, 1000


def candidates(K, L, n_face, n_int, rng):
    vert = np.array([v for v in itertools.product([0.0, L], repeat=K) if 0 < sum(v) < K * L])
    out = [vert]
    th = rng.uniform(0, L, (n_face, K))              # faces: some blocks lightest, some heaviest
    state = rng.integers(0, 3, (n_face, K))
    lo, hi = rng.integers(K, size=n_face), rng.integers(1, K, size=n_face)
    state[np.arange(n_face), lo] = 0
    state[np.arange(n_face), (lo + hi) % K] = 1
    out.append(np.where(state == 0, 0.0, np.where(state == 1, L, th)))
    out.append(uniform(K, L, n_int, rng))
    return np.concatenate(out), len(vert)


def uniform(K, L, G, rng):
    th = rng.uniform(0, L, (G, K))
    th[np.arange(G), rng.integers(K, size=G)] = 0.0
    return th


def probs(theta, orders, c, sigma, fixed, full):
    if fixed:                                        # a base of known mass under the K blocks
        theta = np.concatenate([np.zeros((len(theta), 1)), theta], axis=1)
    P = tower_probs(theta, orders, c, sigma)
    return np.clip(P if full else stand_fall(P), 1e-12, None)   # quadrature error can give p <= 0


def tower_metric(theta, *design, h=0.02):
    Q = basis(theta.shape[1])
    P0 = probs(theta, *design)
    dP = np.array([(probs(theta + h * q, *design) - probs(theta - h * q, *design)) / (2 * h)
                   for q in Q.T])
    return metric(P0, dP)                            # per state and tower


def draw(P, g, rng):
    """One dataset per entry of g: the outcome of every tower under state g."""
    cum = np.cumsum(P[g], axis=-1)
    return np.minimum((rng.random(cum.shape[:2] + (1,)) * cum[..., -1:] > cum).sum(-1), P.shape[-1] - 1)


def loglik(logP, X):
    """log p(X | theta) for every dataset and state, S x G."""
    out = np.zeros((len(X), len(logP)))
    for t in range(X.shape[1]):
        out += logP[:, t, :].T[X[:, t]]
    return out


def logmix(ll, pi):
    i = pi > 0
    top = ll[:, i].max(1, keepdims=True)
    return top[:, 0] + np.log(np.exp(np.maximum(ll[:, i] - top, -600)) @ pi[i])


def solve(P, logP, idx, rng, rounds=3000, tol=0.01):
    """p* on the states idx, from one shared, importance-weighted sample of datasets."""
    P, logP = P[idx], logP[idx]
    ll = loglik(logP, draw(P, rng.integers(len(idx), size=S), rng))
    lq = logmix(ll, np.full(len(idx), 1 / len(idx)))
    ll -= lq[:, None]
    rho = np.exp(np.maximum(ll, -600))
    w = rho / rho.sum(0)
    own = np.einsum("sg,sg->g", w, np.maximum(ll, -600))
    pi = np.full(len(idx), 1 / len(idx))
    for _ in range(rounds):
        D = own - w.T @ np.log(rho @ pi)
        if D.max() - pi @ D < tol:
            break
        pi = pi * np.exp(1.5 * (D - D.max()))        # an accelerated Blahut-Arimoto step
        pi /= pi.sum()
    return pi, D.max() - pi @ D


def loss(P, logP, states, own, priors, rng, n=N_EVAL):
    """Direct Monte Carlo over a nature: its states (equally likely, or weighted) and its Bayes
    mixture `own`. Returns its information and what each prior loses to it."""
    idx, wt = states
    g = rng.choice(idx, size=n, p=wt)
    ll = loglik(logP, draw(P, g, rng))
    m = logmix(ll, own)
    d = {k: m - logmix(ll, v) for k, v in priors.items()}
    return np.mean(ll[np.arange(n), g] - m), {k: (v.mean(), v.std() / np.sqrt(n)) for k, v in d.items()}


def worst(P, logP, pi, G, rng, n=1000, keep=10):
    """Largest D(p_theta || m_pi) over the first G states: screened, then sampled directly."""
    g = np.repeat(np.arange(G), 10)
    best = np.zeros(G)
    for lo in range(0, len(g), 5000):
        b = g[lo:lo + 5000]
        ll = loglik(logP, draw(P, b, rng))
        np.add.at(best, b, (ll[np.arange(len(b)), b] - logmix(ll, pi)) / 10)
    top = np.argsort(best)[-keep:]
    out = []
    for i in top:
        ll = loglik(logP, draw(P, np.full(n, i), rng))
        out.append(np.mean(ll[:, i] - logmix(ll, pi)))
    return max(out), top[int(np.argmax(out))]


def cell(K, R, sigma, design, report, rng):
    fixed, full, L = design == "fixed", report == "how it falls", np.log(R)
    grid = np.linspace(0.1, 1.0, 91)
    n = K + fixed
    a = grid[np.argmin([abs(stand_rate(n, x, rng, 8000) - 0.5) for x in grid])]
    orders, c = make_towers(n, a, N_MAX, rng)
    if fixed:
        orders = np.tile(np.arange(n), (N_MAX, 1))
    spec = (orders, c, sigma, fixed, full)
    cand, n_vert = candidates(K, L, 700, 500, rng)
    cloud = uniform(K, L, CLOUD, rng)
    g = tower_metric(cloud, *spec)
    P_all = probs(np.concatenate([cand, cloud, uniform(K, L, FRESH, rng)]), *spec)
    G, n_c = len(P_all), len(cand)
    i_cloud, i_fresh = np.arange(n_c, n_c + CLOUD), np.arange(n_c + CLOUD, G)
    w, half = describe(g.mean(1))
    X = cloud - cloud.mean(1, keepdims=True)
    coef = np.linalg.lstsq(np.c_[X, np.ones(CLOUD)], half)[0]
    fit = 1 - np.var(half - np.c_[X, np.ones(CLOUD)] @ coef) / np.var(half)
    print(f"\nK={K}, masses within {R}x, sigma={sigma}, {design} order, learner sees: {report} (overhangs +-{a:.2f})"
          f"\n  eigenvalues per tower " + " ".join(f"{x:.2g}" for x in np.median(w, 0))
          + f"; log sqrt det sd {half.std():.2f}, 5-95% {np.subtract(*np.quantile(half, [.95, .05])):.2f}"
          f"\n  its slope on each block's log mass, bottom to top: " + " ".join(f"{x:+.2f}" for x in coef[:K])
          + f" (linear fit explains {fit:.2f})")
    for N in (30, 100):
        P, logP = P_all[:, :N], np.log(P_all[:, :N])
        half = describe(g[:, :N].sum(1))[1]
        prior = {k: np.zeros(G) for k in ("p*", "Jeffreys", "uniform")}
        prior["p*"][:n_c], gap = solve(P, logP, np.arange(n_c), rng)
        wt = np.exp(half - half.max())
        prior["Jeffreys"][i_cloud] = wt / wt.sum()
        prior["uniform"][i_cloud] = 1 / CLOUD
        two = np.zeros(G)                            # nature: every block heavy or light
        two[:n_vert] = 1 / n_vert
        info = {"p*": loss(P, logP, (np.arange(G), prior["p*"]), prior["p*"], {}, rng)[0],
                "Jeffreys": loss(P, logP, (np.arange(G), prior["Jeffreys"]), prior["Jeffreys"], {}, rng)[0]}
        info["uniform"], smooth = loss(P, logP, (i_fresh, None), prior["uniform"], prior, rng)
        heavy = loss(P, logP, (np.arange(n_vert), None), two, prior, rng)[1]
        C = info["p*"]
        print(f"  N={N}: C = {C:.2f} nats (solver gap {gap:.3f})")
        for k in prior:
            w_val, at = worst(P, logP, prior[k], n_c, rng)
            kind = "vertex" if at < n_vert else "face" if at < n_vert + 700 else "interior"
            print(f"      {k:<9} information {info[k]:.2f}; worst state {w_val - C:+.2f} over C ({kind}); loses to uniform "
                  f"nature {smooth[k][0]:.2f}+-{smooth[k][1]:.2f}, to heavy/light {heavy[k][0]:.2f}+-{heavy[k][1]:.2f}")


def main():
    t0 = time.time()
    for i, spec in enumerate([
            (6, 10, 0.2, "shuffled", "stands or falls"), (6, 10, 0.2, "shuffled", "how it falls"),
            (6, 10, 0.2, "fixed", "how it falls"), (6, 100, 0.2, "shuffled", "how it falls"),
            (6, 100, 0.2, "fixed", "how it falls")]):
        cell(*spec, np.random.default_rng([SEED, i]))
        print(f"  [{time.time() - t0:.0f} s]", flush=True)


if __name__ == "__main__":
    main()

"""Is there a co-volume gradient in the static tower? Steps 1 and 2 of notes/block-towers.md §6.

Step 1: log sqrt(det g) across towers, g the Fisher metric of one outcome over the positions.
Step 2: the same over hidden masses, learned from many towers. K blocks of unknown mass appear
in every tower, in random order and with random overhangs; the learner sees the tower (with
position noise sigma) and how it turns out. Only mass ratios matter, so D = K - 1. The box is
"no block more than ten times another". g is per tower, averaged over the ensemble, so the
metric at budget N (towers watched) is N g.

Run from the repo root: uv run python notes/block-towers/geometry.py
"""
import numpy as np
from tower_chain import centre_probs, tower_probs

np.seterr(divide="raise", invalid="raise", over="raise")
SEED = 20261214
L = np.log(10)                                       # range of log masses
RARE = 1e-9                                          # outcomes rarer than this are dropped
A = {3: 0.75, 4: 0.55, 6: 0.36, 10: 0.22}            # overhangs uniform in +-A, reset below


def basis(K):
    """Orthonormal basis of the directions that change ratios (or relative positions)."""
    return np.linalg.svd(np.ones((1, K)) / np.sqrt(K))[2][1:].T


def metric(P0, dP):
    """Sum over outcomes of grad p grad p' / p; dP has the parameter on axis 0."""
    p = np.where(P0 > RARE, P0, 1.0)
    dq = np.where(P0 > RARE, dP, 0.0)
    return np.einsum("i...o,j...o,...o->...ij", dq, dq, 1.0 / p)


def stand_fall(P):
    return np.stack([P[..., 0], P[..., 1:].sum(-1)], axis=-1)


def make_towers(K, a, T, rng):
    d = rng.uniform(-a, a, (T, K - 1))
    c = np.concatenate([np.zeros((T, 1)), np.cumsum(d, axis=1)], axis=1)
    return np.array([rng.permutation(K) for _ in range(T)]), c


def stand_rate(K, a, rng, T=40000):
    """Share of noiseless equal-mass towers that stand."""
    _, c = make_towers(K, a, T, rng)
    com = np.cumsum(c[:, ::-1], axis=1)[:, ::-1] / np.arange(K, 0, -1)
    return np.mean(np.all(np.abs(com[:, 1:] - c[:, :-1]) <= 0.5, axis=1))


def uniform_masses(K, G, rng):
    """Log masses uniform over the ratios with max/min <= e^L, centred."""
    th = rng.uniform(0, L, (G, K))
    th[np.arange(G), rng.integers(K, size=G)] = 0.0
    return th - th.mean(1, keepdims=True)


def mass_metric(theta, orders, c, sigma, h=0.02):
    K = theta.shape[1]
    Q = basis(K)
    P0 = tower_probs(theta, orders, c, sigma)
    dP = np.array([(tower_probs(theta + h * q, orders, c, sigma)
                    - tower_probs(theta - h * q, orders, c, sigma)) / (2 * h) for q in Q.T])
    full = metric(P0, dP).mean(1)
    two = metric(stand_fall(P0), stand_fall(dP)).mean(1)
    return full, two


def describe(g):
    w = np.linalg.eigvalsh(g)[:, ::-1]
    half = 0.5 * np.log(w).sum(1)
    return w, half


def step1():
    print("STEP 1: positions, one outcome, ten equal blocks (the 60 towers of static_tower_fisher.py)")
    rng = np.random.default_rng(20261110)
    n = 10
    for a in [0.15, 0.2, 0.25, 0.3, 0.35]:
        rng.uniform(-a, a, size=(20000, n - 1))      # advance the generator as that script does
    d = rng.uniform(-0.25, 0.25, size=(60, n - 1))
    c = np.concatenate([np.zeros((60, 1)), np.cumsum(d, axis=1)], axis=1)
    r = np.arange(n - 1, 0, -1) / np.arange(n, 1, -1)
    Q = basis(n)
    for sigma in (0.1, 0.2, 0.4):
        h = 0.02 * sigma
        P0 = centre_probs(c, r, sigma)
        dP = np.array([(centre_probs(c + h * q, r, sigma) - centre_probs(c - h * q, r, sigma)) / (2 * h)
                       for q in Q.T])
        w, half = describe(metric(P0, dP))
        print(f"  sigma {sigma}: median eigenvalues " + " ".join(f"{x:.2g}" for x in np.median(w, 0)))
        print(f"    log sqrt(det g) over towers: sd {half.std():.2f}, 5-95% range "
              f"{np.subtract(*np.quantile(half, [.95, .05])):.2f} nats; correlation with P(fall) "
              f"{np.corrcoef(half, 1 - P0[:, 0])[0, 1]:+.2f}")


def step2():
    print("\nSTEP 2: hidden masses, learned from towers. Eigenvalues per tower, over log masses")
    rng = np.random.default_rng(SEED)
    for K, G, T in [(3, 300, 400), (4, 300, 400), (6, 200, 300), (10, 80, 200)]:
        grid = np.linspace(0.1, 1.0, 91)
        rates = np.array([stand_rate(K, a, rng, 8000) for a in grid])
        a = grid[np.argmin(np.abs(rates - 0.5))]     # half of the equal-mass towers stand
        orders, c = make_towers(K, a, T, rng)
        th = uniform_masses(K, G, rng)
        print(f"\nK = {K} blocks (D = {K - 1}), overhangs +-{a:.2f}, {T} towers, {G} mass vectors")
        for sigma in (0.05, 0.1, 0.2):
            for name, g in zip(("full outcome", "stands/falls"), mass_metric(th, orders, c, sigma)):
                w, half = describe(g)
                med = np.median(w, 0)
                need = 1 / (L**2 * med)               # towers for one Fisher length across the box
                print(f"  sigma {sigma:<4} {name:<12} eigenvalues " + " ".join(f"{x:.2g}" for x in med)
                      + f" | span {np.median(np.log10(w[:, 0] / w[:, -1])):.1f} decades"
                      + f" | towers to resolve first/last {need[0]:.0f}/{need[-1]:.0f}"
                      + f" | log sqrt det: sd {half.std():.2f}, 5-95% {np.subtract(*np.quantile(half, [.95, .05])):.2f}")


if __name__ == "__main__":
    step1()
    step2()

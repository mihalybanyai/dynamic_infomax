"""Check tower_chain.py against direct simulation of the noisy tower.

Run from the repo root: uv run python notes/block-towers/check_engine.py
"""
import time

import numpy as np
from tower_chain import tower_probs

SEED = 20261214


def simulate(c, m, sigma, S, rng):
    """Outcome frequencies of one tower (centres c, masses m, bottom to top), from its geometry."""
    K = c.size
    x = c + sigma * rng.standard_normal((S, K))
    com = np.cumsum((x * m)[:, ::-1], axis=1)[:, ::-1] / np.cumsum(m[::-1])[::-1]
    v = com[:, 1:] - x[:, :-1]
    out = np.zeros(S, int)
    for k in range(K - 1, 0, -1):
        out = np.where(v[:, k - 1] < -0.5, 2 * k - 1, np.where(v[:, k - 1] > 0.5, 2 * k, out))
    return np.bincount(out, minlength=2 * K - 1) / S


def main():
    rng = np.random.default_rng(SEED)
    S, z_all = 2_000_000, []
    for K, a in [(3, 0.5), (4, 0.45), (10, 0.25)]:
        for sigma in (0.05, 0.1, 0.2):
            c = np.concatenate([[0.0], np.cumsum(rng.uniform(-a, a, K - 1))])
            logm = rng.uniform(0, np.log(10), K)
            P = tower_probs(logm[None], np.arange(K)[None], c[None], sigma)[0, 0]
            sim = simulate(c, np.exp(logm), sigma, S, rng)
            seen = P * S > 20                        # outcomes common enough for a normal error
            z = (P - sim)[seen] / np.sqrt(P[seen] * (1 - P[seen]) / S)
            z_all.extend(z)
            print(f"K={K} sigma={sigma}: sum-1 {P.sum() - 1:+.1e}; P(stand) {P[0]:.4f}, simulated "
                  f"{sim[0]:.4f}; largest error {np.abs(z).max():.1f} s.e. of {seen.sum()} outcomes")
    print(f"rms error over all outcomes: {np.sqrt(np.mean(np.square(z_all))):.2f} s.e. (1 expected)")
    th = rng.uniform(0, np.log(10), (400, 10))
    t0 = time.time()
    tower_probs(th, np.tile(np.arange(10), (50, 1)), np.tile(c, (50, 1)), 0.2)
    print(f"speed: {20000 / (time.time() - t0):.0f} ten-block towers per second")


if __name__ == "__main__":
    main()

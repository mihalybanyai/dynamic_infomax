"""How the packing prior's cost and precision scale with `D` (notes/cheap-priors.md, *Scaling*).

The packing prior ("pmp*"): a pool of uniform draws, each noised at `sigma_eff` and fitted
(Levenberg-Marquardt within `Theta` from the state that made the data, then a tight polish:
no seed net, no metric beyond the Jacobian); a greedy packing of the fitted states at one
noise unit; 30 Blahut-Arimoto rounds on it through the solver's kernel table.

Per family, budget and `D`: its build time by part, its size, its information `I`, and, where
`p*` exists, `C_N - I`, `D(m_p* || m_pmp*)` (`p*`'s own world) and the paired gap on the
uniform's world, each on 500 draws; `p*`'s build time is read from the build cache's label.
Exp-decay at `D = 11` has no `p*` build at the current source; its `C_N` is the eye test's
4.90 bits (CODEGEN_LOG, *Eye test status*). The pool's coverage is checked by packing its
first half as well: a pool that covers the image at the resolution gives nearly the same size.

Randomness: `SeedSequence(SEED, spawn_key=(family index, budget, D))`, split per step.

Usage: uv run python notes/cheap-priors/scaling.py [--only exp_decay:1:3,...] [--out FILE]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_cheap_priors as S  # noqa: E402  imports the runner first (threads, build cache)

import argparse  # noqa: E402
import glob  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from infomax.mixture import KernelTable  # noqa: E402
from infomax.models import build_model  # noqa: E402
from infomax.pproj import _lm, _polish  # noqa: E402
from infomax.pref import build_uniform  # noqa: E402
from infomax.priors002 import DiscretePrior  # noqa: E402
from infomax.pstar import build_pstar  # noqa: E402
from infomax.score import score_cell  # noqa: E402

SEED = 20261201
ROOT = Path(__file__).resolve().parents[2]
CN_EYE_TEST_D11 = 4.90 * math.log(2)
"""Exp-decay `D = 11`, `sigma = 0.1`: `p*`'s information from the approved eye test, in nats."""
CN_AM_D26 = 4.93 * math.log(2)
"""Exp-decay `D = 26`, `sigma = 0.1`: the optimal prior's information read off A&M's Fig. 5 by eye
at a 3.2x render of the PDF, about ±0.05 bits [read: A&M Fig. 5]; no `p*` of ours exists there."""
DIRECT_UNIFORM_FROM = 12
"""From this `D` the pool's uniform draws are sorted uniform draws in the ordered cube, drawn
directly: `build_uniform` would build a sampled prior first. Below it they are `p_U`'s own draws,
the same distribution."""

# (family, budget multiple, D, pool size, with p*): p* only where the cache holds it or it is cheap
GRID = (
    [("exp_decay", 1, D, 8000, True) for D in (1, 2, 3, 4, 5, 6, 7)] + [("exp_decay", 1, 11, 8000, False)]
    + [("exp_decay", 1, 26, 8000, False)]
    + [("hypercone", 1, D, 8000, True) for D in (1, 2, 3, 4, 6)] + [("hypercone", 1, 8, 8000, False)]
    + [("exp_decay", 10, D, 32000, True) for D in (2, 3, 4)] + [("exp_decay", 10, 5, 32000, False)]
    + [("hypercone", 10, D, 32000, True) for D in (2, 3, 4)]
)


GRID_FACE = (
    [("exp_decay", 1, D, 8000, D <= 7) for D in (1, 2, 3, 4, 5, 6, 7, 11, 26)]
    + [("exp_decay", 10, D, 32000, True) for D in (2, 3, 4)]
)
"""The face-seeded pool's cases: exp-decay, where the uniform pool's shortfall grows with `D`."""


def face_draws(model, n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """`n` states of exp-decay's ordered cube lying exactly on its faces, and each one's number
    of distinct values. Per state: a number of free levels uniform in `0..D`, uniform in `[0, 1]`;
    the level 0 (fast rates gone) and the level 1 (rates at zero) each joined with probability
    one half; at least one level, at most `D`; the `D` ordered coordinates shared among the
    levels by a uniform composition (contiguous blocks, each at least one coordinate)."""
    D = model.D
    out = np.empty((n, D))
    levels_n = np.empty(n, dtype=int)
    for i in range(n):
        free = list(np.sort(rng.uniform(size=rng.integers(0, D + 1))))
        lv = ([0.0] if rng.random() < 0.5 else []) + free + ([1.0] if rng.random() < 0.5 else [])
        if not lv:
            lv = [float(rng.uniform())]
        while len(lv) > D:
            lv.pop(int(rng.integers(len(lv))))
        L = len(lv)
        cuts = np.sort(rng.choice(np.arange(1, D), size=L - 1, replace=False)) if L > 1 else np.array([], dtype=int)
        sizes = np.diff(np.concatenate([[0], cuts, [D]]))
        out[i] = np.repeat(lv, sizes)
        levels_n[i] = L
    return out, levels_n


def pack_in_order(model, atoms: np.ndarray, delta: float, order: np.ndarray):
    """The greedy packing of `scores_cheap_priors.packing`, visiting the states in `order`."""
    Y = model.y(atoms) / model.sigma_eff
    kept = []
    Yk = np.empty((0, Y.shape[1]))
    for i in order:
        if Yk.shape[0] == 0 or np.min(np.sum((Yk - Y[i]) ** 2, axis=1)) >= delta**2:
            kept.append(i)
            Yk = np.vstack([Yk, Y[i]])
    return DiscretePrior("pack1", atoms[kept], np.full(len(kept), 1.0 / len(kept))), np.asarray(kept)


def model_for(family: str, D: int, budget: int):
    base = (build_model("exp_decay", D, m=26, sigma=0.1, N=1) if family == "exp_decay"
            else build_model("hypercone", D, m=26, sigma=1.0, N=1, W=50.0))
    return base.at_budget(budget)


def fit_from(model, x, th0):
    """The maximum-likelihood state for each row of `x` within `Theta`, from `th0`."""
    th, _ = _lm(model, x, th0)
    best = _polish(model, x, th)
    lo, hi = np.asarray(model.box.low, float), np.asarray(model.box.high, float)
    eps = 1e-12 * (hi - lo)
    best = np.where(best - lo < eps, lo, np.where(hi - best < eps, hi, best))
    return np.sort(best, axis=-1) if model.box.ordered else best


def pstar_method(family: str, D: int) -> str:
    """The method the cached builds used: the atomic path in exp-decay beyond `D = 4`."""
    return "atomic" if family == "exp_decay" and D >= 5 else "auto"


def pstar_seconds(model, method: str) -> float | None:
    """`p*`'s build time from the build cache's label at the current source, if any."""
    from infomax.buildcache import source_hash

    src = source_hash()
    pat = f"(('{model.family}', {model.D}, 26, {float(model.W)!r}, 1.0, 1.0, 1.0,"
    tail = f"({round(float(model.sigma_eff), 14)!r},), 0.5, '{method}', False"
    best = None
    for f in glob.glob(str(ROOT / ".cache" / "builds" / "pstar-*.json")):
        lab = json.loads(Path(f).read_text())
        if lab.get("src_hash") == src and pat in lab["key"] and tail in lab["key"]:
            best = lab["seconds"] if best is None else min(best, lab["seconds"])
    return best


def build_pmp(family, budget, D, pool_n, *, half_pool_check=True, pool_kind="uniform"):
    """The packing prior for one case, with its stats: the pool from the case's first stream,
    the packing from its second, the half-pool packing from its third, so every caller gets the
    same prior for the same case. Returns the model, the prior, the stats, the stream source for
    the rest of the case, the uniform prior (or `None` where drawn directly), and the atoms'
    predictions. `pool_kind="face"` (exp-decay): half the pool is the uniform draws, noised and
    fitted, and half is `face_draws` from the case's seventh stream, kept as drawn; the packing
    visits the face states first, fewest distinct values first and in random order within a
    count, then the fitted ones in random order."""
    from infomax.priors002 import CloudPrior

    model = model_for(family, D, budget)
    fam_i = 0 if family == "exp_decay" else 1
    streams = iter(np.random.SeedSequence(SEED, spawn_key=(fam_i, budget, D)).spawn(8))
    rng = lambda: np.random.default_rng(next(streams))  # noqa: E731
    out = {"family": family, "budget": budget, "D": D, "sigma_eff": float(model.sigma_eff), "pool": pool_n}
    p_U = build_uniform(model) if D < DIRECT_UNIFORM_FROM else None
    out["pool_kind"] = pool_kind
    n_fit = pool_n if pool_kind == "uniform" else pool_n // 2
    t = time.perf_counter()
    r = rng()
    th0 = p_U.sample(n_fit, r) if p_U is not None else S.uniform_draws(model, n_fit, r)
    x = model.y(th0) + model.sigma_eff * r.standard_normal((n_fit, model.m_out))
    pool = fit_from(model, x, th0)
    if pool_kind == "face":
        r_face = np.random.default_rng(np.random.SeedSequence(SEED, spawn_key=(fam_i, budget, D)).spawn(8)[6])
        faces, n_levels = face_draws(model, pool_n - n_fit, r_face)
    out["t_pool"] = time.perf_counter() - t
    t = time.perf_counter()
    r_pack = rng()
    if pool_kind == "uniform":
        pack = S.packing(model, CloudPrior("pool", pool), 1.0, r_pack, "pack1")[0]
    else:
        face_order = np.lexsort((r_pack.random(faces.shape[0]), n_levels))
        order = np.concatenate([face_order, faces.shape[0] + r_pack.permutation(pool.shape[0])])
        fitted = pool
        pool = np.concatenate([faces, fitted])
        pack, kept = pack_in_order(model, pool, 1.0, order)
        out["K_from_faces"] = int(np.sum(kept < faces.shape[0]))
    out["t_pack"] = time.perf_counter() - t
    out["K"] = int(pack.atoms.shape[0])
    r_half = rng()
    if half_pool_check and pool_kind == "uniform":
        half = S.packing(model, CloudPrior("half", pool[: pool_n // 2]), 1.0, r_half, "half")[0]
        out["K_half_pool"] = int(half.atoms.shape[0])
    elif half_pool_check:
        nf, nu = faces.shape[0] // 2, fitted.shape[0] // 2
        order_h = np.concatenate([np.lexsort((r_half.random(nf), n_levels[:nf])), nf + r_half.permutation(nu)])
        out["K_half_pool"] = int(pack_in_order(model, np.concatenate([faces[:nf], fitted[:nu]]), 1.0, order_h)[0].atoms.shape[0])
    t = time.perf_counter()
    Y = model.y(pack.atoms)
    table = KernelTable(Y, Y, model.sigma_eff)
    logw = np.log(pack.weights)
    for _ in range(30):
        f = table.f(logw)
        if not np.all(np.isfinite(f)):
            raise FloatingPointError(f"{family} D={D}: a non-finite divergence")
        logw = logw + f - np.logaddexp.reduce(logw + f)
    w = np.exp(logw)
    out["t_ba"] = time.perf_counter() - t
    out["I"] = float(w @ table.f(logw))
    out["t_pmp_total"] = out["t_pool"] + out["t_pack"] + out["t_ba"]
    return model, DiscretePrior("pmp*", pack.atoms, w), out, rng, p_U, Y


def run_one(family, budget, D, pool_n, with_pstar, pool_kind="uniform") -> dict:
    model, pmp, out, rng, p_U, Y = build_pmp(family, budget, D, pool_n, pool_kind=pool_kind)
    if family == "exp_decay" and D == 11:
        out["C_N"] = CN_EYE_TEST_D11
        out["C_N_source"] = "eye test (CODEGEN_LOG)"
    if family == "exp_decay" and D == 26:
        out["C_N"] = CN_AM_D26
        out["C_N_source"] = "A&M Fig. 5, read by eye"
    method = pstar_method(family, D)
    cached = pstar_seconds(model, method)
    if with_pstar and cached is None and not (family == "exp_decay" and budget == 1 and D == 6):
        print(f"  {family} {budget}N D={D}: no cached p*, and not the one build allowed; skipped", flush=True)
        with_pstar = False
    if with_pstar:
        t = time.perf_counter()
        res = build_pstar(model, method=method)
        out["t_pstar_here"] = time.perf_counter() - t
        out["t_pstar_cache"] = cached if cached is not None else out["t_pstar_here"]
        out["C_N"] = float(res.capacity)
        out["C_N_source"] = "p* build"
        out["pstar_atoms"] = int(np.sum(res.prior.weights > 0))
        out["pstar_converged"] = bool(res.converged)
        ps = res.prior
        keep = ps.weights > 0
        d, _ = cKDTree(Y / model.sigma_eff).query(model.y(ps.atoms[keep]) / model.sigma_eff)
        ww = ps.weights[keep] / ps.weights[keep].sum()
        o = np.argsort(d)
        out["support_distance_p90"] = float(d[o][np.searchsorted(np.cumsum(ww[o]), 0.9)])
        for label, nature in (("pstar_world", ("own", ps)), ("uniform_world", ("own", p_U))):
            sc = score_cell(model, {"p*": ps, "pmp*": pmp}, nature, S_q=500, rng=rng(), scores=("R",), split=False)
            dd = sc.draws_R["pmp*"] - sc.draws_R["p*"]
            out[f"gap_{label}"] = [float(dd.mean()), float(dd.std(ddof=1) / math.sqrt(dd.size))]
    if "C_N" in out:
        out["C_N_minus_I"] = out["C_N"] - out["I"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="comma-separated family:budget:D")
    ap.add_argument("--out", default="")
    ap.add_argument("--pool", default="uniform", choices=("uniform", "face"))
    args = ap.parse_args()
    args.out = args.out or str(Path(__file__).with_name("results_scaling.json" if args.pool == "uniform"
                                                         else "results_scaling_face.json"))
    want = {tuple(v.split(":")) for v in args.only.split(",") if v}
    path = Path(args.out)
    results = json.loads(path.read_text()) if path.exists() else []
    done = {(r["family"], r["budget"], r["D"]) for r in results}
    for fam, budget, D, n, wp in (GRID if args.pool == "uniform" else GRID_FACE):
        if want and (fam, str(budget), str(D)) not in want:
            continue
        if (fam, budget, D) in done:
            continue
        t = time.perf_counter()
        res = run_one(fam, budget, D, n, wp, args.pool)
        res["seconds"] = time.perf_counter() - t
        results.append(res)
        path.write_text(json.dumps(results, indent=1))
        print(f"{fam} {budget}N D={D}: K={res['K']} (half pool {res['K_half_pool']}), pmp* {res['t_pmp_total']:.1f} s "
              f"(pool {res['t_pool']:.1f}, BA {res['t_ba']:.1f}); I {res['I']:.3f}"
              + (f", C_N - I {res['C_N_minus_I']:+.3f}" if "C_N_minus_I" in res else "")
              + (f"; p* {res['t_pstar_cache']:.0f} s" if res.get("t_pstar_cache") else "")
              + (f"; gaps p*-world {res['gap_pstar_world'][0]:+.3f}, U-world {res['gap_uniform_world'][0]:+.3f}"
                 if "gap_pstar_world" in res else ""), flush=True)


if __name__ == "__main__":
    main()

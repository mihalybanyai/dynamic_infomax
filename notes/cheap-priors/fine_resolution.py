"""The cheap priors at ten times the budget (notes/cheap-priors.md): exp-decay `D = 3, 4` at
`sigma/sqrt(10 N)`, where `p*`'s build took 1.7 h and stopped at the round cap (spec 002's
`p*_{10N}`, read here from the build cache as this budget's own `p*`).

Per `D`: the cell's cast at that budget (`p*`, Jeffreys, the uniform, the log-normal), `p_proj`
built afresh, and the candidates: `projU` (a pool of `POOL` uniform draws, noised and fitted),
`pack1` (its greedy packing at one noise unit), `pack1+BA30` (30 Blahut-Arimoto rounds on that
packing, through the solver's kernel table) and `one_U` (one importance round of `p_proj`'s
sampler from the uniform). Rows: the own worlds of the four cast priors and few rates, 500
draws each; every candidate scored on the same draws. Also: the information of `pack1+BA30`
against `p*`'s `C_N`, and how far `p*`'s atoms lie from the packing's, in noise units.

Randomness: `SeedSequence(SEED, spawn_key=(D,))`, split once per step in a fixed order.

Usage: uv run python notes/cheap-priors/fine_resolution.py [--D 3,4] [--out FILE]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_cheap_priors as S  # noqa: E402  imports the runner first (threads, build cache)

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
from scipy.special import logsumexp  # noqa: E402

from infomax.jeffreys import build_jeffreys  # noqa: E402
from infomax.mixture import KernelTable  # noqa: E402
from infomax.plognormal import build_pln  # noqa: E402
from infomax.pproj import build_pproj, mle_project  # noqa: E402
from infomax.pref import build_uniform  # noqa: E402
from infomax.priors002 import CloudPrior, DiscretePrior  # noqa: E402
from infomax.pstar import build_pstar  # noqa: E402
from infomax.qfamily import cell_rows  # noqa: E402
from infomax.score import score_cell  # noqa: E402

SEED = 20261130
POOL = 32000
BUDGET = 10


def pool_from(model, source, n, rng):
    th0 = source.sample(n, rng)
    x = model.y(th0) + model.sigma_eff * rng.standard_normal((n, model.m_out))
    return CloudPrior("projU", mle_project(model, x, tight=True))


def ba_table(model, prior, rounds):
    """Blahut-Arimoto on a fixed support through the solver's kernel table; returns the prior
    and its information (`sum w f`, nats) after the last round."""
    Y = model.y(prior.atoms)
    table = KernelTable(Y, Y, model.sigma_eff)
    logw = np.log(prior.weights)
    for _ in range(rounds):
        f = table.f(logw)
        if not np.all(np.isfinite(f)):
            raise FloatingPointError(f"a non-finite divergence in round {_}")
        logw = logw + f - logsumexp(logw + f)
    w = np.exp(logw)
    return DiscretePrior(prior.name + f"+BA{rounds}", prior.atoms, w), float(w @ table.f(logw))


def support_distance(model, pstar, pack):
    """For `p*`'s atoms, the distance in noise units from each to the nearest packing atom:
    the weighted median and 90th percentile."""
    keep = pstar.weights > 0
    d, _ = cKDTree(model.y(pack.atoms) / model.sigma_eff).query(model.y(pstar.atoms[keep]) / model.sigma_eff)
    w = pstar.weights[keep] / pstar.weights[keep].sum()
    o = np.argsort(d)
    cw = np.cumsum(w[o])
    return float(d[o][np.searchsorted(cw, 0.5)]), float(d[o][np.searchsorted(cw, 0.9)])


def run_D(D: int) -> dict:
    base, _ = S.C._models(S.R.Cell("exp_decay", "base", D))
    model = base.at_budget(BUDGET)
    streams = iter(np.random.SeedSequence(SEED, spawn_key=(D,)).spawn(16))
    rng = lambda: np.random.default_rng(next(streams))  # noqa: E731
    info: dict = {}

    def timed(name, fn):
        t = time.perf_counter()
        out = fn()
        info[name] = {"seconds": time.perf_counter() - t}
        print(f"  D={D} {name}: {info[name]['seconds']:.1f} s", flush=True)
        return out

    ps = timed("p*", lambda: build_pstar(model))
    cast = {"p*": ps.prior, "p_J": timed("p_J", lambda: build_jeffreys(model)),
            "p_U": timed("p_U", lambda: build_uniform(model)), "p_LN": timed("p_LN", lambda: build_pln(model))}
    pp = timed("p_proj", lambda: build_pproj(model, rng()))
    pool = timed("projU", lambda: pool_from(model, cast["p_U"], POOL, rng()))
    pack = timed("pack1", lambda: S.packing(model, pool, 1.0, rng(), "pack1")[0])
    (packba, I_pack) = timed("pack1+BA30", lambda: ba_table(model, pack, 30))
    one = timed("one_U", lambda: S.one_round(model, cast["p_U"], rng(), "one_U")[0])
    info["pack1"]["atoms"] = int(pack.atoms.shape[0])
    info["pack1+BA30"]["information"] = I_pack
    info["p*"].update(capacity=float(ps.capacity), atoms=int(np.sum(ps.prior.weights > 0)), converged=bool(ps.converged))
    info["support_distance_noise_units"] = support_distance(model, ps.prior, pack)
    priors = {**cast, "p_proj": pp, "projU": pool, "pack1": pack, "pack1+BA30": packba, "one_U": one}
    rows = cell_rows(model, cast)
    out_rows = []
    for row in rows:
        t = time.perf_counter()
        sc = score_cell(model, priors, row, S_q=500, rng=rng(), scores=("R",), split=False)
        nature = next(n for n, p in cast.items() if p is row[1]) if row[0] == "own" else f"{row[0]}:{row[1]}"
        b = sc.draws_R["p*"]
        out_rows.append({"nature": nature,
                         "mismatch": {p: [sc.mismatch_R[p], sc.mismatch_R_mcse[p]] for p in priors},
                         "gap_pstar": {p: [float(np.mean(d - b)), float(np.std(d - b, ddof=1) / np.sqrt(d.size))]
                                       for p, d in sc.draws_R.items()}})
        print(f"  D={D} row {nature}: {time.perf_counter() - t:.0f} s", flush=True)
    return {"cell": f"exp_decay/base/D{D} at budget {BUDGET}N", "C_N": float(ps.capacity), "rows": out_rows,
            "builds": {n: info.get(n, {}) for n in priors}, "support_distance_noise_units": info["support_distance_noise_units"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--D", default="3,4")
    ap.add_argument("--out", default=str(Path(__file__).with_name("results_fine.json")))
    args = ap.parse_args()
    results = []
    for D in (int(v) for v in args.D.split(",")):
        t = time.perf_counter()
        results.append(run_D(D))
        results[-1]["seconds"] = time.perf_counter() - t
        print(f"D={D}: {results[-1]['seconds']:.0f} s", flush=True)
        Path(args.out).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()

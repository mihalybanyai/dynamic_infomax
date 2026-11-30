"""The assumed-budget sweep with the packing prior (notes/cheap-priors.md; spec 002's question of
why `p*` built for ten times the budget beats `p*`).

For each of tier 1's cells at `D >= 2` other than the twins (which replicate their base cells on
`R_N`), the packing prior `pmp*_M` is built for assumed budgets `M = f * N`,
`f in FACTORS`, and scored at the true budget `N` on every row of tier 1, on tier 1's own draws:
the tier-1 cast is rebuilt by the runner's code and its `R_N` must equal `output/tier1`'s, bit for
bit (asserted). At `M = N/10, N, 10N` the real `p*_M` are in the cast, a check on `pmp*_M`.

`pmp*_M`: a pool (exp-decay: half uniform draws noised and fitted, half drawn on `Theta`'s faces;
the cones: uniform draws noised and fitted), a greedy packing at one noise unit at `M` (faces
first in exp-decay), 30 Blahut-Arimoto rounds at `M`. The packing runs in batches against a k-d
tree of the states kept so far, which keeps the same states as the one-at-a-time greedy.

Randomness: `SeedSequence(SEED, spawn_key=(cell index, factor index))`, split per step.
Output: one JSON per cell under `budget_sweep/`, written when the cell finishes.

Usage: uv run python notes/cheap-priors/budget_sweep.py [--cells NAME,...] [--factors 0.1,1,10]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scaling as SC  # noqa: E402  imports the runner first (threads, build cache)

import argparse  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from infomax.mixture import KernelTable  # noqa: E402
from infomax.priors002 import DiscretePrior  # noqa: E402
from infomax.qfamily import cell_rows  # noqa: E402
from infomax.score import score_cell  # noqa: E402

R, C, S = SC.S.R, SC.S.C, SC.S
SEED = 20261202
FACTORS = (0.1, 0.3, 1.0, 3.0, 10.0, 30.0)
POOL = {0.1: 8000, 0.3: 8000, 1.0: 8000, 3.0: 16000, 10.0: 32000, 30.0: 96000}
"""Pool size per factor: the net grows roughly in proportion to the budget (scaling study), and
the pool must cover it; the half-pool check reports how well it does."""
OUT = Path(__file__).with_name("budget_sweep")
EXP = Path(__file__).resolve().parents[2] / "experiments" / "002-foreign-q-prediction"


def sweep_cells() -> list:
    return [c for c in R.tier_cells(1) if "/twin/" not in c.name and c.D >= 2]


def pack_fast(Y: np.ndarray, order: np.ndarray, batch: int = 2048) -> np.ndarray:
    """Indices kept by the greedy packing that visits `Y`'s rows (in noise units) in `order` and
    keeps a row at least 1 from every kept row. Batched: each batch is checked against a k-d tree
    of the rows kept so far, then packed greedily within itself, which keeps exactly the rows the
    one-at-a-time greedy keeps."""
    kept: list[int] = []
    tree = None
    for start in range(0, order.size, batch):
        idx = order[start:start + batch]
        if tree is not None:
            d, _ = tree.query(Y[idx], k=1)
            idx = idx[d >= 1.0]
        local: list[int] = []
        for i in idx:
            if not local or np.min(np.sum((Y[local] - Y[i]) ** 2, axis=1)) >= 1.0:
                local.append(i)
        kept += local
        tree = cKDTree(Y[kept])
    return np.asarray(kept)


def build_pmp_M(cell, model_N, f: float, cell_i: int, f_i: int) -> tuple[DiscretePrior, dict]:
    model = model_N.at_budget(model_N.N * f)
    streams = iter(np.random.SeedSequence(SEED, spawn_key=(cell_i, f_i)).spawn(6))
    rng = lambda: np.random.default_rng(next(streams))  # noqa: E731
    n = POOL[f]
    exp_decay = model.family == "exp_decay"
    n_fit = n // 2 if exp_decay else n
    info: dict = {"factor": f, "pool": n}
    t = time.perf_counter()
    r = rng()
    from infomax.pref import build_uniform

    th0 = build_uniform(model).sample(n_fit, r)
    x = model.y(th0) + model.sigma_eff * r.standard_normal((n_fit, model.m_out))
    fitted = SC.fit_from(model, x, th0)
    if exp_decay:
        faces, n_levels = SC.face_draws(model, n - n_fit, rng())
    info["t_pool"] = time.perf_counter() - t
    t = time.perf_counter()
    r_pack = rng()
    if exp_decay:
        pool = np.concatenate([faces, fitted])
        order = np.concatenate([np.lexsort((r_pack.random(faces.shape[0]), n_levels)),
                                faces.shape[0] + r_pack.permutation(fitted.shape[0])])
    else:
        pool = fitted
        order = r_pack.permutation(pool.shape[0])
    Y = model.y(pool) / model.sigma_eff
    kept = pack_fast(Y, order)
    nf = faces.shape[0] if exp_decay else 0
    first_half = np.concatenate([np.arange(nf // 2), nf + np.arange(n_fit // 2)])  # half of each part
    half = order[np.isin(order, first_half)]
    info["K"] = int(kept.size)
    info["K_half_pool"] = int(pack_fast(Y, half).size)
    info["t_pack"] = time.perf_counter() - t
    t = time.perf_counter()
    Ya = model.y(pool[kept])
    table = KernelTable(Ya, Ya, model.sigma_eff)
    logw = np.full(kept.size, -math.log(kept.size))
    for k in range(30):
        fv = table.f(logw)
        if not np.all(np.isfinite(fv)):
            raise FloatingPointError(f"{cell.name} f={f}: a non-finite divergence in round {k}")
        logw = logw + fv - np.logaddexp.reduce(logw + fv)
    w = np.exp(logw)
    info["I_at_M"] = float(w @ table.f(logw))
    info["t_ba"] = time.perf_counter() - t
    info["t_total"] = info["t_pool"] + info["t_pack"] + info["t_ba"]
    return DiscretePrior(f"pmp*_{f:g}N", pool[kept], w), info


def run_cell(cell, cell_i: int, factors, t1rows: dict) -> dict:
    seed = R.cell_seeds(R.all_cells())[cell.name]
    cast_seed, _, rows_seed = seed.spawn(3)
    model, model_max = C._models(cell)
    t = time.perf_counter()
    cast, _ = C._cast(model, 1, {}, cast_seed)
    t_cast = time.perf_counter() - t
    pmps, builds = {}, {}
    for f_i, f in enumerate(FACTORS):
        if f not in factors:
            continue
        prior, info = build_pmp_M(cell, model, f, cell_i, f_i)
        pmps[prior.name] = prior
        builds[prior.name] = info
        print(f"  {cell.name} {prior.name}: K={info['K']} (half pool {info['K_half_pool']}), {info['t_total']:.0f} s "
              f"(pool {info['t_pool']:.0f}, BA {info['t_ba']:.0f}), I at M {info['I_at_M']:.3f}", flush=True)
    priors = {**cast, **pmps}
    rows = cell_rows(model, cast)
    row_seeds = rows_seed.spawn(len(rows))
    names = {id(p): n for n, p in cast.items()}
    out_rows = []
    t = time.perf_counter()
    for k, row in enumerate(rows):
        nested = row[0] == "nested" and model.family == "hypercone"
        sc = score_cell(model, priors, row, S_q=R.S_Q, rng=np.random.default_rng(row_seeds[k]), scores=("R",),
                        split=False, nature_model=model_max if nested else None)
        nature = names[id(row[1])] if row[0] == "own" else f"{row[0]}:{row[1]}"
        ref = t1rows[(cell.name, k)]
        assert ref["nature"] == nature, (cell.name, k, ref["nature"], nature)
        for p in cast:
            assert sc.R_mean[p] == ref["R_mean"][p], f"{cell.name} {nature} {p}: not tier 1's R_N"
        b = sc.draws_R["p*"]
        out_rows.append({"nature": nature, "R": {p: [sc.R_mean[p], sc.R_mcse[p]] for p in priors},
                         "gap_pstar": {p: [float(np.mean(d - b)), float(np.std(d - b, ddof=1) / math.sqrt(d.size))]
                                       for p, d in sc.draws_R.items()}})
    return {"cell": cell.name, "C_N": float(t1rows[(cell.name, 0)]["C_N"]), "t_cast": t_cast,
            "t_score": time.perf_counter() - t, "builds": builds, "rows": out_rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="")
    ap.add_argument("--factors", default=",".join(f"{f:g}" for f in FACTORS))
    args = ap.parse_args()
    factors = {float(v) for v in args.factors.split(",")}
    t1rows = {(r["seed_stream"]["cell"], r["seed_stream"]["row"]): r
              for r in json.loads((EXP / "output" / "tier1" / "results_table.json").read_text())}
    OUT.mkdir(exist_ok=True)
    cells = sweep_cells()
    for i, cell in enumerate(cells):
        if args.cells and cell.name not in args.cells.split(","):
            continue
        t = time.perf_counter()
        res = run_cell(cell, i, factors, t1rows)
        res["seconds"] = time.perf_counter() - t
        res["factors"] = sorted(factors)
        (OUT / (cell.name.replace("/", "__") + ".json")).write_text(json.dumps(res, indent=1))
        print(f"{cell.name}: {res['seconds']:.0f} s (cast {res['t_cast']:.0f}, scoring {res['t_score']:.0f})", flush=True)


if __name__ == "__main__":
    main()

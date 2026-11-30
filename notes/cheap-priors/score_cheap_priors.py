"""Cheap budget-conscious priors against `p*` and `p_proj` on experiment 002's tier-0 cells
(notes/cheap-priors.md).

The cell, its tier-0 cast (`p*`, `p_J`, `p_U`, `p_LN`), its rows and their draws come from the
runner's own code (`cell.py`), so the tier-0 priors score exactly as in `output/tier0` (checked,
bit for bit). `p_proj` is tier 1's cloud for the cell, read from `output/tier1/priors`. Each
candidate is scored on the same draws, so its gap to `p*` is paired.

Candidates (each a weighted cloud or a discrete prior):
- `floorJ`: Jeffreys with the Fisher metric's eigenvalues, in box-normalised coordinates,
  floored at 1 (no direction counts for less than one distinguishable state across the box);
  importance-weighted draws from the uniform.
- `projJ`, `projU`: draws of Jeffreys or of the uniform, noised at `sigma_eff` and fitted
  (maximum likelihood within `Theta`), equal weights: mass moved onto faces, not reweighted.
- `one_J`, `one_U`: one importance round of `p_proj`'s sampler from Jeffreys or the uniform.
- `pack<d>`: a greedy packing of `projU`'s fitted states whose predictions are at least
  `d * sigma_eff` apart, equal weights: no Jeffreys, no metric, only the forward map and fits.
- `pack<d>+BA<k>`: `k` Blahut-Arimoto rounds on that packing.

Randomness: one stream per cell, the cell's stream's child 4 (`cell.py` uses 0-3), split once
per candidate in a fixed order.

Usage:
    uv run python notes/cheap-priors/score_cheap_priors.py [--cells exp_decay/base/D2,...] [--out FILE]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "experiments" / "002-foreign-q-prediction"
sys.path.insert(0, str(EXP))
import run as R  # noqa: E402  first: it sets the thread variables and the build cache before numpy loads

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
from scipy.special import logsumexp  # noqa: E402

import cell as C  # noqa: E402
import report as RP  # noqa: E402
from infomax.mixture import kl_to_mixture  # noqa: E402
from infomax.pproj import _is_round, mle_project  # noqa: E402
from infomax.priors002 import CloudPrior, DiscretePrior  # noqa: E402
from infomax.qfamily import cell_rows  # noqa: E402
from infomax.score import score_cell  # noqa: E402

N_CLOUD = 8000
N_FLOOR = 20000
DELTAS = (1.0, 2.0)
BA_ROUNDS = (30,)
TIER0 = ("p*", "p_J", "p_U", "p_LN")


def uniform_draws(model, n, rng):
    lo, hi = np.asarray(model.box.low, float), np.asarray(model.box.high, float)
    th = rng.uniform(lo, hi, size=(n, lo.size))
    return np.sort(th, axis=1) if model.box.ordered else th


def floored_jeffreys(model, rng, floor=1.0):
    """Jeffreys with the metric's eigenvalues floored, in box-normalised coordinates, as
    importance-weighted uniform draws. The floored eigenvalues are at least `floor` > 0, so
    every log is of a positive number."""
    th = uniform_draws(model, N_FLOOR, rng)
    width = np.asarray(model.box.high, float) - np.asarray(model.box.low, float)
    G = model.fim(th) * width[:, None] * width[None, :]
    lam = np.linalg.eigvalsh(G)
    logw = 0.5 * np.sum(np.log(np.maximum(lam, floor)), axis=1)
    w = np.exp(logw - logw.max())
    prior = CloudPrior("floorJ", th, w)
    return prior, {"ess": float(prior.ess / th.shape[0])}


def projected(model, source, rng, name):
    th0 = source.sample(N_CLOUD, rng)
    x = model.y(th0) + model.sigma_eff * rng.standard_normal((N_CLOUD, model.m_out))
    return CloudPrior(name, mle_project(model, x, tight=True)), {}


def one_round(model, source, rng, name):
    base = source.sample(N_CLOUD, rng)
    th, w, ess = _is_round(model, base, np.full(N_CLOUD, 1.0 / N_CLOUD), base, 0.1, N_CLOUD, rng, tight=True)
    return CloudPrior(name, th, w), {"ess": float(ess)}


def packing(model, cloud, delta, rng, name):
    """Greedy: visit the cloud's states in random order and keep one whose prediction is at
    least `delta * sigma_eff` from every kept one."""
    Y = model.y(cloud.atoms) / model.sigma_eff
    kept = []
    Yk = np.empty((0, Y.shape[1]))
    for i in rng.permutation(Y.shape[0]):
        if Yk.shape[0] == 0 or np.min(np.sum((Yk - Y[i]) ** 2, axis=1)) >= delta**2:
            kept.append(i)
            Yk = np.vstack([Yk, Y[i]])
    atoms = cloud.atoms[kept]
    return DiscretePrior(name, atoms, np.full(len(kept), 1.0 / len(kept))), {}


def blahut_arimoto(model, prior, rounds, name):
    Y = model.y(prior.atoms)
    logw = np.log(prior.weights)  # the packing's weights are all positive
    for _ in range(rounds):
        f = kl_to_mixture(Y, Y, logw, model.sigma_eff)
        if not np.all(np.isfinite(f)):
            raise FloatingPointError(f"{name}: a non-finite divergence in round {_}")
        logw = logw + f
        logw = logw - logsumexp(logw)
    return DiscretePrior(name, prior.atoms, np.exp(logw)), {}


def candidates(model, cast, rng_seed):
    """Every candidate, in a fixed order, each with its own child stream."""
    out = {}
    streams = iter(rng_seed.spawn(16))

    def add(name, fn):
        t0 = time.perf_counter()
        prior, info = fn(np.random.default_rng(next(streams)))
        info["seconds"] = time.perf_counter() - t0
        out[name] = (prior, info)
        return prior

    add("floorJ", lambda r: floored_jeffreys(model, r))
    add("projJ", lambda r: projected(model, cast["p_J"], r, "projJ"))
    pU = add("projU", lambda r: projected(model, cast["p_U"], r, "projU"))
    add("one_J", lambda r: one_round(model, cast["p_J"], r, "one_J"))
    add("one_U", lambda r: one_round(model, cast["p_U"], r, "one_U"))
    for d in DELTAS:
        pk = add(f"pack{d:g}", lambda r, d=d: packing(model, pU, d, r, f"pack{d:g}"))
        for k in BA_ROUNDS:
            add(f"pack{d:g}+BA{k}", lambda r, pk=pk, k=k, d=d: blahut_arimoto(model, pk, k, f"pack{d:g}+BA{k}"))
    return out


def run_cell(cell, tier0_rows):
    seed = R.cell_seeds(R.all_cells())[cell.name]
    cast_seed, _, rows_seed = seed.spawn(3)
    model, model_max = C._models(cell)
    cast, _ = C._cast(model, 0, {}, cast_seed)
    meta, saved = C.load_priors(EXP / "output" / "tier1" / "priors" / (cell.name.replace("/", "__") + ".npz"))
    pp = CloudPrior("p_proj", saved["p_proj"][0], saved["p_proj"][1])
    cands = candidates(model, cast, np.random.SeedSequence(seed.entropy, spawn_key=(*seed.spawn_key, 4)))
    priors = {**cast, "p_proj": pp, **{n: p for n, (p, _) in cands.items()}}
    rows = cell_rows(model, cast)
    row_seeds = rows_seed.spawn(len(rows))
    out_rows = []
    for k, row in enumerate(rows):
        nested = row[0] == "nested" and model.family == "hypercone"
        sc = score_cell(model, priors, row, S_q=R.S_Q, rng=np.random.default_rng(row_seeds[k]), scores=("R",),
                        split=False, nature_model=model_max if nested else None)
        nature = next(n for n, p in cast.items() if p is row[1]) if row[0] == "own" else f"{row[0]}:{row[1]}"
        ref = tier0_rows[(cell.name, k)]
        assert ref["nature"] == nature, (ref["nature"], nature)
        for p in TIER0:
            if p in cast:
                assert sc.R_mean[p] == ref["R_mean"][p], f"{cell.name} {nature} {p}: not tier 0's score"
        base = sc.draws_R["p*"]
        gap = {p: (float(np.mean(d - base)), float(np.std(d - base, ddof=1) / np.sqrt(d.size)))
               for p, d in sc.draws_R.items()}
        out_rows.append({"nature": nature, "mismatch": {p: [sc.mismatch_R[p], sc.mismatch_R_mcse[p]] for p in priors},
                         "gap_pstar": gap})
    pmeta = {"family": model.family, "D": int(model.D), "box_low": list(np.atleast_1d(model.box.low).astype(float)),
             "box_high": list(np.atleast_1d(model.box.high).astype(float)), "ordered": bool(model.box.ordered)}
    builds = {}
    for n, p in priors.items():
        info = cands[n][1] if n in cands else {}
        if isinstance(p, DiscretePrior):
            fm = RP.face_mass(pmeta, p.atoms[p.weights > 0], p.weights[p.weights > 0])
            size = int(np.sum(p.weights > 0))
        else:
            fm, size = None, None
        builds[n] = {**info, "face_mass": fm, "atoms": size}
    return {"cell": cell.name, "C_N": float(tier0_rows[(cell.name, 0)]["C_N"]), "rows": out_rows, "builds": builds}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="")
    ap.add_argument("--out", default=str(Path(__file__).with_name("results_tier0.json")))
    args = ap.parse_args()
    t0rows = {(r["seed_stream"]["cell"], r["seed_stream"]["row"]): r
              for r in json.loads((EXP / "output" / "tier0" / "results_table.json").read_text())}
    cells = [c for c in R.tier0_cells() if not args.cells or c.name in args.cells.split(",")]
    results = []
    for cell in cells:
        t = time.perf_counter()
        res = run_cell(cell, t0rows)
        res["seconds"] = time.perf_counter() - t
        results.append(res)
        print(f"{cell.name}: {res['seconds']:.0f} s; builds "
              + ", ".join(f"{n} {b['seconds']:.1f}s" + (f" ess {b['ess']:.2f}" if "ess" in b else "")
                          + (f" K={b['atoms']}" if n.startswith("pack") and "+" not in n else "")
                          for n, b in res["builds"].items() if "seconds" in b), flush=True)
        Path(args.out).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()

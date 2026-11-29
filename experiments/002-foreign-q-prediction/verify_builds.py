"""An independent check of the capacity solver's builds that tiers 0 and 1 used (PLAN.md,
*Caches and reuse*, the provisional pin of 2026-11-29).

`p_lat` at the square cone `D = 3` reported convergence with 320 candidates still violating,
all of them weightless members of the solver's support, some with an infinite objective from
the truncated kernel table (2026-11-29). The solver's recorded `max_violation` takes finite
values only, so it cannot show such a defect. This check recomputes every candidate's
objective under the build's stored weights by Monte Carlo over the data, with the mixture
summed over *all* atoms, and flags a candidate whose objective exceeds the build's value by
more than `max(GROSS, SIGMAS errors)`: an uncovered region, the defect's signature. "The build's
value" is its weighted mean objective on the same draws, `Σ w f = C` by the equalizer, which
cancels the Monte Carlo offset the draws share (a first version compared with `C` directly and
read that offset, about 0.01–0.05 nats, as excess). It does not
verify the equalizer to the solver's `2e-3` (256 draws give errors of a few hundredths); the
solver's finite `max_violation` does that for the candidates it evaluated.

Objectives: `p*` at budget `b`, `D_KL(p(x̄|θ) ‖ m)` at noise `σ/√b`; `p_lat` at `(N, M = 1)`,
the same at `σ/√(N+1)` minus at `σ/√N`, on common draws.

Usage:
    uv run python experiments/002-foreign-q-prediction/verify_builds.py [--cells ...] [--out FILE]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROSS = 0.25
SIGMAS = 5.0
"""A candidate is a gross violator when its objective exceeds the build's value by more than
`max(GROSS, SIGMAS paired errors)`. The defect's signature is tens of nats; with up to 25,000
candidates per build, four errors would raise about one false alarm per large build, five
about one in a hundred. Sound builds' worst excesses were 0.04–0.11 nats (2026-11-29)."""
N_X = 256
SEED = 20261129


def _run_module():
    """`run.py`, for its cells and models; importing it sets its thread counts and turns the
    build cache on, so the builds below are read back exactly as the tiers used them."""
    spec = importlib.util.spec_from_file_location("exp002_run", HERE / "run.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    argv, sys.argv = sys.argv, [sys.argv[0]]
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.argv = argv
    return mod


def mixture_divergence(Yt, Ya, log_w, s: float, z):
    """Per-draw `log N(x; y_t, s²) − log Σ_k w_k N(x; y_k, s²)` at `x = y_t + s z`, one row per
    row of `Yt` and one column per row of the standard normals `z`, the mixture over every
    atom: the Monte Carlo terms of `D_KL(N(y_t, s²) ‖ m)`."""
    import numpy as np
    from scipy.special import logsumexp

    out = np.empty((len(Yt), z.shape[0]))
    log_p = -0.5 * np.sum(z * z, axis=1)  # log N(x; y_t, s²) up to the constant the mixture shares
    for i in range(len(Yt)):
        x = Yt[i] + s * z
        d2 = np.sum(x * x, axis=1)[:, None] - 2 * x @ Ya.T + np.sum(Ya * Ya, axis=1)[None, :]
        out[i] = log_p - logsumexp(log_w[None, :] - 0.5 * d2 / s**2, axis=1)
    return out


def check(model, candidates, weights, value: float, noise: list[float], *, n_x: int = N_X, seed: int = SEED) -> dict:
    """Every candidate's objective under `weights` (the difference of the divergences at the
    two noises in `noise`, or the one divergence) against the weighted mean over the atoms on
    the same draws, which the equalizer makes the build's value (`Σ w f = C`). Comparing on
    common draws cancels the Monte Carlo offset they share; a candidate is gross beyond
    `max(GROSS, SIGMAS paired errors)`."""
    import numpy as np

    cand = np.atleast_2d(np.asarray(candidates, float))
    w = np.asarray(weights, float)
    keep = w > 0
    wk = w[keep] / w[keep].sum()
    Ya, log_w = model.y(cand[keep]), np.log(wk)
    Yt = model.y(cand)
    z = np.random.default_rng(seed).standard_normal((n_x, Yt.shape[1]))
    V = mixture_divergence(Yt, Ya, log_w, noise[0], z)
    if len(noise) > 1:
        V = V - mixture_divergence(Yt, Ya, log_w, noise[1], z)
    ref = wk @ V[keep]  # per draw: the weighted mean over the atoms, an estimate of the value
    diff = V - ref[None, :]
    excess = diff.mean(axis=1)
    se = diff.std(axis=1, ddof=1) / np.sqrt(n_x)
    gross = excess > np.maximum(GROSS, SIGMAS * se)
    worst = int(np.argmax(excess))
    return {"candidates": int(len(cand)), "atoms": int(keep.sum()), "value": float(value),
            "value_mc": float(ref.mean()), "max_excess": float(excess[worst]), "max_excess_se": float(se[worst]),
            "worst_weight": float(w[worst]), "gross": int(gross.sum()),
            "gross_weightless": int(np.sum(gross & ~keep)), "passed": bool(not gross.any())}


PIN_REASON = ("Provisional (MB, 2026-11-29): kept across the fix to the solver's false convergence "
              "(p_lat at the square cone D = 3), since an independent check of the equalizer over every "
              "candidate, with the mixture over all atoms, found no uncovered candidate (verify_builds.py; "
              "worst excess {excess:+.3f} ± {se:.3f} nats). To be weighed again once the defect is fixed: "
              "could it have touched this build?")


def pin_passed(run, results: Path) -> None:
    """Pin provisionally the `p*`-type builds whose check passed, reading each back from the
    build cache to find its entry; `p_lat`'s builds wait for the fix."""
    import warnings

    from infomax import buildcache
    from infomax.pstar import build_pstar

    warnings.simplefilter("ignore")
    rows = [json.loads(line) for line in results.read_text().splitlines() if line.strip()]
    d = buildcache.cache_dir()
    pinned = 0
    for rec in rows:
        if rec["build"] == "p_lat" or not rec["passed"]:
            continue
        cell = next(c for c in run.tier_cells(1) if c.name == rec["cell"])
        model, _ = run._models(cell)
        budget = {"p*": None, "p*_N/10": model.N / 10, "p*_10N": 10 * model.N}[rec["build"]]
        n0 = len(buildcache.EVENTS)
        build_pstar(model) if budget is None else build_pstar(model, budget=budget)
        hits = [e for e in buildcache.EVENTS[n0:] if e["hit"]]
        if not hits:
            print(f"{rec['cell']} {rec['build']}: not read back from the cache, not pinned", flush=True)
            continue
        stem = d / f"{hits[-1]['kind']}-{hits[-1]['digest']}"
        lab = json.loads(stem.with_suffix(".json").read_text())
        if "pin" not in lab:
            buildcache.pin(stem, by="MB", status="provisional",
                           reason=PIN_REASON.format(excess=rec["max_excess"], se=rec["max_excess_se"]))
            pinned += 1
    print(f"pinned {pinned} entries", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cells", default="", help="comma-separated cell names; default: all of tier 1")
    ap.add_argument("--out", default=str(HERE / "runs" / "verify_builds.jsonl"))
    ap.add_argument("--pin", action="store_true",
                    help="pin provisionally every p*-type build the check passed (reads --out; MB, 2026-11-29)")
    args = ap.parse_args()
    run = _run_module()
    if args.pin:
        pin_passed(run, Path(args.out))
        return
    import warnings

    import numpy as np  # noqa: F401  (after run.py set the thread counts)

    from infomax.plat import build_plat
    from infomax.pstar import build_pstar

    warnings.simplefilter("ignore")
    cells = [c for c in run.tier_cells(1) if not args.cells or c.name in set(args.cells.split(","))]
    with open(args.out, "a") as log:
        for cell in cells:
            model, _ = run._models(cell)
            jobs = [("p*", lambda: build_pstar(model), None), ("p*_N/10", lambda: build_pstar(model, budget=model.N / 10), None),
                    ("p*_10N", lambda: build_pstar(model, budget=10 * model.N), None), ("p_lat", lambda: build_plat(model), "lat")]
            for name, build, kind in jobs:
                t = time.perf_counter()
                res = build()
                if kind == "lat":
                    cand, w = res.prior.atoms, res.prior.weights
                    value, noise = res.conditional_capacity, [model.sigma / sqrt(model.N + 1), model.sigma / sqrt(model.N)]
                else:
                    cand, w = res.candidates, res.masses
                    value, noise = res.capacity, [model.sigma / sqrt(res.budget)]
                out = {"cell": cell.name, "build": name, "solver_converged": bool(res.converged),
                       "solver_max_violation": float(res.max_violation), **check(model, cand, w, value, noise),
                       "seconds": time.perf_counter() - t}
                log.write(json.dumps(out) + "\n")
                log.flush()
                print(f"{cell.name:22} {name:8} {'pass' if out['passed'] else 'FAIL'}  max excess {out['max_excess']:+.3f} "
                      f"± {out['max_excess_se']:.3f}  gross {out['gross']} ({out['gross_weightless']} weightless)  "
                      f"solver: converged {out['solver_converged']}, violation {out['solver_max_violation']:.4f}  "
                      f"{out['seconds']:.0f} s", flush=True)


if __name__ == "__main__":
    main()

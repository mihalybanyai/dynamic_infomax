"""Experiment 002's cell: everything that fixes what a cell computes, given the cell, its seed
stream, its draws and its tier (spec 002 §5.4, §6). The cell's model (`model_args`), its cast
per tier (`cast_names`, `_cast`), the split of its seed stream, the scoring call and the rows
(`_run_cell`), and the priors it saves (`save_priors`). The label it carries (`cell_label`)
holds this file's hash, `cell_hash`, beside the package's source hash, so an edit here
invalidates every stored cell, and an edit to `run.py`, which only chooses, schedules and
collects cells, invalidates none (MB, 2026-11-30).

Determinism: each cell splits its stream into a cast stream, a capacity-gap stream and one
stream per row, and draws a continuous prior's saved samples from its fourth child stream.
The builders use fixed seeds and the per-point marginals are seeded by the point, so results
do not depend on the number of workers or the order in which cells finish.
"""
from __future__ import annotations

import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import warnings
from dataclasses import dataclass
from datetime import datetime
from importlib import metadata
from pathlib import Path

import numpy as np

CELL = Path(__file__).resolve()
RUNNER = CELL.parent / "run.py"
ROOT = CELL.parents[2]


PRIOR_DRAWS = 20000
"""Draws saved per continuous prior (spec §6.1, `priors/<cell>.npz`): enough to see its shape,
not to score with."""


@dataclass(frozen=True)
class Cell:
    family: str
    variant: str  # "base", or "nested" for the submodel agents of the D_max cone
    D: int

    @property
    def name(self) -> str:
        return f"{self.family}/{self.variant}/D{self.D}"


def model_args(cell: Cell) -> dict:
    """`build_model`'s arguments for the cell; for a nested cell, those of the `D_max` cone
    and the agent's `submodel` dimension."""
    if cell.variant.startswith("curv"):
        return {"family": "hypercone", "D": cell.D, "m": 26, "sigma": 0.1, "N": 1, "W": 5.0, "falloff": 0.05,
                "curvature": float(cell.variant[len("curv"):])}
    v = cell.variant
    if v == "nested" or v.startswith("nested_falloff"):  # the latter: tier 2b's nested natures at another fall-off
        from infomax.qfamily import D_MAX

        falloff = 0.5 if v == "nested" else float(v[len("nested_falloff"):])
        return {"family": "hypercone", "D": D_MAX, "m": 26, "sigma": 1.0, "N": 1, "W": 50.0, "falloff": falloff,
                "submodel": cell.D}
    if v.startswith("falloff"):  # the square cone's base cell at another fall-off (§5.4)
        return {"family": "hypercone", "D": cell.D, "m": 26, "sigma": 1.0, "N": 1, "W": 50.0,
                "falloff": float(v[len("falloff"):])}
    if cell.family == "exp_decay":
        args = {"family": "exp_decay", "D": cell.D, "m": 26, "sigma": 0.1, "N": 1}
    else:
        args = {"family": "hypercone", "D": cell.D, "m": 26, "sigma": 1.0, "N": 1, "W": 50.0}
    if v == "twin":  # the same σ/√N at N = 4 (spec §5.4)
        args["sigma"], args["N"] = 2 * args["sigma"], 4
    elif v.startswith("sigma"):  # tier 2b's one-knob cells (§5.4): the base cell with one knob moved
        args["sigma"] = float(v[len("sigma"):])
    elif v.startswith("N") and v[1:].isdigit():
        args["N"] = int(v[1:])
    elif v == "matched" and cell.family == "exp_decay":
        args["box"] = "matched"
    elif v.startswith("taper") and cell.family == "hypercone":
        args["taper"] = float(v[len("taper"):])
    elif v != "base":
        raise ValueError(f"unknown cell variant {v!r} in {cell.family}")
    return args


ONE_KNOB_PREFIXES: tuple[str, ...] = ("sigma", "N", "matched", "taper", "nested_falloff")
"""Tier 2b's variants besides the fall-off cells (PLAN.md, *Tier 2 in parts*): like them, they
take tier 0's cast and `p_ref`."""


def _models(cell: Cell):
    from infomax.models import build_model, submodel

    kw = model_args(cell)
    family, D, sub = kw.pop("family"), kw.pop("D"), kw.pop("submodel", None)
    model = build_model(family, D, **kw)
    return (model, None) if sub is None else (submodel(model, sub), model)


def _packages() -> dict:
    pkgs = {}
    for name in ("numpy", "scipy", "numba"):
        try:
            pkgs[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pkgs[name] = None
    return pkgs


def code_label() -> dict:
    """The code and environment part of a cell's label, as this process sees them: the hash
    of every `src/infomax/*.py` (`buildcache.source_hash`, which sees uncommitted edits), the
    hash of this file (it fixes the model, the cast, the seed split, the scoring and the rows;
    `run.py` only chooses and schedules cells), the git head and whether the package, this file
    or `run.py` is dirty, the versions, and the thread settings (they change the last bits of a
    sum)."""
    import numba

    from infomax.buildcache import THREAD_VARS, source_hash

    return {
        "src_hash": source_hash(),
        "cell_hash": hashlib.sha256(CELL.read_bytes()).hexdigest(),
        "git_head": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain", "--", "src/infomax", str(CELL.relative_to(ROOT)),
                               str(RUNNER.relative_to(ROOT)))),
        "packages": _packages(),
        "threads": {**{v: os.environ.get(v, "") for v in THREAD_VARS}, "numba": int(numba.get_num_threads())},
        "build_cache": os.environ.get("INFOMAX_BUILD_CACHE", ""),
    }


def cell_label(cell: Cell, seed: np.random.SeedSequence, S_q: int, *, tier: int = 0, code: dict | None = None) -> dict:
    """A cell's label before it runs: `code_label()` (or `code`, computed once by the caller)
    and the cell's arguments, the tier among them, since a tier sets the cast and the scores.
    The worker adds `created` and `seconds`."""
    code = code_label() if code is None else code
    return {**code, "args": {"cell": cell.name, "tier": int(tier), "model": model_args(cell), "S_q": int(S_q),
                             "seed": {"entropy": int(seed.entropy), "spawn_key": [int(k) for k in seed.spawn_key]}}}


def record_build(builds: dict, name: str, build):
    """`build()`, with a record of it in `builds[name]` (spec §6.1): its seconds; whether it
    came from the build cache (`hit`, `miss`, `not cached` for a build the cache does not
    hold, `off`); and, for a solver's result, whether it converged, its largest remaining
    violation, its path and pool rounds. This record is how an unconverged build reaches the
    table; the warning it raised is also recorded with the cell (`run_cell`)."""
    from infomax import buildcache

    n0 = len(buildcache.EVENTS)
    start = time.perf_counter()
    res = build()
    events = buildcache.EVENTS[n0:]
    if buildcache.cache_dir() is None:
        use = "off"
    elif not events:
        use = "not cached"
    else:
        use = "hit" if all(e["hit"] for e in events) else "miss"
    rec = {"seconds": time.perf_counter() - start, "cache": use}
    for attr, cast in (("converged", bool), ("max_violation", float), ("method", str), ("rounds", int)):
        if hasattr(res, attr):
            rec[attr] = cast(getattr(res, attr))
    cert = getattr(res, "certificate", None)
    if cert is not None:  # spec §6.5: passed, since a failed one raises in the build
        rec["certificate"] = {k: cert[k] for k in ("passed", "gross", "worst_excess", "worst_se", "value_gap", "seconds")}
    builds[name] = rec
    return res


TIER0_CAST: tuple[str, ...] = ("p*", "p_J", "p_U", "p_LN")


TIER1_ADDED: tuple[str, ...] = ("p_lat", "p_proj", "p*_N/10", "p*_10N", "p_LN^*")


EXP_DECAY_ONLY: tuple[str, ...] = ("p_LN", "p_LN^*")


RESULT_BUILDS: tuple[str, ...] = ("p*", "p_lat", "p*_N/10", "p*_10N", "p_LN^*")
"""Builders that return a result holding the prior (`.prior`) rather than the prior itself."""


def cast_names(tier: int, family: str) -> list[str]:
    """A tier's cast in a cell of `family`, in order: tier 0's priors first, so their own
    worlds come first in `cell_rows`, then tier 1's budget-conscious ones (PLAN.md)."""
    names = list(TIER0_CAST) + (list(TIER1_ADDED) if tier >= 1 else [])
    return [n for n in names if family == "exp_decay" or n not in EXP_DECAY_ONLY]


def cell_cast_names(cell: Cell, tier: int) -> list[str]:
    """The cast of `cell` in `tier`, in order. Up to tier 1 the tier's cast (`cast_names`).
    Tier 2 adds `p_ref` where it is new (spec §3.5, §4.2; MB, 2026-12-03): in exp-decay once per
    ranking (`pref.rankings_at`), in the curvature cells once. In the square and fall-off cones
    `p_ref = p_U` (§3.5) and is read off `p_U` (`pref_deltas`), not built again; the twins
    replicate their base cells and take none; the fall-off cells, new in tier 2, take tier 0's
    cast, which is what the budget-against-ordering reading needs. So do 2b's one-knob cells
    (`ONE_KNOB_PREFIXES`), with `p_ref` per ranking in exp-decay (MB, 2026-12-04)."""
    if tier <= 1:
        return cast_names(tier, cell.family)
    if cell.variant.startswith("falloff"):
        return cast_names(0, cell.family)
    if cell.variant.startswith(ONE_KNOB_PREFIXES):
        names = cast_names(0, cell.family)
        if cell.family == "exp_decay":
            from infomax.pref import rankings_at

            names += [f"p_ref[{r}]" for r in rankings_at(cell.D)]
        return names
    names = cast_names(1, cell.family)
    if cell.variant == "twin":
        return names
    if cell.family == "exp_decay":
        from infomax.pref import rankings_at

        return names + [f"p_ref[{r}]" for r in rankings_at(cell.D)]
    if cell.variant.startswith("curv"):
        return names + ["p_ref"]
    return names


def ordered_rows(model, cast: dict) -> list[tuple]:
    """The cell's rows (`qfamily.cell_rows`) with `p_ref`'s own worlds last, after every row
    tier 1 has, so the rows before them keep tier 1's order and seed streams."""
    from infomax.qfamily import cell_rows

    later = [n for n in cast if n.startswith("p_ref")]
    rows = cell_rows(model, {n: p for n, p in cast.items() if n not in later})
    return rows + [("own", cast[n]) for n in later]


def pref_deltas(model, draws_R: dict, deltas: dict) -> dict:
    """`delta_R_pref` for a row (§6.3): the row summaries' own (`deltas`), except in the cones
    with the curvature knob off, where `p_ref = p_U` (§3.5, T15(b)) and it is `p*`'s paired gap
    to `p_U`, under the key `p_ref`."""
    if model.family == "hypercone" and model.curvature == 1.0 and "p*" in draws_R and "p_U" in draws_R:
        d = np.asarray(draws_R["p*"], float) - np.asarray(draws_R["p_U"], float)
        return {"p_ref": (float(d.mean()), float(np.std(d, ddof=1) / np.sqrt(d.size)))}
    return deltas


def _cast(model, tier: int, builds: dict, cast_seed: np.random.SeedSequence,
          names: list[str] | None = None) -> tuple[dict, dict]:
    """The cast and the builders' results, each build recorded in `builds`: the priors `names`,
    by default the tier's cast (`cast_names`). `p_proj` and `p_LN^*` draw from children of the
    cell's cast stream; the other builders take no generator (fixed seeds)."""
    from infomax.jeffreys import build_jeffreys
    from infomax.plat import build_plat
    from infomax.plognormal import build_pln, build_pln_star
    from infomax.pproj import build_pproj
    from infomax.pref import build_pref, build_uniform
    from infomax.pstar import build_pstar

    rng = dict(zip(("p_proj", "p_LN^*"), cast_seed.spawn(2)))
    builders = {
        "p*": lambda: build_pstar(model),
        "p_J": lambda: build_jeffreys(model),
        "p_U": lambda: build_uniform(model),
        "p_LN": lambda: build_pln(model),
        "p_lat": lambda: build_plat(model),
        "p_proj": lambda: build_pproj(model, np.random.default_rng(rng["p_proj"])),
        "p*_N/10": lambda: build_pstar(model, budget=model.N / 10),
        "p*_10N": lambda: build_pstar(model, budget=10 * model.N),
        "p_LN^*": lambda: build_pln_star(model, np.random.default_rng(rng["p_LN^*"])),
    }
    names = cast_names(tier, model.family) if names is None else names
    for n in names:
        if n == "p_ref":
            builders[n] = lambda: build_pref(model)
        elif n.startswith("p_ref["):
            builders[n] = lambda r=n[len("p_ref["):-1]: build_pref(model, r)
    results = {n: record_build(builds, n, builders[n]) for n in names}
    cast = {n: (r.prior if n in RESULT_BUILDS else r) for n, r in results.items()}
    return cast, results


def _pairs(d: dict) -> dict:
    """JSON-ready: tuple values to lists, tuple keys to 'a|b'."""
    out = {}
    for k, v in d.items():
        key = "|".join(k) if isinstance(k, tuple) else k
        out[key] = _pairs(v) if isinstance(v, dict) else (list(v) if isinstance(v, tuple) else v)
    return out


def warning_records(caught) -> list[dict]:
    """The warnings a cell raised, each distinct message once, with its category and count."""
    seen: dict = {}
    for w in caught:
        key = (w.category.__name__, str(w.message))
        seen[key] = seen.get(key, 0) + 1
    return [{"category": c, "message": m, "count": n} for (c, m), n in seen.items()]


def priors_path(priors_dir: Path | str, cell_name: str) -> Path:
    return Path(priors_dir) / (cell_name.replace("/", "__") + ".npz")


def save_priors(path: Path, cell_name: str, model, cast: dict, seed: np.random.SeedSequence, label: dict) -> dict:
    """Write a cell's cast as built to `path` (spec §6.1): a discrete prior's supported atoms and
    weights (`p*`, its copies, `p_lat`, `p_proj`'s cloud, a sampled Jeffreys), `PRIOR_DRAWS`
    draws of a continuous one. The draws come from the cell's fourth child stream, made from the
    seed's key without spawning, so the cast, gap and row streams stay as they were. Returns each
    prior's kind and size."""
    from infomax.priors002 import DiscretePrior

    rng = np.random.default_rng(np.random.SeedSequence(seed.entropy, spawn_key=(*seed.spawn_key, 3)))
    meta = {"cell": cell_name, "family": model.family, "D": int(model.D), "sigma": float(model.sigma),
            "N": int(model.N), "sigma_eff": float(model.sigma_eff),
            "box_low": [float(v) for v in np.atleast_1d(model.box.low)],
            "box_high": [float(v) for v in np.atleast_1d(model.box.high)], "ordered": bool(model.box.ordered),
            **{k: (float(getattr(model, k)) if getattr(model, k, None) is not None else None)
               for k in ("W", "taper", "falloff", "curvature")},
            "label": label, "priors": []}
    arrays = {}
    for i, (name, prior) in enumerate(cast.items()):
        if isinstance(prior, DiscretePrior):
            keep = prior.weights > 0
            st, w, kind = prior.atoms[keep], prior.weights[keep], "atoms"
        else:
            st, w, kind = prior.sample(PRIOR_DRAWS, rng), np.full(PRIOR_DRAWS, 1.0 / PRIOR_DRAWS), "draws"
        meta["priors"].append({"name": name, "kind": kind, "n": int(len(w))})
        arrays[f"states_{i}"] = np.asarray(st, dtype=float).reshape(len(w), -1)
        arrays[f"weights_{i}"] = np.asarray(w, dtype=float)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez_compressed(tmp, meta=np.array(json.dumps(meta, default=float)), **arrays)
    os.replace(tmp, path)  # never a half-written file
    return {e["name"]: (e["kind"], e["n"]) for e in meta["priors"]}


def load_priors(path: Path | str) -> tuple[dict, dict]:
    """`(meta, {name: (states, weights, kind)})` from a file `save_priors` wrote."""
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        return meta, {e["name"]: (z[f"states_{i}"], z[f"weights_{i}"], e["kind"]) for i, e in enumerate(meta["priors"])}


def priors_cell(cell: Cell, seed: np.random.SeedSequence, S_q: int, tier: int, priors_dir: str) -> dict:
    """`--priors-only`: build a cell's cast as `_run_cell` does and save it, without scoring."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        label = cell_label(cell, seed, S_q, tier=tier)
        start = time.perf_counter()
        cast_seed, _, _ = seed.spawn(3)
        model, _ = _models(cell)
        builds: dict = {}
        cast, _ = _cast(model, tier, builds, cast_seed, cell_cast_names(cell, tier))
        saved = save_priors(priors_path(priors_dir, cell.name), cell.name, model, cast, seed, label)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"cell": cell.name, "seconds": time.perf_counter() - start, "priors": saved, "builds": builds,
            "peak_rss_mb": rss / 2**20 if sys.platform == "darwin" else rss / 2**10,
            "warnings": warning_records(caught)}


def run_cell(cell: Cell, seed: np.random.SeedSequence, S_q: int, tier: int = 0, priors_dir: str | None = None) -> dict:
    """One cell (`_run_cell`), with the warnings it raised recorded in its result's
    `warnings`, not discarded (IR-3)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = _run_cell(cell, seed, S_q, tier, priors_dir)
    out["warnings"] = warning_records(caught)
    return out


def _run_cell(cell: Cell, seed: np.random.SeedSequence, S_q: int, tier: int = 0, priors_dir: str | None = None) -> dict:
    """One cell: build the tier's cast, score every row (`R_N` in tier 0; `R_N`, `r_N` and
    §3.3's split from tier 1), return its rows, timings and label. The label is taken here,
    before the package's modules load, so it names the code and the threads this worker
    computed with."""
    label = cell_label(cell, seed, S_q, tier=tier)
    from infomax.diagnostics import cap_marks, capacity_gap, row_inside_theta, row_summaries
    from infomax.score import score_cell

    start = time.perf_counter()
    cast_seed, gap_seed, rows_seed = seed.spawn(3)
    model, model_max = _models(cell)
    builds: dict = {}
    cast, results = _cast(model, tier, builds, cast_seed, cell_cast_names(cell, tier))
    if priors_dir:
        save_priors(priors_path(priors_dir, cell.name), cell.name, model, cast, seed, label)
    pstar = results["p*"]
    with_r = tier >= 1  # r_N, and with it §3.3's split (MB, 2026-11-28)
    t_build = time.perf_counter() - start
    gap = capacity_gap(pstar, model, np.random.default_rng(gap_seed))
    names = {id(p): n for n, p in cast.items()}
    rows = ordered_rows(model, cast)
    row_seeds = rows_seed.spawn(len(rows))
    out = []
    for k, row in enumerate(rows):
        nested = row[0] == "nested" and model.family == "hypercone"
        sc = score_cell(model, cast, row, S_q=S_q, rng=np.random.default_rng(row_seeds[k]),
                        scores=("R", "r") if with_r else ("R",), split=with_r,
                        nature_model=model_max if nested else None)
        own = names[id(row[1])] if row[0] == "own" else None
        summ = row_summaries(sc.draws_R, sc.draws_r if with_r else {}, own_prior=own)
        labels, cap_excess = cap_marks(sc.R_mean, sc.R_mcse, pstar.capacity, gap, inside=row_inside_theta(model, row))
        out.append({
            # key (§6.3)
            "model": model.family, "D": cell.D, "sigma": float(model.sigma), "N": int(model.N),
            "box": "full" if model.family == "exp_decay" else None,
            "W": float(model.W) if model.family == "hypercone" else None,
            "taper": float(model.taper), "falloff": float(model.falloff), "curvature": float(model.curvature),
            "nature": own if own is not None else f"{row[0]}:{row[1]}",
            "D_max": int(model_max.D) if nested else None,
            # scores
            "R_mean": sc.R_mean, "R_mcse": sc.R_mcse,
            "r_mean": sc.r_mean if with_r else None, "r_mcse": sc.r_mcse if with_r else None,
            # mismatches and marks
            "floor_R": sc.floor_R, "floor_r": sc.floor_r if with_r else None,
            "mismatch_R": sc.mismatch_R, "mismatch_R_mcse": sc.mismatch_R_mcse,
            "mismatch_r": sc.mismatch_r if with_r else None, "mismatch_r_mcse": sc.mismatch_r_mcse if with_r else None,
            "C_N": float(pstar.capacity), "capacity_gap": gap,
            "beyond_cap": labels, "pstar_cap_excess": cap_excess,
            "relatives_world": summ.relatives_world, "floor_sub": sc.floor_sub,
            # row summaries (R only in tier 0; R and r from tier 1)
            "gap_J": _pairs(summ.gap_J), "gap_pi": _pairs(summ.gap_pi), "gap_pair": _pairs(summ.gap_pair),
            "gap_budget": _pairs(summ.gap_budget), "gap_coarse": _pairs(summ.gap_coarse),
            "gap_fine": _pairs(summ.gap_fine), "gap_tune": _pairs(summ.gap_tune),
            # diagnostics: §3.3's split decomposes r_N's mismatch, so it comes with r_N (MB, 2026-11-28)
            "mean_shift": sc.mean_shift if with_r else None, "spread_mismatch": sc.spread_mismatch if with_r else None,
            "covered_J": None,
            "mass_bound_gap": None, "joint_width2": None, "breadth": None, "best_rival": None, "gap_rival": None,
            # prior side
            "I_pstar": float(pstar.capacity / np.log(2)), "pstar_n_atoms": int(np.sum(pstar.prior.weights > 0)),
            "pstar_method": getattr(pstar, "method", None),
            "I_plat": float(results["p_lat"].conditional_capacity / np.log(2)) if "p_lat" in results else None,
            "plat_support_size": int(np.sum(results["p_lat"].prior.weights > 0)) if "p_lat" in results else None,
            "I_pLNstar": float(results["p_LN^*"].information / np.log(2)) if "p_LN^*" in results else None,
            "pLNstar_theta_bar": float(results["p_LN^*"].theta_bar) if "p_LN^*" in results else None,
            "pLNstar_tau": float(results["p_LN^*"].tau) if "p_LN^*" in results else None,
            # warnings are silenced in the workers, so the solve's convergence is recorded (§6.1)
            "pstar_converged": bool(pstar.converged), "pstar_max_violation": float(pstar.max_violation),
            "builds": builds,
            # provenance
            "S_q": S_q, "seed_stream": {"cell": cell.name, "row": k}, "tier": tier,
        })
        if tier >= 2:  # budget against ordering (§3.5, §6.3), from tier 2, where p_ref enters
            out[-1]["delta_R_pref"] = _pairs(pref_deltas(model, sc.draws_R, summ.delta_R_pref))
            out[-1]["pref_rankings"] = ([n[len("p_ref["):-1] for n in cast if n.startswith("p_ref[")]
                                        if model.family == "exp_decay" else None)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
    seconds = time.perf_counter() - start
    label.update(created=datetime.now().astimezone().isoformat(timespec="seconds"), seconds=seconds)
    return {"cell": cell.name, "rows": out, "seconds": seconds, "build_seconds": t_build,
            "peak_rss_mb": rss / 2**20 if sys.platform == "darwin" else rss / 2**10, "pid": os.getpid(),
            "builds": builds, "label": label}


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""

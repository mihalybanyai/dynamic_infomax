"""Copy the few numbers the essay's figures use out of experiment 002's tier-2 outputs.

The outputs are gitignored, so each figure reads a small committed JSON in data/
instead, stamped with the run it came from. Rerun this after a new tier-2 run:

    uv run python writing/figures/extract.py

fig1: the cone (fall-off 1/2, sigma/sqrt(N) = 1) with nature on its thin or thick half,
      scored by agents that model D = 1..4 of nature's 26 directions.
fig2: exp-decay at D = 2, 3, 4 and seven resolutions; per prior, the mean loss on the
      other priors' worlds (the round robin) and the loss on the few-rates nature; and,
      at the base resolution only, where the budget-conscious relatives were built, the
      same two numbers for the wider cast.
fig3: the same cone's priors as built: p*'s atoms, a sample of Jeffreys' draws, and each
      prior's mass on the thin half of the long axis.
"""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "experiments/002-foreign-q-prediction/output/tier2"
OUT = Path(__file__).resolve().parent / "data"

PRIORS = ("p*", "p_J", "p_U")
# The round robin's worlds present in every exp-decay cell at D = 2..4 (p_ref[stiffest]
# exists at D = 2 only, the budget-conscious relatives in the base cell only).
WORLDS = ("p*", "p_J", "p_U", "p_LN", "p_ref[slowest]", "p_ref[fastest]")
TRACKED = ("p*", "p_J", "p_U", "p_LN")
# Built only in the base cell. p_lat is left out: built for r_N, it is not read on R_N.
SNAPSHOT = ("p*_N/10", "p*", "p*_10N", "p_proj", "p_LN^*", "p_U", "p_J", "p_LN")
# Coarse to fine; the two cells at sigma/sqrt(N) = 0.05 repeat a setting and are averaged.
EXP_DECAY_KINDS = ("sigma0.4", "sigma0.2", "base", "N2", "N4", "sigma0.05", "N8")


def finite(x: float) -> float:
    if not np.isfinite(x):
        raise ValueError(f"non-finite value {x!r}")
    return float(x)


def source() -> dict:
    prov = json.loads((RUN / "provenance.json").read_text())
    return {
        "run": str(RUN.relative_to(ROOT)),
        "git_head": prov["git_head"],
        "src_hash": prov["src_hash"][:12],
        "seed": prov["seed"],
    }


def cell_kind(row: dict) -> str:
    return row["seed_stream"]["cell"].rsplit("/", 1)[0]


def fig1(rows: list[dict]) -> dict:
    out = {"D": [1, 2, 3, 4], "W": 50.0, "falloff": 0.5, "sigma_over_sqrtN": 1.0}
    for half in ("thin", "thick"):
        out[half] = {p: {"loss": [], "se": []} for p in PRIORS}
        for D in out["D"]:
            (r,) = [
                r
                for r in rows
                if r["seed_stream"]["cell"] == f"hypercone/nested/D{D}"
                and r["nature"] == f"nested:{half}"
            ]
            for p in PRIORS:
                out[half][p]["loss"].append(finite(r["mismatch_R"][p]))
                out[half][p]["se"].append(finite(r["mismatch_R_mcse"][p]))
    return out


def fig2(rows: list[dict]) -> dict:
    by = {}
    for r in rows:
        if r["model"] == "exp_decay":
            by[(cell_kind(r), r["D"], r["nature"])] = r
    out = {"D": {}}
    for D in (2, 3, 4):
        points = {}
        for k in EXP_DECAY_KINDS:
            few = by[(f"exp_decay/{k}", D, "nested:few_rates")]
            res = round(few["sigma"] / few["N"] ** 0.5, 4)
            for p in TRACKED:
                worlds = [by[(f"exp_decay/{k}", D, w)] for w in WORLDS if w != p]
                rr = np.mean([w["mismatch_R"][p] for w in worlds])
                rr_se = np.sqrt(sum(w["mismatch_R_mcse"][p] ** 2 for w in worlds)) / len(worlds)
                points.setdefault((res, p), []).append(
                    (rr, rr_se, few["mismatch_R"][p], few["mismatch_R_mcse"][p])
                )
        resolutions = sorted({res for res, _ in points}, reverse=True)
        out["D"][str(D)] = {"sigma_over_sqrtN": resolutions}
        for p in TRACKED:
            series = {"round_robin": [], "round_robin_se": [], "few_rates": [], "few_rates_se": []}
            for res in resolutions:
                reps = np.array(points[(res, p)])  # replicate cells at one resolution
                m = reps.mean(axis=0)
                se = np.sqrt((reps[:, [1, 3]] ** 2).sum(axis=0)) / len(reps)
                series["round_robin"].append(finite(m[0]))
                series["round_robin_se"].append(finite(se[0]))
                series["few_rates"].append(finite(m[2]))
                series["few_rates_se"].append(finite(se[1]))
            out["D"][str(D)][p] = series
    out["worlds"] = list(WORLDS)
    out["snapshot"] = {}
    for D in (2, 3, 4):
        few = by[("exp_decay/base", D, "nested:few_rates")]
        snap = {"sigma_over_sqrtN": round(few["sigma"] / few["N"] ** 0.5, 4)}
        for p in SNAPSHOT:
            worlds = [by[("exp_decay/base", D, w)] for w in WORLDS if w != p]
            snap[p] = {
                "round_robin": finite(np.mean([w["mismatch_R"][p] for w in worlds])),
                "round_robin_se": finite(
                    np.sqrt(sum(w["mismatch_R_mcse"][p] ** 2 for w in worlds)) / len(worlds)
                ),
                "few_rates": finite(few["mismatch_R"][p]),
                "few_rates_se": finite(few["mismatch_R_mcse"][p]),
            }
        out["snapshot"][str(D)] = snap
    return out


def fig3() -> dict:
    rng = np.random.default_rng(20261207)
    out = {"W": 50.0, "falloff": 0.5, "D": {}}
    for D in (1, 2, 3, 4):
        z = np.load(RUN / f"priors/hypercone__nested__D{D}.npz")
        meta = json.loads(str(z["meta"]))
        names = [p["name"] for p in meta["priors"]]
        assert meta["W"] == out["W"] and meta["falloff"] == out["falloff"], meta
        entry = {"thin_half": {}}
        for p in PRIORS:
            i = names.index(p)
            s, w = z[f"states_{i}"], z[f"weights_{i}"]
            if not (np.all(np.isfinite(s)) and np.all(np.isfinite(w))):
                raise ValueError(f"non-finite {p} in D={D}")
            w = w / w.sum()
            entry["thin_half"][p] = finite(w[s[:, 0] < out["W"] / 2].sum())
            if p == "p*":
                keep = w > 1e-4
                entry["pstar_states"] = np.round(s[keep], 4).tolist()
                entry["pstar_weights"] = np.round(w[keep] / w[keep].sum(), 6).tolist()
            if p == "p_J":
                pick = rng.choice(len(w), size=1200, replace=False, p=w)
                entry["jeffreys_draws"] = np.round(s[pick], 4).tolist()
        out["D"][str(D)] = entry
    return out


def main() -> None:
    rows = json.loads((RUN / "results_table.json").read_text())
    OUT.mkdir(exist_ok=True)
    src = source()
    for name, data in (("fig1", fig1(rows)), ("fig2", fig2(rows)), ("fig3", fig3())):
        data = {"source": src, **data}
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=1) + "\n")
        print(f"wrote {OUT / name}.json")


if __name__ == "__main__":
    main()

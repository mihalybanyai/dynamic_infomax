"""How much of `p*`'s structure the packing prior keeps (notes/cheap-priors.md): `priors_pmp.png`.

Per family, one row per budget (the cell's own, and ten times it). On the left, `p*` and the
packing prior at `D = 2` over `Theta`, atoms as dots sized by weight. On the right, both
priors' cumulative mass along the direction of the co-volume gradient at the larger `D`
(spec 002 §6.1's axis: `theta_1` in the cone, the distance in `xi` to the nearest face in
exp-decay). Each panel's legend gives both priors' mass on a face of `Theta`. The packing prior
is `scaling.build_pmp`'s, the same prior the scaling study measured (exp-decay's from the
face-seeded pool); `p*` comes from the build
cache. Also writes `priors_pmp.json`: atoms, mass on faces and the support distance per case.

Usage: uv run python notes/cheap-priors/priors_pmp.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scaling as SC  # noqa: E402  imports the runner first (threads, build cache)

import json  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

import report as RP  # noqa: E402
from infomax.pstar import build_pstar  # noqa: E402

HERE = Path(__file__).resolve().parent
PSTAR, PMP = ("#1d4e9e", "p*"), ("#8e44c9", "pmp*")
CASES = {"exp_decay": ((1, 8000, (3, 4, 7)), (10, 32000, (3, 4))), "hypercone": ((1, 8000, (3, 4, 6)), (10, 32000, (3, 4)))}
POOL = {"exp_decay": "face", "hypercone": "uniform"}
"""The pool each family's packing prior uses: exp-decay's face-seeded one (notes/cheap-priors.md, *Scaling*)."""


def meta_of(model) -> dict:
    return {"family": model.family, "D": int(model.D), "ordered": bool(model.box.ordered),
            "box_low": list(np.atleast_1d(model.box.low).astype(float)),
            "box_high": list(np.atleast_1d(model.box.high).astype(float))}


def pair(family, budget, D, pool_n):
    model, pmp, stats, _, _, _ = SC.build_pmp(family, budget, D, pool_n, half_pool_check=False, pool_kind=POOL[family])
    ps = build_pstar(model, method=SC.pstar_method(family, D)).prior
    keep = ps.weights > 0
    ps_atoms, ps_w = ps.atoms[keep], ps.weights[keep] / ps.weights[keep].sum()
    d, _ = cKDTree(model.y(pmp.atoms) / model.sigma_eff).query(model.y(ps_atoms) / model.sigma_eff)
    o = np.argsort(d)
    cw = np.cumsum(ps_w[o])
    m = meta_of(model)
    info = {"family": family, "budget": budget, "D": D, "pstar_atoms": int(keep.sum()), "pmp_atoms": stats["K"],
            "face_mass_pstar": RP.face_mass(m, ps_atoms, ps_w), "face_mass_pmp": RP.face_mass(m, pmp.atoms, pmp.weights),
            "support_distance_median": float(d[o][np.searchsorted(cw, 0.5)]),
            "support_distance_p90": float(d[o][np.searchsorted(cw, 0.9)])}
    return model, (ps_atoms, ps_w), (pmp.atoms, pmp.weights), info


def main():
    infos = []
    fig, axes = plt.subplots(4, 5, figsize=(15, 11), constrained_layout=True,
                             gridspec_kw={"width_ratios": [1, 1, 1.2, 1.2, 1.2]})
    r = 0
    for family, rows in CASES.items():
        for budget, pool_n, cdf_Ds in rows:
            ax_row = axes[r]
            model, ps, pm, info = pair(family, budget, 2, pool_n)
            infos.append(info)
            m2 = meta_of(model)
            lo, hi = m2["box_low"], m2["box_high"]
            for ax, (atoms, w), (c, name), fm in ((ax_row[0], ps, PSTAR, info["face_mass_pstar"]),
                                                  (ax_row[1], pm, PMP, info["face_mass_pmp"])):
                ax.scatter(atoms[:, 0], atoms[:, 1], s=3 + 120 * w / w.max(), color=c, alpha=0.8, linewidth=0)
                if model.box.ordered:
                    ax.plot([lo[0], hi[0]], [lo[1], hi[1]], color="#c3c2b7", linewidth=0.8)
                ax.set_xlim(lo[0], hi[0])
                ax.set_ylim(lo[1], hi[1])
                ax.set_title(f"{name}, D = 2: {len(w)} atoms, {fm:.0%} on faces", fontsize=8)
                ax.tick_params(labelsize=7)
            label = "exp-decay" if family == "exp_decay" else "square cone"
            ax_row[0].set_ylabel(f"{label}, budget {budget}N\n" + ("ξ2" if family == "exp_decay" else "θ2"), fontsize=9)
            for j, D in enumerate(cdf_Ds):
                ax = ax_row[2 + j]
                model, ps, pm, info = pair(family, budget, D, pool_n)
                infos.append(info)
                m = meta_of(model)
                for (atoms, w), (c, name), fm in ((ps, PSTAR, info["face_mass_pstar"]), (pm, PMP, info["face_mass_pmp"])):
                    x = RP.prior_axis(m, atoms)
                    o = np.argsort(x, kind="stable")
                    ax.step(np.concatenate([[x[o][0]], x[o]]), np.concatenate([[0.0], np.cumsum(w[o]) / w.sum()]),
                            where="post", color=c, linewidth=1.5, label=f"{name}: {len(w)} atoms, {fm:.0%} on faces")
                ax.set_ylim(0, 1)
                lo_x, hi_x = ax.get_xlim()
                ax.set_xlim(min(lo_x, 0.0) - 0.02 * (hi_x - lo_x), hi_x)
                ax.set_title(f"D = {D}", fontsize=9)
                ax.set_xlabel("θ1" if family == "hypercone" else "distance in ξ to the nearest face", fontsize=8)
                ax.tick_params(labelsize=7)
                ax.legend(fontsize=7, frameon=False, loc="lower right")
                ax.grid(axis="y", color="#e1e0d9", linewidth=1)
            for j in range(len(cdf_Ds), 3):
                ax_row[2 + j].set_visible(False)
            print(f"{family} {budget}N done", flush=True)
            r += 1
    fig.savefig(HERE / "priors_pmp.png", dpi=130)
    (HERE / "priors_pmp.json").write_text(json.dumps(infos, indent=1))
    for i in infos:
        print(i)


if __name__ == "__main__":
    main()

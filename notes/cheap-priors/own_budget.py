"""`pmp*_M` against `p*_M` at their own budget `M`, not at `N` (notes/cheap-priors.md, *The worst
case*), for `M = N/10` and `M = N` in the assumed-budget sweep's 15 cells.

Per case: the capacity `C_M` (`p*_M`'s information at `M`; `p*_M` read from tier 1's saved
priors), atom counts (all, and `exp` of the weights' entropy), the information gap
`C_M - I(pmp*_M)`, the worst case `max_theta D(p_theta || m) - C_M` of each prior over a candidate
set (20000 uniform draws, both priors' atoms, and in exp-decay 20000 face draws), and placement:
the distance in noise units at `M` from each `p*` atom to the nearest `pmp*` atom of weight above
`1e-3` (median, and mean under `p*`'s weights). `pmp*_M` is rebuilt by `budget_sweep.build_pmp_M`
and checked against the sweep's record.

Usage: uv run python notes/cheap-priors/own_budget.py  (about 7 min; writes own_budget.json)
"""
import sys, json, math
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "notes" / "cheap-priors"))
import budget_sweep as BS  # noqa: E402
import numpy as np  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
from infomax.mixture import KernelTable  # noqa: E402
from infomax.pref import build_uniform  # noqa: E402

C, SC = BS.C, BS.SC
PRI = REPO / "experiments" / "002-foreign-q-prediction" / "output" / "tier1" / "priors"
which = {0.1: "p*_N/10", 1.0: "p*"}
out = []
for i, cell in enumerate(BS.sweep_cells()):
    model, _ = C._models(cell)
    meta, pri = C.load_priors(PRI / (cell.name.replace("/", "__") + ".npz"))
    sweep = json.loads((BS.OUT / (cell.name.replace("/", "__") + ".json")).read_text())
    for f in (0.1, 1.0):
        M = model.at_budget(model.N * f)
        pmp, info = BS.build_pmp_M(cell, model, f, i, BS.FACTORS.index(f))
        assert info["I_at_M"] == sweep["builds"][f"pmp*_{f:g}N"]["I_at_M"], "not the sweep's build"
        ps_atoms, ps_w, _ = pri[which[f]]
        s = M.sigma_eff
        Yp = M.y(ps_atoms)
        lw_ps = np.log(ps_w / ps_w.sum())
        C_M = float(np.exp(lw_ps) @ KernelTable(Yp, Yp, s).f(lw_ps))
        rng = np.random.default_rng(7)
        cand = [build_uniform(M).sample(20000, rng), ps_atoms, pmp.atoms]
        if M.family == "exp_decay":
            cand.append(SC.face_draws(M, 20000, rng)[0])
        Yc = M.y(np.concatenate(cand))
        lw_pm = np.log(pmp.weights)
        Ym = M.y(pmp.atoms)
        worst_ps = float(np.max(KernelTable(Yc, Yp, s).f(lw_ps)))
        worst_pm = float(np.max(KernelTable(Yc, Ym, s).f(lw_pm)))
        H = lambda w: float(np.exp(-np.sum(w[w > 0] * np.log(w[w > 0]))))  # noqa: E731
        w_ps = ps_w / ps_w.sum()
        d, _ = cKDTree(Ym[pmp.weights > 1e-3] / s).query(Yp / s)
        out.append({"cell": cell.name, "f": f, "C_M_bits": C_M / math.log(2), "K_pstar": int(len(w_ps)),
                    "eff_pstar": H(w_ps), "K_pmp": int(len(pmp.weights)), "n_pmp_1e-3": int(np.sum(pmp.weights > 1e-3)),
                    "eff_pmp": H(pmp.weights), "I_gap": C_M - info["I_at_M"],
                    "worst_excess_pstar": worst_ps - C_M, "worst_excess_pmp": worst_pm - C_M,
                    "placement_median": float(np.median(d)), "placement_mass_weighted": float(w_ps @ d)})
        r = out[-1]
        print(f"{cell.name:24s} M={f:g}N C_M={r['C_M_bits']:.2f} bits  p* {r['K_pstar']:3d} atoms (eff {r['eff_pstar']:.1f})  "
              f"pmp* {r['n_pmp_1e-3']:3d} (eff {r['eff_pmp']:.1f})  I gap {r['I_gap']:.3f}  worst excess p* {r['worst_excess_pstar']:+.3f} "
              f"pmp* {r['worst_excess_pmp']:+.3f}  placement {r['placement_mass_weighted']:.2f}", flush=True)
Path(__file__).with_name("own_budget.json").write_text(json.dumps(out, indent=1))

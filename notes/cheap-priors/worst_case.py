"""Where `pmp*`'s worst case comes from (notes/cheap-priors.md, *The worst case*): Blahut–Arimoto
rounds, or the support. Same cases, `pmp*_M` and `C_M` as `own_budget.py`.

Per case: the worst case `max D(p_theta || m) - C_M` over the net's own states and over the
candidate set without them (20000 uniform draws, `p*_M`'s atoms, in exp-decay 20000 face draws),
with the weights after the 30 rounds `pmp*` uses and after 1000; and the information gap after
1000. On a converged net every supported state has divergence equal to the net's own
information, so the on-net worst case after 1000 rounds is minus the information gap.

Usage: uv run python notes/cheap-priors/worst_case.py  (about 13 min; writes worst_case.json)
"""
import sys, json, math
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "notes" / "cheap-priors"))
import budget_sweep as BS  # noqa: E402
import numpy as np  # noqa: E402
from infomax.mixture import KernelTable  # noqa: E402
from infomax.pref import build_uniform  # noqa: E402

C, SC = BS.C, BS.SC
PRI = REPO / "experiments" / "002-foreign-q-prediction" / "output" / "tier1" / "priors"
which = {0.1: "p*_N/10", 1.0: "p*"}
out = []
for i, cell in enumerate(BS.sweep_cells()):
    model, _ = C._models(cell)
    _, pri = C.load_priors(PRI / (cell.name.replace("/", "__") + ".npz"))
    for f in (0.1, 1.0):
        M = model.at_budget(model.N * f)
        s = M.sigma_eff
        pmp, info = BS.build_pmp_M(cell, model, f, i, BS.FACTORS.index(f))
        ps_atoms, ps_w, _ = pri[which[f]]
        Yp = M.y(ps_atoms)
        lw_ps = np.log(ps_w / ps_w.sum())
        C_M = float(np.exp(lw_ps) @ KernelTable(Yp, Yp, s).f(lw_ps))
        Ym = M.y(pmp.atoms)
        tab = KernelTable(Ym, Ym, s)
        logw = np.full(Ym.shape[0], -math.log(Ym.shape[0]))
        for k in range(1000):  # the same BA as build_pmp_M, run on
            fv = tab.f(logw)
            logw = logw + fv - np.logaddexp.reduce(logw + fv)
            if k == 29:
                assert np.allclose(np.exp(logw), pmp.weights)
        rng = np.random.default_rng(7)
        cand = [build_uniform(M).sample(20000, rng), ps_atoms]
        if M.family == "exp_decay":
            cand.append(SC.face_draws(M, 20000, rng)[0])
        Yc = M.y(np.concatenate(cand))
        on30 = float(np.max(tab.f(np.log(pmp.weights)))) - C_M
        off30 = float(np.max(KernelTable(Yc, Ym, s).f(np.log(pmp.weights)))) - C_M
        I1000 = float(np.exp(logw) @ tab.f(logw))
        on1000 = float(np.max(tab.f(logw))) - C_M
        off1000 = float(np.max(KernelTable(Yc, Ym, s).f(logw))) - C_M
        r = {"cell": cell.name, "f": f, "on_net_30": on30, "off_net_30": off30, "I_gap_1000": C_M - I1000,
             "on_net_1000": on1000, "off_net_1000": off1000}
        out.append(r)
        print(f"{cell.name:24s} M={f:g}N  30 rounds: worst on net {on30:+.3f}, off {off30:+.3f}  |  1000 rounds: I gap {C_M - I1000:.3f}, "
              f"worst on net {on1000:+.3f}, off {off1000:+.3f}", flush=True)
Path(__file__).with_name("worst_case.json").write_text(json.dumps(out, indent=1))

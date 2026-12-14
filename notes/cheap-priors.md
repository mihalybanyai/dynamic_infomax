# Cheap priors that do what `p*` does

**What this claims.** A cheap construction, the *packing prior* `pmp*`, comes within 0.03 nats
of `p*`'s information in exp-decay at every `D` tried up to 26, and within 0.08 in the cone (up
to `D = 6`, and at ten times the budget). It is `p*`'s own algorithm on a coarse support: a pool of states on Θ's
faces and of fitted simulations, thinned to one state per noise unit, then 30
[Blahut–Arimoto](../GLOSSARY.md#blahut-arimoto-algorithm) rounds. It takes seconds to minutes
where `p*` takes up to two hours, and it assumes what `p*`'s solver assumes: that Θ's faces are
known. It matches `p*`'s average, not its [minimax](../GLOSSARY.md#minimax) guarantee: under
`pmp*` some states lose up to 0.7 nats more than the capacity (median over cells 0.23),
under `p*` none more than 0.03
(*The worst case*). Mass on faces alone does not do it (Jeffreys collapsed onto faces does worse than
Jeffreys). With the cheap `p*`, an assumed-budget sweep shows the true budget is the minimax
choice: a larger one gains about 0.06 nats on average and loses up to 0.36 in the worst row.
**Shelved** (MB, 2026-12-03): spec 002's implementation round closed without `pmp*`. This note
and its open questions now belong to the
[algorithmic proto-spec](proto-specs/algorithmic-infomax.md) (MB, 2026-12-13).

*Origin: MB's questions in chat, 2026-11-30, after spec 002's priors figures: what does
discreteness buy, and is there a dumb algorithm that puts mass on faces cheaply and comes close
to `p*` and `p_proj`? Then: its scaling with `D`, its structure, and where the faces come from.
Claude's work; not yet reviewed by MB.*

## The two cheap algorithms

**The packing prior `pmp*`.** Inputs: the forward map `y(θ)`, Θ's faces, the noise at the
budget `σ_eff = σ/√N`, and a fitter (maximum likelihood within Θ).
1. *Pool.* Uniform draws in Θ, each noised at `σ_eff` and fitted (data beyond a face fit onto
   it); in exp-decay, half the pool is instead drawn directly on Θ's faces (*Where the pool's
   faces come from*).
2. *Packing.* Visit the pool, faces first and fewest distinct values first, and keep a state
   whose prediction lies at least one noise unit (`σ_eff`) from every kept state's prediction.
   The kept states are a net at the resolution: every pooled state lies within one noise unit
   of one.
3. *Weights.* 30 Blahut–Arimoto rounds on the net: each atom's weight times `exp` of the
   information it carries against the current mixture. Atoms never move; BA only reweights.

The net counts distinguishable states at the budget. That is a discretised Jeffreys (the Fisher
metric is this data-space distance at small scale), stopped at the resolution instead of taking
the limit. It needs neither Jeffreys nor the metric; the fits use the Jacobian.

**One importance round of `p_proj`'s sampler (`one_U`).** The target is `p_proj`, the law of
the fitted `θ̂(X)` when `X` follows the NML distribution, `∝ max_θ p(x|θ)`. Proposal: uniform
draws in Θ pushed through the model with noise, so the proposal's density of `x` is the finite
mixture over those draws, exactly computable. Weight: the fitted likelihood over that density.
The output is the weighted cloud of fitted states.

## Tier 0, `D ≤ 4`: the candidates against each other

![Largest mismatch outside p*'s world against D](cheap-priors/tails_tier0.png)

Tier 0's 12 cells of spec 002, with their own cast, rows and draws from the runner's code (the
tier-0 priors score bit for bit as in `output/tier0`). Every candidate is scored on the same
500 draws per row, so its gap to `p*` is paired. The tail is the largest mismatch over the rows
outside `p*`'s world; at `D = 4`, in nats:

| Prior | exp-decay | square cone | fall-off cone |
|---|---|---|---|
| `p*` | 1.44 | 0.58 | 0.73 |
| `pmp*` (uniform pool) | **1.34** | **0.58** | **0.72** |
| `pmp*`'s net, equal weights | 1.57 | 0.87 | 0.85 |
| `one_U` | 1.55 | 0.58 | 0.81 |
| `p_proj` | 1.59 | 0.58 | 0.84 |
| the uniform, collapsed onto faces | 1.38 | 0.72 | 0.69 |
| Jeffreys, eigenvalues floored | 2.12 | 0.70 | 0.67 |
| Jeffreys, collapsed onto faces | 2.78 | 1.62 | **5.36** |
| Jeffreys | 3.72 | 1.56 | 4.08 |

Monte-Carlo errors are 0.02–0.1 nats and the clouds carry 0.02–0.17 of build noise (spec 002
§6.4, item 3): differences under about 0.15 are not read.
1. **Faces are not the point.** Jeffreys collapsed onto faces has 97–100% of its mass there and
   does worse than Jeffreys: it keeps Jeffreys' tilt along the resolvable axis.
2. **The support and the weights both matter.** With equal weights the same net loses 0.3 nats
   in the square cone. A net twice as coarse cannot be rescued by the weights.
3. **A floor is not a collapse.** Flooring Jeffreys' metric fixes the cones, where an unresolved
   direction spans the whole cross-section, but not exp-decay, where the unresolved region is
   a thin layer near a face that should hold one state's worth of mass.
4. **One round of `p_proj`'s sampler suffices from the uniform** (at an effective sample size as
   low as 2%), but not from Jeffreys, which starves the thin end that one round cannot restore.

Script [`score_cheap_priors.py`](cheap-priors/score_cheap_priors.py), summary
[`summarise.py`](cheap-priors/summarise.py), results `cheap-priors/results_tier0.json`: 5 min.

## Scaling with `D` and with the budget

![Cost, information short of C_N, and loss in p*'s own world, against D](cheap-priors/scaling.png)

`p*`'s information `C_N` comes from its builds, at exp-decay `D = 11` from the approved eye
test (4.90 bits), and at `D = 26` from A&M's Fig. 5 read by eye (4.93 ± 0.05 bits)
[read: A&M Fig. 5]. The loss in `p*`'s world and the gap in the uniform's are paired, on 500
draws. Build times are on the shared laptop beside other runs: orders of magnitude only.

| Case | `D` | atoms | `pmp*` | `p*` | `C_N − I` (nats) | loss in `p*`'s world |
|---|---|---|---|---|---|---|
| exp-decay, `N` | 1 / 4 / 7 | 40 / 201 / 216 | 2 / 11 / 18 s | 2 / 18 / 405 s | 0.001 / 0.007 / 0.024 | 0.000 / 0.000 / 0.008 |
| | 11 / 26 | 235 / 215 | 23 / 42 s | — | 0.016 / 0.032 | — |
| exp-decay, `10N` | 2 / 3 / 4 | 973 / 1811 / 2321 | 19 / 155 / 294 s | 342 / 6127 / 5964 s | 0.003 / 0.008 / 0.011 | −0.006 / −0.002 / 0.011 |
| square cone, `N` | 2 / 4 / 6 | 45 / 89 / 195 | 3 / 5 / 16 s | 15 / 23 / 7361 s | 0.037 / 0.027 / 0.043 | 0.043 / 0.012 / 0.017 |
| | 8 | 460 | 79 s | — | — | — |
| square cone, `10N` | 2 / 3 / 4 | 257 / 626 / 1639 | 10 / 15 / 129 s | 4 / 42 / 1537 s | 0.025 / 0.060 / 0.079 | 0.009 / 0.029 / 0.048 |

Exp-decay uses the face-seeded pool and the cone the uniform one. The paired gap in the
uniform's world stays within 0.04 nats in every case.
- **Precision does not drift with `D`** once the pool covers the faces: at `D = 26`, 4.88 bits
  against A&M's 4.93, within the figure's reading error.
- **Cost follows the net's size, not `D`.** In exp-decay the net stays near 200 atoms from
  `D = 4` to 26 and the cost is the pool's fits (42 s at `D = 26`); in the cone the net grows
  with `D` (460 at `D = 8`) and Blahut–Arimoto takes over. Ten times the budget means 1000–2300
  atoms and up to 5 min, against 1.7 h for `p*`, which stopped at its round cap.
- **With the uniform pool alone, exp-decay drifts:** `C_N − I` = 0.13, 0.30, 0.52, 0.87 at
  `D = 4`, 7, 11, 26, and the loss in `p*`'s world reaches 8 nats at `D = 6`. The pool misses the
  faces of high codimension that `p*` uses (*Where the pool's faces come from*).

Script [`scaling.py`](cheap-priors/scaling.py); results `cheap-priors/results_scaling.json`
(uniform pool) and `results_scaling_face.json` (face-seeded); figures
[`figures.py`](cheap-priors/figures.py).

**`p_proj` at fine budgets.** At ten times the budget, exp-decay `D = 3` and 4
([`fine_resolution.py`](cheap-priors/fine_resolution.py)), `p_proj`'s cloud loses 14 and 18
nats in `p*`'s world, although its sampler meets its sample-size target and warns of nothing.
At `D = 3`, 5% of `p*`'s mass sits at and near the corner where all rates vanish (`ξ = (1, 1, 1)`), up to 28
noise units from any state of the cloud. The sampler's defensive part is Jeffreys, whose
density vanishes where rates coincide, so importance sampling never visits the corner [guess].
This matters for spec 002's tier 2 at fine budgets.

## How much of `p*`'s structure it keeps

![p* and pmp* over Theta at D = 2, and their mass along the co-volume gradient](cheap-priors/priors_pmp.png)

At `D = 2`, `pmp*` reproduces exp-decay's face structure: atoms on the coinciding-rates diagonal
and on the edges, 85% on faces against `p*`'s 87% at the base budget, and 50% against 51% at ten
times it. From `D = 3`, both put 92–100% of their mass on faces. In the cone, along `θ1`, the two
cumulative curves lie on top of each other at every `D` and both budgets. The visible difference
is the cone at `D = 2`, where `pmp*` keeps a few heavy atoms inside the cross-section (78% on
faces against 100%). The cross-section is below the resolution there, so to the score these sit
where `p*`'s face atoms sit. Every `p*` atom has a `pmp*` atom within 0.34–0.63 noise units at
the median and 0.63–0.87 at the 90th percentile (`priors_pmp.json`, from
[`priors_pmp.py`](cheap-priors/priors_pmp.py)). `pmp*` is `p*` coarse-grained at the
resolution: the same faces and the same profile, with atom positions free within a noise unit.

## The worst case

`p*`'s defining property is a guarantee: no state's divergence from its mixture `m`,
`D(p_θ‖m)`, exceeds the capacity `C` (the
[redundancy–capacity theorem](../GLOSSARY.md#redundancy-capacity-theorem)), so no nature makes
it lose more than `C`. The other sections score averages, over natures' draws or over the prior
itself. Here `pmp*_M` is compared with `p*_M` at their own budget `M`, and the worst case
`max_θ D(p_θ‖m) − C_M` is taken over a candidate set (20 000 uniform draws, both priors' atoms,
and in exp-decay 20 000 face draws), in the 15 cells of *The assumed budget* below:

| | `M = N/10` | `M = N` |
|---|---|---|
| atoms of `p*_M` (capacity) | 15–42 (2.3–2.7 bits) | 96–210 (3.8–4.8 bits) |
| information gap `C_M − I(pmp*_M)`, median (max) | 0.04 (0.08) | 0.02 (0.04) |
| `p*` atom to nearest `pmp*` atom, noise units at `M`, mean | 0.23–0.53 | 0.34–0.50 |
| worst case of `p*_M` | ≤ 0.03 | ≤ 0.03 |
| worst case of `pmp*_M`, median (range) | 0.24 (0.04–0.57) | 0.23 (0.10–0.69) |

1. **`pmp*` matches `p*`'s average, not its worst case.** Its information is within 0.08 nats of
   the capacity, but some states sit up to 0.69 nats above it, where `p*` keeps every state
   within 0.03. The atoms are in `p*`'s regions, not at its spots (the figure above).
2. **The cause is the support, not the weights.** After 1000 Blahut–Arimoto rounds instead of
   30, no state on the net exceeds the net's own information, as convergence requires, and the
   worst case off the net moves by at most 0.02. The states it misses lie between or beyond the
   net's atoms. The scale fits the net's covering radius of one noise unit: a state `d` noise
   units from an isolated atom of weight `w` has divergence `−log w + d²/2`, half a nat above
   the atom's at `d = 1` [guess][^hole].
3. **Few atoms are no worse at their own budget.** At `N/10` the information gap is about twice
   that at `N` and the worst case is the same. The large gap at `N/10` in *The assumed budget*
   comes from scoring at `N`: an atom 0.4 noise units off at `N/10` is 1.3 off at `N`, where
   `R_N` resolves it. Worlds of 2–5 atoms, below these cells' 15, are untested (*Open*).

The averages in the other sections stand: a nature spreads over many states and so averages
over the holes, and at `N` and `10N` the sweep's `pmp*_M` agree with the real `p*_M`. What `pmp*` lacks
is the guarantee. Scripts [`own_budget.py`](cheap-priors/own_budget.py) (7 min) and
[`worst_case.py`](cheap-priors/worst_case.py) (13 min), results `own_budget.json` and
`worst_case.json`.

## The assumed budget

Cheap `p*` makes a question answerable that spec 002 could only sample at three points: what
budget should a prior assume? `pmp*_M` is built for `M = N/10, N/3, N, 3N, 10N, 30N` and scored
at the true budget `N` on every row of tier 1, on tier 1's own draws (whose `R_N` it reproduces
bit for bit), in the 15 base, nested and curvature cells at `D = 2`–4. Jeffreys stands for
`M = ∞`. At `N` and `10N`, `pmp*_M` lies within 0.007 and 0.003 nats of the real `p*_M` at the
median (worst 0.11, 0.05); at `N/10` it does not (median 0.58): its atoms, placed to within
0.4 noise units at `N/10`, are 1.3 units off at `N`, which `R_N` resolves (*The worst case*).
That side rests on the real `p*_{N/10}` too, which agrees.

![The gap to p* against the assumed budget, per cell kind and group of natures](cheap-priors/budget_sweep.png)

Over the 69 rows where no candidate is at home (rows in the worlds of `p*`, `p*_{N/10}`,
`p*_{10N}` and Jeffreys set aside), the gap to `p*` in nats:

| `M / N` | 0.1 | 0.3 | 1 | 3 | 10 | 30 | ∞ (Jeffreys) |
|---|---|---|---|---|---|---|---|
| mean | +0.94 | +0.24 | 0.00 | **−0.06** | **−0.06** | −0.05 | +0.43 |
| worst | +2.42 | +0.72 | **+0.03** | +0.16 | +0.36 | +0.53 | +3.94 |
| rows where best | 0 | 2 | 11 | 28 | 5 | 5 | 18 |

1. **The true budget is the minimax choice.** It has the smallest worst case, as `p*`'s
   construction promises. A larger assumed budget buys about 0.06 nats on average and pays up
   to 0.16 (`3N`) or 0.36 (`10N`) in the worst row.
2. **Under-budgeting costs far more than over-budgeting.** A factor of three below costs 0.24 on
   average and 0.72 at worst; a factor of three above gains 0.06 on average.
3. **The best budget depends on where the nature leans.** Natures that lean to the high
   co-volume side want more budget, up to Jeffreys: `p_lat`'s world (−0.60 at `∞`), the cone's
   thick half (−0.48). Natures on the thin side want the true budget: the thin half (+0.16 at
   `10N`, +2.0 at `∞`), the vertex, few rates. The uniform's and `p_proj`'s worlds sit near
   `3N`, with gains under 0.07.

This answers why `p*_{10N}` beats `p*` in 70 of spec 002's 120 rows. Inflating the budget moves
the hedge toward Jeffreys' bet on the high co-volume side. It wins where nature leans that way
and loses where it leans the other way. `p*` takes no side, and that is its worst-case
guarantee. Two caveats. At `30N` the pool is not saturated: half of it finds 83–97% as many
atoms as all of it, so `30N` is slightly understated. And the counts are over this panel of
natures, not prevalences.

Script [`budget_sweep.py`](cheap-priors/budget_sweep.py), results `cheap-priors/budget_sweep/`,
summary and figure [`summarise_sweep.py`](cheap-priors/summarise_sweep.py). Two workers, 1.7 h
of wall time; the costliest cell, exp-decay `D = 4`, took 52 min, 38 of them on its `30N` net
of 9047 atoms.

## Where the pool's faces come from

`p*` puts its mass on Θ's faces wherever a direction is unresolved, so the pool must cover them
at the resolution. There are two ways to get candidates there.
- **From the fits, with no knowledge of the boundary.** Data beyond a face fit onto it, so the
  fits find every face within the noise's reach. That sufficed in the cones and in exp-decay at
  low `D`. It fails where `p*`'s faces have high codimension, many rates coinciding at once,
  which a single noisy fit almost never reaches.
- **From a description of the boundary, cheap once known.** The cone's Θ is a box: a face is
  some coordinates at 0 or at their maximum, `3^D` faces. Exp-decay's ordered cube is a simplex
  in the gaps between successive `ξ`: a face is some gaps at zero, `2^(D+1)` faces (a rate at an
  edge, or rates coinciding). Choose the active constraints and draw uniformly within the face:
  no model evaluation, under a second for 4000 states. The packing thins the pool, so the pool
  needs to cover each face, not weight it.

**Why this is not trivial in general.** That the faces are known is a property of the
parametrisation, not of the method. A&M's exp-decay is compactified so that Θ's faces are the
model's degenerate limits: `ξ = e^{−k}`, and the ordering comes from the rates' exchange
symmetry. Those limits are a property of the likelihood, where the model manifold thins to a
lower-dimensional one, but not one a user or an agent can read off quickly. In log-rates on
`ℝ^D` they sit at infinity, and without the ordering, coinciding rates is an interior
hyperplane. Finding them is a computation of its own; the manifold boundary approximation
method follows geodesics to the edges [recalled: Transtrum & Qiu 2014][^mbam]. So the cheap `p*`
is cheap given a parametrisation whose faces are the model's limits. Without one it inherits the
fits' reach, which shrinks as the faces' codimension grows, as the uniform pool's drift shows.

`p*`'s own construction assumes the same. Spec 002's candidate sets are seeded with Θ's faces,
and the atomic path enumerates them and covers them first, lowest dimension first [read:
`src/infomax/pstar.py`, module docstring and `_faces`]. The face-seeded pool brings the packing
prior to parity with `p*` in what it assumes; it adds no new requirement.

## What this says about `p*`

The averages, the score and `p*`'s own information, see two things: a support covering, at
the resolution, the faces and regions `p*` uses, and capacity weights on it. A net at one noise
unit gives the first cheaply, given the faces, and 30 Blahut–Arimoto rounds give the second.
What makes `p*` expensive is the fine candidate set at half a
[Fisher length](../GLOSSARY.md#fisher-length) and the solver's convergence on it. On these
models that buys under 0.03 nats of information in exp-decay and under 0.08 in the cone, and
up to 0.7 nats of worst case: the averages need atoms in the right regions, the guarantee needs
them at the right spots. Discreteness itself buys nothing the averages can see; the net is
discrete only because Blahut–Arimoto works on a finite support.

## Open

- **The cone with a face-seeded pool**: its faces are a box's, trivial to draw; whether that
  closes the cone's 0.03–0.08 nats as it closed exp-decay's drift.
- **Placement.** Cheap ways to flatten the worst case (*The worst case*), each paying with
  something else:
  - a finer or more regular net (`p*`'s candidates are half a Fisher length apart, the net's
    one noise unit): atoms, about `2^d` times as many for faces of dimension `d`;
  - adding the worst states and re-weighting (`p*`'s atomic path in miniature): evaluations,
    and it fixes only the holes its sample hits;
  - blurring the atoms: average information and discreteness. If it flattens the worst case
    cheaply, the guarantee does not need discreteness: the open half of the question that
    started this note;
  - moving atoms uphill in `f(θ) = D(p_θ‖m)`, the one that moves a few atoms rather than adding
    many (MB's direction).
- **The uphill mover.** The slope is free in data space:
  `∇_y f = (y − E_z[ȳ(y + σz)])/σ²`, with `ȳ(x)` the posterior mean of the atoms' predictions
  given data `x`, which the quadrature for `f` already computes. It is a repulsion from the
  neighbours, weighted by their responsibilities, of range about one noise unit; `p*`'s
  optimality conditions read as force balance on the prediction surface, with Θ's faces as
  walls. Back to θ, from least to most dumb: the fitter `pmp*` already uses (a Gauss–Newton,
  natural-gradient step that keeps atoms on faces), a secant Jacobian from neighbouring pool
  states, or random moves kept when `f` rises (wasteful in sloppy models, where equal steps in θ
  differ by orders of magnitude in prediction). Move by `∇f`, not by `∇I = w_j ∇f`, so that
  atoms of zero weight drift into the holes. Its costs: no new atoms (the cone's net has about
  half `p*`'s), tens of rounds [guess], local equilibria. It is close to a particle
  Blahut–Arimoto [recalled: Dauwels 2005][^dauwels]. Test: the fitter and random-move versions on
  *The worst case*'s 30 cases, with its certificate and timings; minutes.
- **Worlds of 2–5 atoms**, the low budgets where objects or categories would emerge:
  discreteness is above the resolution there, and `p*` is presumably cheap there itself
  [guess], settled by timing a `p*` build at `N/100` in a sweep cell. If so, the cheap
  approximation is needed only where it works.
- **A model whose parametrisation hides its limits**, such as exp-decay in log-rates without the
  ordering: how much the fits alone recover, and what finding the limits costs.
- **`one_U`'s source dependence**: its success may borrow from the uniform frame, as `one_J`'s
  failure shows one round keeps the source's imprint; the curvature cells would test it.
- **`p_proj`'s missed corner at fine budgets**, for spec 002's tier 2: a defensive part that
  covers the faces (as the face-seeded pool does) would test the guess above.

[^hole]: Settled by locating the worst states and measuring their distance to the net. The
    formula is `D(p_θ‖w p_j) = −log w + d²/2` for two Gaussians of equal noise, the other atoms
    neglected; neighbours lower it.

[^dauwels]: Settled by reading Dauwels 2005, "Numerical computation of the capacity of
    continuous memoryless channels", which is not in `resources/`: whether it moves particles
    by gradient steps alternated with the weights' update.

[^mbam]: Settled by reading Transtrum & Qiu 2014 ("Model reduction by manifold boundaries",
    *PRL*), which is not in `resources/` or the literature map, or Quinn et al. 2023's account of
    model reduction (`literature/machta-sloppy-models.md`). The claim used here is only that a
    model's limits take a computation to find when its parametrisation does not expose them.

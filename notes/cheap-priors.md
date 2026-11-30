# Cheap priors that do what `p*` does

**What this claims.** Two cheap priors match `p*` on the score on tier 0's cells, in seconds
and without computing Jeffreys. One is `p*`'s own algorithm on a coarse support: a greedy
packing at the noise level plus 30 [Blahut–Arimoto](../GLOSSARY.md#blahut-arimoto-algorithm)
rounds. The other is one importance round of `p_proj`'s sampler. Putting mass on faces is
not what makes them work: Jeffreys collapsed onto faces does worse than Jeffreys.
**To decide (MB):** whether to try these at the fine-resolution cells, where `p*` takes
hours, before spec 002's tier 2.

*Origin: MB's questions in chat, 2026-11-30, after the priors figures of spec 002's report:
what does discreteness buy, and is there a dumb algorithm that puts mass on faces cheaply and
comes close to `p*` and `p_proj`? Claude's work; not yet reviewed by MB.*

## The candidates

`p*` has a support of about one atom per distinguishable state at the budget, and weights
that equalise each atom's information. Where a direction is below resolution, the support
collapses onto the faces of `Θ` as a consequence. Each candidate keeps part of that.

| Candidate | Support | Weights | Needs |
|---|---|---|---|
| `floorJ` | smooth | Jeffreys, the Fisher metric's eigenvalues floored at one state across the box | the metric |
| `projJ` | Jeffreys' draws, noised and fitted: collapsed onto faces | Jeffreys' | Jeffreys, fits |
| `projU` | the same from the uniform | the frame's | fits |
| `one_J`, `one_U` | one importance round of `p_proj`'s sampler from Jeffreys or the uniform | toward `p_proj`'s | fits (and Jeffreys for `one_J`) |
| `pack1`, `pack2` | a greedy packing of `projU`'s states, predictions at least 1 or 2 noise units apart | equal | fits, the forward map |
| `pack1+BA30`, `pack2+BA30` | that packing | 30 Blahut–Arimoto rounds: `p*` on that support | the same |

The packing is the only new object. It visits a pool of states in random order and keeps a
state whose prediction lies at least `δ·σ/√N` from every kept state's prediction. It counts
distinguishable states at the budget, which is a discretised Jeffreys (the Fisher metric is
this data-space distance at small scale), stopped at the resolution instead of taking the
limit. Its pool is not metric-free: the fits start from a Fisher-spaced seed net and use the
Jacobian.

## Method

Tier 0's 12 cells of spec 002 (exp-decay, the square cone and the fall-off cone, `D = 1`–4),
with their own cast, rows and draws from the runner's code. The tier-0 priors score bit for
bit as in `output/tier0` (asserted). `p_proj` is tier 1's cloud for the cell. Every
candidate is scored on the same 500 draws per row, so its gap to `p*` is paired. Script and
seeds: [`cheap-priors/score_cheap_priors.py`](cheap-priors/score_cheap_priors.py); results
in `cheap-priors/results_tier0.json`; summary by
[`cheap-priors/summarise.py`](cheap-priors/summarise.py). All 12 cells took 5 min.

Two measures, on `R_N`:
- **Tail:** the largest mismatch over the rows outside `p*`'s world (Jeffreys', the uniform's
  and the log-normal's worlds, the nested and stress natures). These are tier 0's natures
  only, fewer than tier 1's.
- **Distance to `p*`:** the mismatch in `p*`'s own world, `D(m_{p*} ‖ m_π)`.

## Results

At `D = 1` every candidate's tail lies within 0.1 nats of `p*`'s. From `D = 2` they separate,
and `D = 4` is the test. The tail in nats:

| Prior | exp-decay | square cone | fall-off cone | build at `D = 4` |
|---|---|---|---|---|
| `p*` | 1.44 | 0.58 | 0.73 | 16–23 s at this budget[^cost] |
| `p_proj` | 1.59 | 0.58 | 0.84 | about 60 s |
| `pack1+BA30` | **1.34** | **0.58** | **0.72** | 0.2–2.5 s after the pool (4–15 s) |
| `one_U` | 1.55 | 0.58 | 0.81 | 5–15 s |
| `projU` | 1.38 | 0.72 | 0.69 | 4–15 s |
| `pack1` (equal weights) | 1.57 | 0.87 | 0.85 | 0.1 s after the pool |
| `pack2+BA30` | 1.53 | 0.73 | 0.72 | |
| `floorJ` | 2.12 | 0.70 | 0.67 | under 0.1 s |
| `one_J` | 1.97 | 0.56 | 1.77 | 4–16 s |
| `projJ` | 2.78 | 1.62 | **5.36** | 4–16 s |
| Jeffreys | 3.72 | 1.56 | 4.08 | |
| `p_U` | 1.58 | 0.71 | 0.68 | |

Monte-Carlo errors on these mismatches are 0.02–0.1 nats, and the clouds carry build noise of
0.02–0.17 (spec 002 §6.4, item 3), so differences under about 0.15 are not read.

**What the table shows.**
1. **Faces are not the point.** `projJ` has 97–100% of its mass on faces and still does worse
   than Jeffreys: 5.36 against 4.08 on the fall-off cone's thin nature. It collapses
   Jeffreys onto faces but keeps Jeffreys' weighting along the resolvable axis, the co-volume
   tilt.
2. **`p*` is a resolution-scale support plus capacity weights.** `pack1+BA30` matches `p*`'s
   tail in every cell kind and its paired gaps to `p*` sit within 0.1 nats. Both parts
   matter. With equal weights the same support loses 0.3 nats in the square cone. A support
   twice as coarse (`pack2`) cannot be rescued by the weights.
3. **One importance round of `p_proj`'s sampler is enough, from the right source.** `one_U`
   matches `p_proj` in every cell (to `p*` within 0.03 nats in the cones) at an effective
   sample size as low as 2%. From Jeffreys (`one_J`) one round fails at `D = 4` in exp-decay
   and the fall-off cone, since Jeffreys starves the thin end and one round cannot restore it.
4. **A floor is not a collapse.** `floorJ` matches `p_U` in the cones, where an unresolved
   direction spans the whole cross-section. It fails in exp-decay (2.12 against 1.44), where
   the unresolved region is a thin layer near a face that should hold one state's worth of
   mass. A floor gives the layer mass in proportion to its thickness.
5. **Close in the tail is not close in `p*`'s world.** At exp-decay `D = 3`–4, `pack1+BA30`
   lies 0.2–1.2 nats from `p*`'s predictive in `p*`'s own world, while `p_proj` lies within
   0.06. It matches `p*` on foreign natures, which is what the spec scores, but not `p*`
   itself.

## What this says about `p*`

The score sees two things in `p*`: where its support sits at the resolution scale, and the
capacity weights on it. Discreteness, the faces as such, and the fine candidate set that
makes `p*` expensive add little on tier 0's cells. A packing at the noise level gives the
support in a fraction of a second, without Jeffreys or the metric (up to the pool's fits),
and 30 Blahut–Arimoto rounds give the weights. That is `p*`'s own construction on a far
cheaper support. The open question is whether that holds at fine resolution, where `p*`
stops at the round cap after hours (spec 002, `p*_{10N}`)[^fine].

## Open

- The fine-resolution cells: `pack1+BA30` and `one_U` against `p*_{10N}` at tier 1's cells,
  where `p*` costs up to 6000 s[^fine].
- The source dependence of `one_U`: its success may be borrowed from the uniform frame,
  as `one_J`'s failure shows a single round keeps the source's imprint. The curvature cells,
  where the uniform frame is worse, would test it.
- A metric-free pool: a derivative-free fit, or snapping a state onto a face when that moves
  its prediction by less than `δ` noise units.
- `δ` itself: `p*` sets its spacing by optimisation; a cheap rule is the `δ` that maximises the
  packing's own information.

[^cost]: From the build cache at the cells' own budget. `p*` is cheap there; the hours go to
    `p*_{10N}` at a budget ten times larger.
[^fine]: Settled by building `pack1+BA30` at `σ/√(10N)` on exp-decay `D = 3`, 4 and scoring it
    against `p*_{10N}` on tier 1's rows: minutes for the candidate, against 6000 s for
    `p*_{10N}`.

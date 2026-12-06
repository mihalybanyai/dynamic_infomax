# Red-team review of experiment 002-foreign-q-prediction

Reviewer: red-team sub-agent
Reviewer model (declared identity): Claude Opus 5.5
Effort tier: max (set at spawn by the main agent; not verifiable here)
Roster verified: 2026-12-06
Date: 2026-12-06
Spec version: 4f8d098 (last commit touching the spec; repository HEAD a91ccf0)
Experiment commit: c697da9 (`output/tier2/provenance.json`, `git_head`)
Spec commit(s) reviewed against: 7da1db8 (`provenance.json`, `spec_commit`); the report's `p_proj` reading follows §6.4 as of 4f8d098

Numbers not quoted from `REPORT.md` were recomputed from `output/tier2/results_table.json` and
`output/tier2/priors/*.npz`, using `report.py`'s own reading functions (`prior_readings`,
`summary_counts`, `summary_readings`, `twin_moves`, `_outside_relatives`) and `cell.load_priors`.

## Summary

The computations hold up where they can be checked. Cells at equal `σ/√N` replicate each other
on `R_N` within their errors (the z-scores of their differences have a standard deviation of
0.9–1.25). The cone's nested natures match the closed form for Jeffreys' θ1-marginal. `p*`'s cap
holds (the mean z is about 0 in its own worlds and −1.3 elsewhere), and tier 1's rows repeat bit
for bit. The weakness is in how the results are read. In exp-decay, the realistic family, the
evidence that `p*`'s loss stays flat while Jeffreys' grows comes from one nature, few rates. That
nature sits on `p*`'s own atoms (F1). On the other rows `p*`'s worst case also grows with `D`
(F4). In the cones `p*` cannot be told apart from the uniform prior, and in exp-decay a `p*` built
for ten times the budget does better than `p*` (F3). So the headline's "knowing the budget" is not
what the comparisons isolate. Several Summary statements depend on a tie rule adopted after the
table was seen (F5), or on a row that `report.py` drops (F2). The document checks found only minor
items (m7, m8, m10). The result is not yet evidence for the hypothesis as the Summary states it.
It will be once F1 is settled in the spec and the Summary is restated.

## Findings

### F1: Few rates is largely `p*`'s own world, so exp-decay's trend evidence is self-served [severity: high] [routing: spec-implication]

**Location**: Spec §3.7 ("On the few-rates nature a level lead is expected from the geometry …
so only the trend counts there"). REPORT §4's trend table (few rates: `p*` −2.44 ± 0.09
"supported"). The Summary's exp-decay bullets ("leads by 4.0 nats on few rates" in the window's
box; Jeffreys' worst loss 1.38 → 3.83, reaching 8.55).

**Concern**: Few rates puts all `D` rates at one value inside the observation window, i.e. on the
all-coincident edge with `ξ ∈ [e^{−1}, e^{−0.2}]`. `p*` puts atoms exactly there, which spec §2.3
anticipates ("where `p*` and `p_proj` keep weight"). The saved priors give the size, at face
tolerance 1e-6:

| cell | `p*`'s mass on few rates' support, `D` = 2 / 3 / 4 | `p*`'s few-rates mismatch | −log of that mass |
|---|---|---|---|
| exp-decay base | 0.22 / 0.20 / 0.18 | 1.27 / 1.35 / 1.46 | 1.51 / 1.63 / 1.70 |
| exp-decay `N = 8` | 0.14 / 0.11 / 0.09 | 1.82 / 2.07 / 2.23 | 1.99 / 2.26 / 2.40 |
| window's box | 0.72 / 0.69 / 0.67 | 0.15 / 0.23 / 0.24 | 0.33 / 0.38 / 0.41 |

At `D = 4`, Jeffreys and `p_U` put none of their mass within 0.02 in `ξ` of that edge. Jeffreys'
density vanishes on the edge [read:
spec §4.2, the factor `∏(z_j − z_i)`]. So `p*`'s "flat" trend is the trend of its own mass on the
nature's support, and Jeffreys' steep one is that of a density that is zero there. §3.7 sets the
level aside on these grounds, but the trend is fixed by the same placement. It is not a reading
of how either prior transfers to a foreign nature. The window's box is the spec's control for
this edge lean [read: spec §4.1]. It shows the lean at full strength: two thirds of `p*`'s mass
lies on few rates' support, and `p*` leads by 0.8–4.0 nats there while trailing in 10 of the
other 13 readings. This is the self-sampling failure of §2.5, entered through a nested nature
rather than an own world. Exp-decay's nested natures lie on edges by construction [read: spec
§2.3, footnote *Few rates*], so no nature off `p*`'s support is available there.

**What would resolve it**: Upstream, in §3.7, read few rates with the worlds of `p*` and its
relatives, or report beside each prior's few-rates trend its mass on the nature's support, and
read the trend net of it. The cone's thin half, which `p*` does not favour by placement, then
carries the nested-trend verdict. The report labels few rates accordingly and reads the window's
box as the measured edge lean, not as a lead.

---

### F2: The curvature cells' `p*`-against-`p_ref` reading drops `p_U`'s world, and only that separates it from the reading against the uniform [severity: medium]

**Location**: `report.py`, `PREF_HOME` and `_pref_home` (lines 377–405), used by
`summary_readings` and `pref_readings`. Summary: "Curvature cells: the budget beats the ordering,
where `p_ref` is built and differs from the uniform; against the uniform it splits". §7's
curvature rows (5/1/0, 4/2/0, 6/0/0; median −0.16).

**Concern**: `PREF_HOME` treats `p_U`'s world as `p_ref`'s home whenever the key is `p_ref`.
That is right in the cones with `κ = 1`, where `p_ref = p_U`. The curvature cells build `p_ref`,
yet `p_U`'s world is still dropped. There `p_ref` is within 0.00–0.02 nats of `p_U`, and it beats
`p*` by 0.18–0.28 nats (6–10 errors) at every `D` in both cells. With that row kept, the Summary's
count becomes 7/5/6, identical to the count against `p_U`. The contrast "beats the ordering …
against the uniform it splits" exists only because of the dropped row. `p_ref` also differs from
`p_U` only on the vertex nature, where the built `p_ref` does worse (3.5–4.5 nats against
3.1–3.2).

**What would resolve it**: Exclude `p_U`'s world only where `p_ref` is read off `p_U` (the cones
with `κ = 1`), then regenerate §7 and the Summary's curvature row. A test in
`tests/test_002_report.py` should pin the exclusion per cell kind.

---

### F3: The headline credits "knowing the budget" and "discreteness" with effects the comparisons do not isolate [severity: medium]

**Location**: Summary, "In short" ("Knowing the budget beats Jeffreys in the cones at every
resolution …"). The `p_proj` bullet ("So `p*`'s discreteness buys nothing over the smooth
budget-conscious prior here").

**Concern**: Three points.

- (a) *In the cones the simplest baseline does what `p*` does.* Each of `p*` and `p_U` loses a
  median 0.05 nats in the other's world (0.04–0.08 at the base cell, at most 0.34 at `N = 8`,
  `D = 4`), while Jeffreys loses up to 1.9 nats in those two worlds. The Summary itself calls the
  two tied. Jeffreys' cone losses match the KL to its
  θ1-marginal `∝ θ1^{D−1}` (§4, "θ1 alone"). The square cone's only round-robin row outside
  Jeffreys' world is the uniform's, which at the base cell is within 0.04–0.08 nats of `p*`'s own
  world. So the cone rows measure Jeffreys' tilt against any prior flat in θ1, as §3.5 expects;
  they say nothing about the budget.
- (b) *The true budget is not what wins.* `p*_10N`, built for a wrong budget, beats `p*` in 18 of
  31 exp-decay rows, 12 of 30 cone rows and 8 of 24 curvature rows. `p*` beats it in 4 rows, all
  in the cones.
- (c) *The `p_proj` comparison does not isolate discreteness.* `p_proj` as built is a weighted
  cloud with point masses on the edges [read: spec §2.2]; 22% of its mass sits on the
  all-coincident edge at base `D = 4`. The only budget-conscious prior with neither atoms nor edge
  mass, `p_LN^*`, trails `p*` (15/9/7) and has Jeffreys-like tails. The data show that `p*`'s atoms
  buy nothing over `p_proj`'s edge-weighted cloud, not that discreteness as such buys nothing.

**What would resolve it**: Restate the headline to match what the comparisons isolate. In the
cones, any prior flat in θ1 beats Jeffreys' tilt (`p* ≈ p_U`). In exp-decay at fine resolution, a
capacity prior at a finite build budget beats Jeffreys, and one built for 10× the budget does
better still. `p*`'s atoms add nothing over `p_proj`.

---

### F4: "`p*`'s largest loss is flat in `D`" holds in exp-decay only because few rates holds the maximum [severity: medium]

**Location**: Summary, "In short" ("Jeffreys' worst loss grows with `D` while `p*`'s stays
flat") and "Insurance, the clearest trend". §5's tails table and `tails.png`, exp-decay panel.

**Concern**: In exp-decay, few rates sets every prior's largest loss at `D = 4` (§5's own table).
That is the row of F1. Over the other rows outside the relatives' worlds, `p*`'s largest loss
grows with `D` in every exp-decay cell, and its worst rows are Jeffreys' and the log-normal's
worlds:

| exp-decay cell | `p*`, `D` = 2 → 4 | Jeffreys, `D` = 2 → 4 |
|---|---|---|
| base | 0.84 → 1.09 → 1.25 | 1.16 → 1.40 → 1.69 |
| `σ/√N` = 0.035–0.07 (four cells) | rises 0.43–0.55 | rises 0.68–0.84 |
| `σ = 0.2` | 0.82 → 0.99 → 1.26 | 0.99 → 1.38 → 1.13 |
| window's box (`D` = 1 → 4) | 0.15 → 1.07 | 0.13 → 0.50 |

At base `D = 4` the round-robin maximum (1.25) is within 0.21 nats of few rates' 1.46. The overall
maximum is flat because few rates holds it while the other rows rise beneath it. On those rows
Jeffreys' worst case grows faster than `p*`'s at fine resolution, about as fast at base, and more
slowly at `σ ≥ 0.2` and in the window's box. In the cones the tail result holds, but it is
Jeffreys' θ1 tilt again, and `p_U`'s tail is as flat as `p*`'s (F3a).

**What would resolve it**: State the tails per group (round robin, nested, stress) in §5 and the
Summary. Restate exp-decay insurance as resolution-dependent: `p*`'s worst case is not flat, and
Jeffreys' grows faster only at base resolution or finer.

---

### F5: Several Summary statements hold only under the tie rule adopted after the table was seen [severity: medium]

**Location**: Summary, *How it is read* (a gap counts beyond two errors, a fifth of the larger
loss and 0.05 nats; adopted 2026-12-06, commits 735ca2a and 4865318), and the statements it
carries. `report.py`, `PRACTICAL_RHO` and `PRACTICAL_FLOOR`.

**Concern**: §3.7's rule is "beyond Monte-Carlo error", which `report.py`'s `read` implements as
two errors and which §3, §5 and §10 use. Under it the Summary's readings change:

| Summary statement | under §3.7's two-error rule |
|---|---|
| "At `D = 1`, the control, `p*` leads Jeffreys in no row" | `p*` trails in 30 of 49 rows (0.02–0.23 nats); it leads in 8, all of them the log-normal's world (0.06–0.11) |
| "at taper 0 … nothing to win" | `p*` trails Jeffreys in 6 of 6 rows (0.04–0.09) |
| "`p*` is never behind in the square cone" | behind in 4 rows: the interior stress nature at `D = 2`, `σ/√N < 1` (0.04–0.065, 4–7 errors) |
| "Cones: a tie" with `p_U` | `p_U` leads in 19 of 48 square-cone readings and 7 of 30 in the fall-off cones |
| "`r_N` … practically tied" | Jeffreys leads in 96 of 245 readings, `p*` in 34 (practical rule: 61 and 32) |

On `r_N` it is the 0.05-nat floor, not the one-fifth fraction, that makes the ties: the fraction
alone leaves the strict counts unchanged (34/115/96). In 85% of `r_N` rows both losses are under
0.25 nats, so the floor sets the threshold. The docstring's claim that the fraction reads `r_N`
"on its own scale" does not hold. What the strict reading shows is the premium spec §3.6 (points
1 and 4) predicts: where no co-volume separates the priors, `p*` pays 0.05–0.1 nats.

**What would resolve it**: Give both readings in the Summary where they differ, and state the
`D = 1` and taper-0 controls as magnitudes. Scale the floor with each score's typical loss, or
drop it on `r_N`. Record that the rule was set after the table was seen.

## Minor

- m1 — §3's first table and `budget_value.png` — Both pool the relatives' worlds, which §2.5 and §3.7 read apart. 64 of `p*`'s 113 leads over Jeffreys in §3 come from them (49/12/9 outside). The figure's exp-decay `D = 4` mean `p*` − `p_J` is −0.92 nats with them and −0.38 without, and those −0.38 come from few rates alone (the other four rows average +0.12). — Split both by group, as the Summary does.
- m2 — Summary count tables — They count R_N-replicate cells as separate rows (base and twin; exp-decay `σ = 0.05` and `N = 4`; cone `σ = 0.5` and `N = 4`), and near-duplicate worlds as well (`p_ref[fastest]` ≈ `p_J`, 0.03–0.09 apart; `p_ref[slowest]` ≈ `p_U`, 0.07–0.22). "9 of 31" is 5 base rows and their 4 twin replicates. — Count distinct settings, or say what a row is.
- m3 — Fine-resolution Jeffreys — At exp-decay `N = 8`, `D = 4`, 88% of marginal and 93% of predictive points are thin (CODEGEN_LOG, *Tier 2b's probes*). Their per-point estimate is validated only at `σ = 0.1`, to 0.1 nats (T7(a), `cheap_model`). — Check one fine cell against an independent estimate, or state the limitation. The gaps there (0.3–6 nats) would likely survive.
- m4 — Monte-Carlo errors — They run small: the replicate z spread is 0.92–1.25 here, and 1.23 over the `p*` worlds (CODEGEN_LOG). — Widen the errors by the measured factor, or state it beside `Z_READ`.
- m5 — Builds at one seed — Every replicate shares `p*`'s build, Jeffreys' `D = 4` cloud and `p_ref`'s `D = 4` clouds, so their build noise is never measured; only `p_proj`'s is. — Rebuild Jeffreys' `D = 4` cloud once at another seed and rescore one `D = 4` cell.
- m6 — `tails.png` and §5's table — The row set changes with `D`: `p_ref[stiffest]` exists only at `D = 2`, which makes `p_LN`'s spike to 2.94, and there is no `p_ref` at `D = 1`. This goes against §2.4's fixed-cast trend. — Draw over the natures present at every `D`, or mark the others.
- m7 — Summary, "Insurance" — The word names the tails reading, while the insurance reading of (3.2.3) (`covered_J`) is not computed (§5). — Call it the tails, or say that the (3.2.3) reading is pending.
- m8 — §9 Test results — It cites a fast-suite pass at 2c88065 (2026-11-28). The last full fast and slow pass was on 8d6f7aa's source; the source behind these numbers (69db1ec73125) had only targeted tests and bit-identity gates (the fast suite was stopped unfinished on 2026-12-04, CODEGEN_LOG). — Say so in §9.
- m9 — `cell.py:403` — It writes `box: "full"` for the `exp_decay/matched` rows of `results_table.json`. The report reads cell names, so it is unaffected, but §6.3's key is wrong. — Write the model's box.
- m10 — Status line — `provenance.json`'s `spec_commit` (7da1db8) predates the §6.4 rule (4f8d098) that the report applies to `p_proj`. — Name the spec commit the readings follow.
- m11 — Summary, `p_LN` bullet — "Knowing the frame at the wrong scale does not help" omits the window's box, where `p_LN` beats `p*` in 12 of 16 readings. — Add it.

## What the experiment gets right

The machinery is careful, and the fixes must keep it that way. Draws use common random numbers, so
errors on differences are paired. Cells at equal `σ/√N` serve as built-in replicates, and they
agree. Tiers repeat bit for bit across reruns, with every rerun gated. Every solver build carries
an independent certificate, and the cap check behaves as theory says. The `D = 1` and taper-0
controls are included at all. The report also prints the results that go against `p*` (`p_U`,
`p_ref`, `p*_10N` and `p_proj` beating it) rather than hiding them, and the cone's "θ1 alone"
column ties the numbers to a closed form.

## Bottom line

If the concerns are addressed, a narrower result remains. Jeffreys has natures on which its loss
grows steeply with `D` (the cone's thin half, exp-decay's coincident rates), and `p*` has none
among those tested. In the realistic family, `p*`'s advantage over Jeffreys on foreign natures
depends on resolution, as the report says. That supports the hypothesis's first half at fine
resolution and in the cones. But the cones do not separate the budget from a flat prior, and
exp-decay's trend evidence is self-served until F1 is settled. The secondary aim, that being
budget-conscious is itself the principle at work, is not supported at `D ≤ 4`: the uniform beats
`p*` in exp-decay, a `p*` built for ten times the budget beats `p*`, and `p*`'s atoms add nothing
over `p_proj`.

# Experiment 002 — Foreign-`q` prediction: plan

Runs spec 002 ([`specs/002-foreign-q-prediction.md`](../../specs/002-foreign-q-prediction.md))
in three tiers, core first. Tier 0 gives preliminary results in a few hours on a laptop; the
rest waits for parallelism, a build cache or a larger machine. The spec is the contract; this
file sets only the order of the runs and what each tier needs.

## Question

Does the infomax prior `p*` predict held-out data from a foreign
[nature](../../GLOSSARY.md#nature) better than Jeffreys, on its home score `R_N`, in
high-dimensional sloppy models? Secondarily, do the budget-conscious priors as a family?
(Spec §0.2, §3.7.)

## Hypothesis

`p*` beats Jeffreys away from home on `R_N`, and on the nested natures its loss grows more
slowly with `D` than Jeffreys' does (spec §3.7, §3.2). The sign is open; the spec fixes how it
is measured (§2.4).

## Method

Algorithm in spec §4, sweep design in §5.4, report in §6. Seed `20260601`, one child stream
per cell, cells in a fixed lexicographic order (§5.4). Entry point `run.py`, <span style="color: red">tier 0 written</span>.

### Priority tiers

Each tier adds to the one before. The report states which tier each claim rests on.

| Tier | Answers | Cast | Score | Natures | Cells |
|---|---|---|---|---|---|
| **0** | §3.7's verdict: `p*` against Jeffreys away from home; the trend in `D` on the nested natures | `p*`, `p_J`, `p_U`; `p_LN` in exp-decay | `R_N` | the round robin of this cast; the nested natures; few rates | the base cells of both families (MB, 2026-11-26), and the cone at fall-off `φ = 0.5` for the nested natures, each at `D = 1`–4: 12 cells |
| **1** | Whether a lead is `p*`'s own or the budget principle's; what knowing `N` is worth; the second score | + `p_lat`, `p_proj`, `p_LN^*`, `p*_{N/10}`, `p*_{10N}` | + `r_N` (proposed here; please confirm) | + their own worlds; the stress natures | + the twin cells at `N = 4`, where `r_N` differs from `R_N`'s budget; the curvature cells, for the vertex nature |
| **2** | Whether the verdict survives the knobs | + `p_ref`, once per ranking | both | every row on tier 0's cells; the round robin of tier 0's cast on the others | the rest of §5.4's one-knob variations (`σ`, `N`, box, taper, fall-off); `D ≥ 5` on the atomic path; more draws where a gap's sign is unresolved |

The diagnostics of §6.1 (decomposition, calibration, mass bound, insurance) are computed on
whatever cells a tier builds; they need no cells of their own. <span style="color: red">The exception is §3.3's split
(the decomposition), which tier 0 skips (MB, 2026-11-28): it decomposes the mismatch of `r_N`,
which tier 0 does not score, and at exp-decay `D = 4` it took about 23 s of a row's 33 s
(`p_U` and `p_LN` 11 s each). It comes with `r_N`.</span>

### Cost and run order

Measured on the development laptop (8 cores, 8 GB), 2026-11-26, sharing the machine with
other runs, so slightly high: one tier-0 cell per kind at `D = 2` and `D = 4`, 500 draws, 2
threads.

| Cell | `D = 2` | `D = 4` | Peak memory at `D = 4` |
|---|---|---|---|
| exp-decay base | 41 s | 380 s | 2.9 GB (0.7 GB at `D = 2`) |
| hypercone base | 31 s | 108 s | 0.2 GB |
| hypercone, nested natures | 125 s | 177 s | 0.3 GB |

- **Tier 0:** 12 cells, about 22 min serially (`D = 1, 3` interpolated), and about 7–10 min with
  the memory scheduler at its defaults (4 cells at once within 6 GB) [estimate]. The first
  guess was 1–3 h.
- **Tier 1:** not measured. It adds the heaviest builds (`p*_{10N}` took 340 s at the cheap cell,
  `p_lat` about 50 s) and the twin cells for `r_N`; measure one cell before planning it.
- **Tier 2:** about 70 cells, and `D ≥ 5`: the atomic-path `p*` (5–9 min at `D = 5`) and, for
  Jeffreys at `D ≥ 9`, annealed per-point estimates of about 10 s per thin point. Measure first.

### Savings, by expected impact

1. **Parallel cells**: in `run.py` for tier 0, a fresh worker process per cell, each with a
   fixed number of threads (`--threads`, recorded), so results do not depend on the
   scheduling: serial and parallel runs agree bit for bit. Cells are scheduled under a memory
   budget (75% of physical memory by default), largest expected peak first, from the peaks
   earlier runs recorded; an unmeasured cell counts as the heaviest measured one. Thin points
   within a cell are not split across workers.
2. **A persistent build cache keyed by `σ/√N`**, which twin cells and the mis-budgeted `p*`
   share: <span style="color: red">implemented for the tests (docs DD-B1, 2026-11-27); `run.py` does not use it yet.
   Its labels and validity are under *Caches and reuse*.</span>
3. **Robustness cells score a subset of rows**: in tier 2 above.
4. **Draws raised only where a gap's sign is unresolved**: §5.4's 500 → 2000 rule.
5. **Scoring `R_N` alone** where a tier needs only it, and a memo of thin points' marginals:
   done; tier 0 had paid about three times its cost at thin points.
6. **Cheaper thin points**: the bell-shaped per-point estimate costs 1.8–3.5 s at `D = 7`;
   not yet profiled.

### Caches and reuse

<span style="color: red">Every value read back instead of recomputed carries a label saying what produced it, and is
reused only while the label matches what would produce it now. Anything else is recomputed,
or its reuse is recorded as a decision next to the value.</span>

<span style="color: red">**The label.** Each stored value carries:</span>

- <span style="color: red">`src_hash`: a hash of the contents of every `src/infomax/*.py` (`buildcache.source_hash`), which
  sees uncommitted edits as well as committed ones;</span>
- <span style="color: red">for `run.py`'s cells, `runner_hash`, a hash of `run.py`, which fixes the cells, the cast and the
  rows outside `src/` (added 2026-11-28; without it, editing the cast would leave the old cells valid);</span>
- <span style="color: red">`git_head` and `git_dirty`, so that a reader can find the code;</span>
- <span style="color: red">the versions of numpy, scipy and numba, and the thread settings (`OMP_NUM_THREADS`, …,
  numba's thread count), since the thread count changes the last bits of a sum;</span>
- <span style="color: red">the value's own arguments: the model's key, budget, tolerances, seed or seed stream, draws;</span>
- <span style="color: red">`created`, and the seconds the computation took.</span>

<span style="color: red">**Validity.** A value is valid when its `src_hash`, versions, threads and arguments all equal the
current ones. Any edit to any module invalidates every value, whether or not it touches the
value's code path: that is conservative, and it is what makes a match safe to trust. A value
can be kept across a mismatch only by a **pin**, a note stored with the value that names who
decided, when, why the change cannot move it, and the `src_hash` it is pinned to. A pinned
value stays labelled with the code that computed it, and every output drawn from it says so.</span>

<span style="color: red">**The stores.**</span>

| <span style="color: red">Store</span> | <span style="color: red">What, where</span> | <span style="color: red">Label</span> | <span style="color: red">On a mismatch</span> | <span style="color: red">Status</span> |
|---|---|---|---|---|
| <span style="color: red">In-process memos</span> | <span style="color: red">`pstar._BUILD_CACHE`, `plat._BUILD_CACHE`, priors' node caches, the thin-point memo; in memory</span> | <span style="color: red">the arguments; the code cannot change within a process</span> | <span style="color: red">cannot happen</span> | <span style="color: red">done</span> |
| <span style="color: red">Build cache (docs DD-B1)</span> | <span style="color: red">`p*`, `p_lat`, the sampled Jeffreys arrays, pickled in `.cache/builds/<kind>-<digest>.pkl`; on with `INFOMAX_BUILD_CACHE`</span> | <span style="color: red">the digest of the whole label; a readable `<kind>-<digest>.json` beside each entry with the label's fields</span> | <span style="color: red">a different digest: recomputed and stored beside the old entry</span> | <span style="color: red">cache done; the readable label and a listing (`python -m infomax.buildcache`: valid, stale, size) to do</span> |
| <span style="color: red">Eye test's extended rows</span> | <span style="color: red">`I` and `B` at `D = 5, 7, 11`, in `tests/figures/002_foreign_q_prediction/eyetest_am_fig5_extended.json`, committed</span> | <span style="color: red">per `D`: the label above</span> | <span style="color: red">the script prints the rows that are stale and the command that recomputes them, and the figure marks them, unless pinned</span> | <span style="color: red">to do; the rows of 2026-11-26/27 carry no label yet and are pinned (below)</span> |
| <span style="color: red">`run.py`'s cell outputs</span> | <span style="color: red">one JSON per cell under `output/<run>/cells/`; a run skips a cell whose label matches</span> | <span style="color: red">per cell: the label, `runner_hash` included; `provenance.json` holds the run's, and each cell's git head and date</span> | <span style="color: red">recomputed and overwritten; `--force` recomputes every cell, and no flag reuses a stale one; the table takes only matching cells, and the run exits with status 1 if a chosen cell is left out</span> | <span style="color: red">done (2026-11-28, `tests/test_002_runner.py`); a cell written before carries no label and is recomputed</span> |
| <span style="color: red">`run.py`'s recorded peaks</span> | <span style="color: red">`peak_rss_mb` in earlier cell outputs, read by the scheduler</span> | <span style="color: red">the cell output's label</span> | <span style="color: red">still used: a peak only orders and admits cells, it never enters a result; a stale peak only makes the schedule conservative</span> | <span style="color: red">done; the peaks recorded before DD-K4 are high</span> |
| <span style="color: red">AtomicPriors.jl fixtures</span> | <span style="color: red">frozen references under `tests/fixtures/atomicpriors/`</span> | <span style="color: red">their own metadata (Julia, package and commit versions, DD-J1–J3)</span> | <span style="color: red">regenerated only on purpose: they check the code, so they must not follow it</span> | <span style="color: red">done</span> |

<span style="color: red">**The current pin.** The eye test's rows at `D = 5, 7, 11` were recorded at `7bb6e2c`, `ddcae39` and
`0fc45e6` respectively, and are reused after the implementation red-team's edits (MB,
2026-11-27). Of those edits, only F2's round cap (12 to 24) lies on their path, through the
atomic path's solves, and it moves a result only where a solve needed more than 12 rounds,
which the old code did not record. The figure states the commits its rows come from.</span>

## Success criteria

§3.7's verdict, per group of rows and per budget-conscious prior, `p*` first: *supported* where
`Δ^J_{R_N}(π) < 0` beyond Monte-Carlo error, *refuted* where `π` ties with or loses to
Jeffreys. No average over rows decides it, and no cell is set aside; own worlds, relatives'
worlds and cells beyond the cap are labelled, not excluded.

## Failure modes to watch for

- **Self-sampling**: a lead only in a prior's own or relatives' worlds (§2.5).
- **Sampled priors at thin states** (OQ-14): the routed marginal is validated to `D = 5` (T7(a));
  a result at `D ≥ 6` against a sampled prior needs its annealed bracket.
- **Monte-Carlo error against a gap's size**: §5.4's escalation rule.
- **`p*`'s capacity gap and the solver's 1e-3-nat stopping rule** (DD-S1), which the beyond-the-cap
  label already allows for.
- **A cast that thins with `D`**: trends are read twice, with the full cast and with the cast
  present at every `D` (§2.4).
- **Jeffreys' `I` at `D = 11`** sits 0.11 bits below A&M's, not explained (spec §4.2).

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
per cell, cells in a fixed lexicographic order (§5.4). Entry point `run.py`, tier 0 written; tier 0 run at 500 and 2000 draws (2026-11-28), read in a partial `REPORT.md` written by `report.py`.

### Priority tiers

Each tier adds to the one before. The report states which tier each claim rests on.

| Tier | Answers | Cast | Score | Natures | Cells |
|---|---|---|---|---|---|
| **0** | §3.7's verdict: `p*` against Jeffreys away from home; the trend in `D` on the nested natures | `p*`, `p_J`, `p_U`; `p_LN` in exp-decay | `R_N` | the round robin of this cast; the nested natures; few rates | the base cells of both families (MB, 2026-11-26), and the cone at fall-off `φ = 0.5` for the nested natures, each at `D = 1`–4: 12 cells |
| **1** | Whether a lead is `p*`'s own or the budget principle's; what knowing `N` is worth; the second score | + `p_lat`, `p_proj`, `p_LN^*`, `p*_{N/10}`, `p*_{10N}` | + `r_N` (MB, 2026-11-28) | + their own worlds; the stress natures | + the twin cells at `N = 4`, where `r_N` differs from `R_N`'s budget; the curvature cells, for the vertex nature |
| **2** | Whether the verdict survives the knobs | + `p_ref`, once per ranking | both | every row on tier 0's cells; the round robin of tier 0's cast on the others | the rest of §5.4's one-knob variations (`σ`, `N`, box, taper, fall-off); `D ≥ 5` on the atomic path; more draws where a gap's sign is unresolved |

The diagnostics of §6.1 (decomposition, calibration, mass bound, insurance) are computed on
whatever cells a tier builds; they need no cells of their own. The exception is §3.3's split
(the decomposition), which tier 0 skips (MB, 2026-11-28): it decomposes the mismatch of `r_N`,
which tier 0 does not score, and at exp-decay `D = 4` it took about 23 s of a row's 33 s
(`p_U` and `p_LN` 11 s each). It comes with `r_N`.

**Tier 1's settings** (MB, 2026-11-29):

- *Twins*: the base cells of both families at `D = 1`–4, at `N = 4` and the same `σ/√N`.
- *Draws*: 500 first; 2000 where §5.4's rule asks, as in tier 0.
- *Curvature cells*: without the smooth-interior stress nature, whose floor under the warp is
  not computed (spec §5.4); the vertex nature is what they are for.
- *Unconverged builds*: accepted and recorded per build (`p*_{10N}` at the cone `D = 4` stops
  0.0156 nats short). A gap that involves one is read as resolved only beyond two Monte-Carlo
  errors plus that build's remaining violation.
- *Seed streams*: tier 0's cells first, then each later tier's in lexicographic order, a
  plan-level detail (*The runner, the report and their tests*).
- *Budget*: up to 4–5 hours on the development laptop.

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
- **Tier 1:** measured 2026-11-29, 500 draws: 1.84 h of wall time, 5.2 h of compute, 26 cells, after
  the `D = 4` builds were cached (about 75 min). The slowest builds: `p*_{10N}` in exp-decay,
  about an hour at `D = 3` and at `D = 4`, and at the cone `D = 4` (48–74 min); the curvature
  cells at `D = 4`, about 33 min each, with peaks of 2.7–3.2 GB. A rerun with the cache warm costs
  the scoring and the uncached builds (`p_proj`, `p_LN^*`) only.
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
   share: implemented for the tests (docs DD-B1, 2026-11-27), on in `run.py` since 2026-11-28,
   with a lock per key so that concurrent cells wait for one build instead of duplicating it.
   Its labels and validity are under *Caches and reuse*.
3. **Robustness cells score a subset of rows**: in tier 2 above.
4. **Draws raised only where a gap's sign is unresolved**: §5.4's 500 → 2000 rule.
5. **Scoring `R_N` alone** where a tier needs only it, and a memo of thin points' marginals:
   done; tier 0 had paid about three times its cost at thin points.
6. **Cheaper thin points**: the bell-shaped per-point estimate costs 1.8–3.5 s at `D = 7`;
   not yet profiled.

### Caches and reuse

Every value read back instead of recomputed carries a label saying what produced it, and is
reused only while the label matches what would produce it now. Anything else is recomputed,
or its reuse is recorded as a decision next to the value.

**The label.** Each stored value carries:

- `src_hash`: a hash of the contents of every `src/infomax/*.py` (`buildcache.source_hash`), which
  sees uncommitted edits as well as committed ones;
- for `run.py`'s cells, `runner_hash`, a hash of `run.py`, which fixes the cells, the cast and the
  rows outside `src/` (added 2026-11-28; without it, editing the cast would leave the old cells valid);
- `git_head` and `git_dirty`, so that a reader can find the code;
- the versions of numpy, scipy and numba, and the thread settings (`OMP_NUM_THREADS`, …,
  numba's thread count), since the thread count changes the last bits of a sum;
- the value's own arguments: the model's key, budget, tolerances, seed or seed stream, draws;
- `created`, and the seconds the computation took.

**Validity.** A value is valid when its `src_hash`, versions, threads and arguments all equal the
current ones. Any edit to any module invalidates every value, whether or not it touches the
value's code path: that is conservative, and it is what makes a match safe to trust. A value
can be kept across a mismatch only by a **pin**, a note stored with the value that names who
decided, when, why the change cannot move it, and the `src_hash` it is pinned to. A pinned
value stays labelled with the code that computed it, and every output drawn from it says so.

**Builds: their dependencies, not every module** (MB, 2026-11-29). For the build cache the
source hash is narrowed to what a build can reach: the static import closure of the module
that calls the cache, function-level imports included, plus the package's `__init__.py`, and
without `buildcache.py`, which computes nothing. `p*`'s closure holds the solver
(`capacity.py`), the kernel tables (`mixture.py`), the models and the prior classes; `p_lat`'s
adds `plat.py`; the sampled Jeffreys prior's reaches neither the solver nor `pstar.py`. So a
fix to `plat.py` rebuilds `p_lat` alone, and one to `capacity.py` rebuilds `p*` and `p_lat` but
not Jeffreys. A test runs a real build of each kind under a profiler and requires every file
it executes to lie in the closure (`tests/test_buildcache.py`): the rule is only as safe as
that check. The entries made under the full-source rule are filed under their new keys from
their labels (`buildcache.rekey`), only where every module they reach is unchanged. Cell
outputs keep the full source hash: their scoring reaches most of the package.

**Provisional pins** (MB, 2026-11-29). A pin may be provisional: the value is kept, and the
pin is revisited once the change that motivated it is understood (`buildcache.pin`). It was
meant for the `p*` builds of tiers 0 and 1 across the fix to the solver's false convergence,
where an independent check of the equalizer (`verify_builds.py`) found no uncovered
candidate; MB chose instead to rebuild every build after the fix and the IR-3 sweep, so no
entry is pinned. The eye test's rows at `D = 5, 7, 11`, whose `p*` came from the same solver at
older commits, stay under their existing pin until they are recomputed.

**The stores.**

| Store | What, where | Label | On a mismatch | Status |
|---|---|---|---|---|
| In-process memos | `pstar._BUILD_CACHE`, `plat._BUILD_CACHE`, priors' node caches, the thin-point memo; in memory | the arguments; the code cannot change within a process | cannot happen | done |
| Build cache (docs DD-B1) | `p*`, `p_lat`, the sampled Jeffreys arrays, pickled in `.cache/builds/<kind>-<digest>.pkl`; on with `INFOMAX_BUILD_CACHE` | the digest of the whole label; a readable `<kind>-<digest>.json` beside each entry with the label's fields | a different digest: recomputed and stored beside the old entry | done: the readable label, a lock per key and the listing (`python -m infomax.buildcache`: valid, stale, size) since 2026-11-28; on in `run.py`, which records per build whether it was read back |
| Eye test's extended rows | `I` and `B` at `D = 5, 7, 11`, in `tests/figures/002_foreign_q_prediction/eyetest_am_fig5_extended.json`, committed | per `D`: the label above | the script prints the rows that are stale and the command that recomputes them, and the figure marks them, unless pinned | to do; the rows of 2026-11-26/27 carry no label yet and are pinned (below) |
| `run.py`'s cell outputs | one JSON per cell under `output/<run>/cells/`; a run skips a cell whose label matches | per cell: the label, `runner_hash` included; `provenance.json` holds the run's, and each cell's git head and date | recomputed and overwritten; `--force` recomputes every cell, and no flag reuses a stale one; the table takes only matching cells, and the run exits with status 1 if a chosen cell is left out | done (2026-11-28, `tests/test_002_runner.py`); a cell written before carries no label and is recomputed |
| `run.py`'s recorded peaks | `peak_rss_mb` in earlier cell outputs, read by the scheduler | the cell output's label | still used: a peak only orders and admits cells, it never enters a result; a stale peak only makes the schedule conservative | done; the peaks recorded before DD-K4 are high |
| AtomicPriors.jl fixtures | frozen references under `tests/fixtures/atomicpriors/` | their own metadata (Julia, package and commit versions, DD-J1–J3) | regenerated only on purpose: they check the code, so they must not follow it | done |

**The current pin.** The eye test's rows at `D = 5, 7, 11` were recorded at `7bb6e2c`, `ddcae39` and
`0fc45e6` respectively, and are reused after the implementation red-team's edits (MB,
2026-11-27). Of those edits, only F2's round cap (12 to 24) lies on their path, through the
atomic path's solves, and it moves a result only where a solve needed more than 12 rounds,
which the old code did not record. The figure states the commits its rows come from.
Kept across the solver fix `431ca2f` too (MB, 2026-11-29), on another ground: the fix may
move these rows, but the eye test is a canary for gross errors, not what adjudicates the
solver's nuances. The default run (`D ≤ 4`, about 14 min) is redrawn on the fixed solver; the
extended rows (about 1.8 h) are not recomputed.

### The runner, the report and their tests

The spec fixes what is computed (§4, §5.4, §6); these files fix how a tier is run and read.
New 2026-11-28, written down after the fact.

- **`run.py`.** Runs one tier's cells (`--tier`): each tier adds to the one before. A cell's
  seed stream is its place in one enumeration, tier 0's cells first and each later tier's
  after them in lexicographic order, so adding a tier never changes a finished tier's draws
  (spec §5.4 asks for one lexicographic order; this keeps it within each tier, MB, 2026-11-29). A cell builds
  its tier's cast, tier 0's priors first, and records every build: seconds, cache use, and a
  solver's convergence and remaining violation (§6.1). It scores every row under common
  random numbers: `R_N` in tier 0; `R_N`, `r_N` and §3.3's split from tier 1. It writes §6.3's
  fields, null where the tier computes none, and its label (*Caches and reuse*). Cells run in
  fresh processes under a memory budget, from peaks recorded in earlier runs of the same tier.
- **`report.py`.** Writes `REPORT.md` and its figures from a run's table: §6.4's items in
  order, a missing item marked with the tier that fills it. It reads a gap as a lead beyond
  two Monte-Carlo errors (MB to confirm, §3.7), flags §5.4's escalation, and checks the
  readings against a second run.
- **Tests.** No §5 property covers these files, so their tests are the specification:

| File | Pins |
|---|---|
| `tests/test_002_runner.py` | the label and reuse (*Caches and reuse*); the seed streams, tier 0's kept in tier 1; the tier-1 cells, the twins' shared `σ/√N`, the curvature cells' settings; the cast's order; the tier in the label; peaks per tier; the build records |
| `tests/test_002_report.py` | the readings: two errors, §5.4's escalation, the exchange, the trend, the θ1-only prediction; §6.4's items in order |
| `tests/test_buildcache.py` | the build cache: labels, a lock per key (two processes, one build), the listing |
| `tests/test_002_numerics.py` | numerical helpers replaced for speed against independent references (docs DD-K5) |
| `tests/test_002_runner_rows.py` | every field of two cheap cells per tier, 100 draws, run through `run.py`, against stored rows (`tests/fixtures/runner002/`); tier 1's case is slow. The stored rows are regenerated only on purpose |

  The stored-rows test replaced a check made by hand when the runner changed (2026-11-28,
  twice: identical). Not covered: scheduling under memory pressure, and the report's prose.

  **When the rows are meant to move.** A change meant to move a cell's numbers fails the
  stored-rows test until the rows are regenerated. That failure is expected, and it is the only
  one such a change may be committed with; the commit message names it. The rows are
  regenerated in a commit of their own once the code that moves them is final and the rest of
  the suite passes, and before any tier reruns on that code. Now (2026-11-29): the solver fix
  `431ca2f` moves every `p*` and `p_lat` build, so both cases fail until the rows are
  regenerated after the IR-3 sweep.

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

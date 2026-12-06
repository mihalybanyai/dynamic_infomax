# Codegen log — 002-foreign-q-prediction

Implementation of `specs/002-foreign-q-prediction.md` §4 against `tests/test_002_*.py`,
per `workflows/implement-spec.md`. Design decisions are in
`docs/002-foreign-q-prediction/README.md`. Started 2026-11-25.

## File status

| File | Status | Last-passing commit |
|------|--------|---------------------|
| src/infomax/models.py | done | c742a06 |
| src/infomax/mixture.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity; the kernel tables refuse a state with no weighted neighbour, `empty`; a fourth quadrature direction where the span has four, 2026-11-30, docs DD-K1; the numerics tests and the stored rows pass; the suites not yet run) | 8d6f7aa |
| src/infomax/quadrature.py | done | 88a8b84 |
| src/infomax/priors002.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity; DD-K5 2026-11-28) | e5d0ab4 |
| src/infomax/ba.py | done | 88a8b84 |
| src/infomax/capacity.py | done (2026-11-29: the false convergence fixed, `431ca2f`; isolated members dropped before evaluation, entrants on the boundary, `b5c9136`; regression test in `test_002_priors.py`) | e5d0ab4 |
| src/infomax/pstar.py | done (2026-11-29: certificate, spec §6.5) | e5d0ab4 |
| src/infomax/plat.py | done (2026-11-29: certificate, spec §6.5; the upper bound reads true infinities) | e5d0ab4 |
| src/infomax/pproj.py | done | 88a8b84 |
| src/infomax/pref.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity: the Schur complement as a squared residual); exp-decay `p_ref` at `D = 3, 4`, a stub at `D ≥ 3` until 2026-12-03 (docs DD-A2); at `D = 4` its cloud routes thin points by ranking (2026-12-03, spec §4.4) and anneals with 1000 particles (2026-12-04) | 3a572fc |
| src/infomax/plognormal.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity) | e5d0ab4 |
| src/infomax/jeffreys.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity) | e5d0ab4 |
| src/infomax/sampled.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity; a failed annealed estimate raises); a thin route per prior, the ordered per-point estimate with a finite wall (2026-12-03, docs DD-Q4); the unordered estimate's 1e300 stand-in is an open IR-3 risk; the predictive by continuation and a particle count per prior (2026-12-04) | 3a572fc |
| src/infomax/qfamily.py | done (2026-11-29: the curvature cells' row rule moved in from the runner) | e5d0ab4 |
| src/infomax/score.py | done (`split=False` added 2026-11-28; T10 and the runner tests pass on the uncommitted change) | c742a06 |
| src/infomax/buildcache.py | done (labels, a lock per key and the listing, 2026-11-28; `tests/test_buildcache.py` passes on the uncommitted change) | c742a06 |
| src/infomax/certificate.py | done (2026-11-29, spec §6.5; `tests/test_002_certificate.py`) | e5d0ab4 |
| src/infomax/diagnostics.py | done (IR-3 sweep, 2026-11-29: no suppression, laundering or flag infinity) | e5d0ab4 |
| tests/fixtures/atomicpriors/generate.jl | done | 88a8b84 |
| experiments/002-foreign-q-prediction/run.py | tier 0 written (cells in parallel, `R_N` only, §3.3's split skipped; the cap label and convergence per row since the implementation red-team; each cell labelled and reused only on a match, PLAN *Caches and reuse*, 2026-11-28; the build cache on and every build's convergence and cache use recorded, 2026-11-28); later tiers, figures and report pending ; workers record warnings and every build's certificate (2026-11-29); tier 1's parts, `--tier 1a`/`1b` (2026-11-30); the cell's computation in `cell.py` (2026-11-30); tier 2a, `--tier 2a`, with the cast set per cell (2026-12-03); a cell unmeasured in its tier expects twice its own earlier peak (2026-12-03); tier 2b's one-knob cells, `--tier 2b-coarse`/`2b-fine` (2026-12-04) | c8d9e7f |
| experiments/002-foreign-q-prediction/report.py | partial: §6.4's items 1–4, 6, 8, 9 and 10 from tier 1, items 5 and 7 marked pending (2026-11-29); heat maps per cell kind and score, `mismatch_vs_D.png`, `budget_value.png`; a build whose violation exceeds the solver's acceptance counts as unconverged whatever its flag; `tests/test_002_report.py` passes on the uncommitted change ; the certificates in the notes (2026-11-29); a partial tier's pending cells named (2026-11-30); item 7 from tier 2, and `p_ref` in the tables and figures (2026-12-03); the status names a table's part, tier 1 among the default checks, the square-cone twin's `p_ref` read off `p_U` (2026-12-03); wide heat maps split by group of natures, the priors maps wrapped (2026-12-03); tier 2b's kinds registered, an unknown kind raises, item 4 in both boxes and both fall-offs, 2b folded and kept out of the tails figure and the pooled counts (2026-12-06); a table's parts read off its rows (2026-12-06); tier 2b across its knobs, `knobs_resolution.png` and `knobs_shape.png` with the verdict counts per knob value in item 10 (2026-12-06); the summary's practical reading and its two tables, `SUMMARY.md` stamped and placed first (2026-12-06); `p_proj`'s order read beyond its build noise, spec §6.4 item 3 (2026-12-06); the summary's mechanism tables: the capacity, the few-rates slopes against a heuristic, where the mass sits on the faces (2026-12-06) | dbba91c |
| experiments/002-foreign-q-prediction/compare.py | done (2026-11-30): the tier-0 gate, PLAN *The run order after a code change*; `tests/test_002_compare.py` | b94c8f9 |

## Test status

Outcomes of the first runs, against uncommitted code (2026-11-25); the per-test commit
hashes are filled at stage 3, after the eye test is approved.

Stage 3 (2026-11-27), one run per suite at one commit, with three and two workers
(`--dist loadfile`), so every test passing in a run gets that run's commit:
- fast suite at `88a8b84`: 217 passed, spec 000's included, in 53 min
  (`runs/fast_suite_88a8b84.log`);
- slow suite at `88a8b84`: 28 passed in 57 min (`runs/slow_suite_88a8b84.log`); T21(a) in
  the hypercone runs at `D = 6` only (MB, 2026-11-26).

Every code file at `pending-tests` is now `done` at `88a8b84`.

Implementation red-team (2026-11-27/28), Stage 3d at `c742a06`, with `--dist loadgroup` and the
build cache on: fast suite 236 passed in 32 min, three workers; slow suite 35 passed in 1 h 58 min,
three workers, peaks at most 1.4 GB (`runs/*_c742a06.log`, `runs/memlog_*_c742a06.jsonl`). The
eye test reran pixel-identical and passed (MB). Every code file edited in Stage 3c is `done` at
`c742a06`. Three builds warned that they stopped unconverged, and T9 at `D = 4` took 5910 s;
see docs, Testing notes. A solver warning in T8's cone
cell is recorded in the docs' Testing notes (*Stage 3*).

After the vectorised cone moments (DD-K5) and the build cache's labels and lock (DD-B1),
uncommitted (2026-11-28): fast suite 278 passed in 27 min, three workers, the cache cold under
the new source hash (`runs/fast_suite_src-batch.log`); T21(a)'s divide-by-zero warning is the
one the suites showed at `c742a06` and `88a8b84`. The slow suite was not rerun.

IR-3 sweep, the solver's rework and the certificates (2026-11-29): the eye test reran
byte-identical with no solver warning (an intermediate run before `b5c9136`'s boundary fix
showed `p*` at the round cap at `D = 3, 4`; docs DD-S1). Fast suite at `e5d0ab4`: 314 passed and
1 failed on purpose, the stored runner rows, regenerated in `6e0ac87`, in 30 min, three
workers, the cache cold, no solver warning (`runs/fast_suite_ir3.log`). Slow suite at
`6e0ac87`: 34 passed, 2 failed, T16(b) and T8's cone row, both on the cone `D = 4` `p_lat`,
whose certificate caught the 20.5 nats a weight threshold left (`runs/slow_suite_ir3.log`;
docs DD-S1, *Entrants*). The boundary became a state (`7f558df`), the stored rows moved
(`5c72882`).

The boundary as a state (2026-11-29/30). The chain's logs are named `5c72882`, its HEAD at
the start; the slow suite and the tiers ran at `09926b5`, whose source is the same. Fast suite
320 passed in 28 min; slow suite 35 passed and T16(b) failed: the cone `D = 4` `p_lat` stopped
at the round cap with its bound open by 3.5e-3 nats, past §5.2's 2e-3. The tiers reran
(outputs in `output/boundary_fix_09926b5/`): the square cone `D = 3` `p_lat` converged, and
its `r_N` fell from 4–14 nats to about 0.45 under five natures; but 20 of 104 builds stopped
at the cap, against 17 before, `p*` at the hypercone curvature ¼, `D = 2` among them, with
465 atoms where it had converged with 131. Cause and fix (`3a02955`) in docs DD-S1
(*Entrants*); the stored rows moved again (`456c525`). The objective's dependence on
weightless members, found on the way, is open (docs DD-S1, *Open*).

The fourth quadrature direction (`8d6f7aa`) and the new run order (PLAN, 2026-11-30), first
three gates at `6e010c3` (src as at `8d6f7aa`). Tier 0 ran cold in 3.3 min; its gate against
`09926b5`'s tier 0 (which predates the exact zero as well) read clean in substance: `p_J`, `p_U`
and `p_LN` moved only where the nature is `p*`, no score by more than 0.8 errors, no certificate
failed and no `RuntimeWarning`; two builds flipped, hypercone base `D = 4`'s `p*` to converged
(violation 8.8e-4) and nested `D = 4`'s to the cap (1.16e-3) (`runs/tier0_gate_6e010c3.log`).
The eye test's figures are byte-identical to the approved ones. Fast suite 335 passed in 28 min,
no warning, its test times recorded (`runs/fast_suite_6e010c3.log`).

The low half at `cad3bfe` (src as at `8d6f7aa`; PLAN steps 4–5). Slow suite `--dims 1-3`
with T7(a) skipped, since its modules (Jeffreys', the log-normal's) reach neither the solver nor
the kernel table: 9 passed in 4.8 min (`runs/slow_low_cad3bfe.log`). Tier 1a, 19 cells in
1 h 51 min (`runs/tier1a_cad3bfe.log`): every certificate passed, no `RuntimeWarning`. Against
`09926b5`'s tier 1 on the same cells no score moved by more than 2.7 errors, three builds
flipped to converged (the curvature ¼ `D = 2` `p*` and `p*_10N`, the curvature ½ `D = 2`
`p*_10N`) and none to the cap (`runs/tier1a_gate_cad3bfe.log`). Six builds stop at the cap, as
at `09926b5`: `p*_10N` at exp-decay `D = 3` (1.89e-3, base, the twin reusing it) and at the
curvature cells' `D = 3` (1.04e-2, 9.3e-3), `p_lat` at hypercone `D = 1` (6.5e-5, 2.6e-5). The
exp-decay `D = 3` `p*_10N` sets the wall time: 6127 s, against 4213 s at `09926b5` and 2987 s
before the fixes, at the same 24 rounds.

The high half at `6f839d2` (src as at `8d6f7aa`; PLAN steps 6–7). Slow suite `--dims 4-` with
T4, T7(a) and T23 skipped (Jeffreys' and the log-normals' modules, which reach neither the
solver nor the kernel table): 13 passed in 3 h 03 min (`runs/slow_high_6f839d2.log`), T16(b)
among them, its cone `D = 4` `p_lat` stopping at the cap as reported (1.11e-3, certificate
passed). T21(a) at `D = 6` (7363 s) and T9 at `D = 4` (6279 s) set the wall time. Tier 1b at
`e9c78aa` (the report's commit; the same source and runner hashes), 7 cells in 2 h 03 min (`runs/tier1b_6f839d2.log`); tier 1 now holds 228 rows from 26 cells.
Every certificate passed. Against `09926b5`'s `D = 4` cells, no score moved by more than 1.1
errors except `p*_N/10`'s `r_N` on exp-decay base's few rates (+0.16, 3.5 errors). Seven builds
flipped: at hypercone base and twin, `p*` and `p*_10N` to converged; at the twin and nested,
`p_lat` to converged; at nested, `p*` to the cap (1.16e-3, as in tier 0).

The gate fails (exit 1) on a `RuntimeWarning` outside the change. At exp-decay `D = 4`,
`p_proj`'s sampler ends below its 0.85 effective sample size: 0.34 at base, 0.72 at the twin,
identical at `09926b5`, whose cells recorded it unread (tier 0 has no such cell). The loose
rounds reach 0.85 twice and the final tight-fit round drops; with two other seeds it holds at
0.93 (`p_proj` depends on the model only through `σ_eff`, the same at base and twin).

The low sample size is harmless in itself, but it exposed a build error the table does not
carry. The two cells' clouds and the two seeds' clouds, scored on 20 000 draws of `p_J` and
`p_U`, have `R_N` spanning 0.049 and 0.036 nats. The low-ESS clouds sit at both ends (base
worst, twin best), and the two well-sampled clouds differ by 0.028 and 0.016. So `p_proj`'s
score here carries a build error of about 0.02 nats (standard deviation across seeds), against
its Monte-Carlo errors of 0.04–0.05, and that build error is not in the table. Elsewhere it is
unmeasured. Scripts: `pproj_ess_probe.py`, `pproj_cell_vs_good.py` (session scratchpad).
Waiting for MB.

The slow cases both halves skipped (T4, T7(a), T23), at `4ef2520`: 14 passed in 7.4 min
(`runs/slow_skipped_4ef2520.log`), with one expected warning, `p_LN^*`'s per-point estimate
unvalidated above `D = 5` (OQ-14). Every case of the fast and slow suites has now passed on
the source as at `8d6f7aa`.

The priors themselves (spec §6.1, MB, 2026-11-30). The runner saves each cell's cast to
`priors/<cell>.npz`, and `--priors-only` builds and saves a tier's casts without scoring
(`416d775`). Tier 1's casts, exported that way with `run.py` as committed in `416d775`: 26 cells in 14 min, 31 MB
(`runs/priors_tier1.log`), every expensive build from the cache. `p_proj` came out at the
run's sample sizes, 0.34 and 0.72 at exp-decay `D = 4`, so the export rebuilt the run's
clouds. The curvature cells at `D = 4` took 14 min each, for builds the cache does not
hold. Editing `run.py` changed the runner hash, so tier 1's cells will be recomputed on
the next run.

`cell.py` split out of `run.py` (MB, 2026-11-30; `8b09e5f`). The cell's computation moves
unchanged into `cell.py`, and the label's `runner_hash` (all of `run.py`) becomes `cell_hash`
(`cell.py` only), so editing the scheduler or the reports no longer recomputes cells. The
build cache's keys hold only `src/infomax`, so it keeps every entry; the stored cells were
already stale. Checks: the stored-rows test passes at both tiers (27 s); tier 0 reruns in
58 s from the cache, and against `output/tier0_accepted` with every cell declared identical
each of its 56 rows matches in every field but the build records' timings and cache use
(`runs/tier0_cellsplit.log`, `runs/tier0_gate_cellsplit.log`). The gate had counted those two
as moves, so no rerun could pass `--identical-cells`; it now ignores them (`6b54d27`).

Tier 2a's code (MB, 2026-12-03; `5600b46`..`7265e14`). Exp-decay `p_ref` at `D = 3, 4` replaces
a stub that no test had reached (docs DD-A2; `meta/workflow-issues.md`): at `D = 4` it is a cloud
of exact draws, since the grid loses 2–6% of its mass (spec §4.2, as Jeffreys). The runner gains
tier 2's first part, the report its item 7. Checks:
- the new `p_ref` tests, fast and slow (`D = 4`), 15 passed; the formula at `D = 3` agrees with
  an independent computation to 7e-6 against a tolerance of 5e-3;
- a tier-2 run of exp-decay base and the curvature cell at `D = 2`, against a tier-1 run of the
  same cells at 100 draws: tier 1's priors score tier 1's 18 rows bit for bit (730 values);
- the stored rows: tier 2's new case, and tier 1's again, pass;
- the tier-0 gate at `24b5fcb`, every cell declared identical: clean, every row matching apart
  from build timings and cache use (178 s; `runs/tier0_gate_tier2a.log`);
- the eye test is skipped: it builds `p*` and Jeffreys only, whose modules' import closures
  hold neither `pref.py` nor the runner (`buildcache.module_deps`), so this change cannot move
  it. The suites are skipped but for the cases above, on the same ground (MB, 2026-12-03: no
  need to rerun them): no case outside them calls `build_pref` at `D ≥ 3`, the only code path
  that changed in `src` (`build_uniform`, `D = 2` and the cones are untouched, and tier 0's
  `p_U` repeats bit for bit), and the runner's and the report's files ran whole (37 and 33
  passed).

Tier 2a's run at `7c86c9e`: 29 cells, 253 rows, exit 0, 2 h 36 min of compute in 3 h 04 min
of wall time, 29 min of it the laptop asleep (`runs/tier2a_7c86c9e.log`). Checks: tier 1's 228
rows repeat bit for bit on every common prior (REPORT §10); all 107 certificates pass; no
warning beyond `p_proj`'s effective sample size and `p*`'s round cap, as in tier 1. Report at
`caa2cb9`. Two costs:
- the scheduler ran the cells one at a time: each unmeasured cell expected twice tier 1's
  heaviest peak, 4.2 GB in a 6 GB budget, while none passed 2.1 GB. Fixed at `6e06a2c`: a
  cell expects twice its own peak in the tier before;
- exp-decay base `D = 4` took 6333 s, 6049 s of it scoring, against about 800 s in tier 1b.
  `p_ref`'s clouds send thin points to the annealed estimate (about 0.5 s each), Jeffreys'
  cloud none; worst is `p_ref[fastest]` in `p_ref[slowest]`'s world, 145 of 640 data
  (10 states per world, `D = 4`). One call to `p_ref`'s density costs 112 µs, Jeffreys' 207
  µs, so the cost is the routing, not the formula. Why the per-point proposal fits
  `p_ref[fastest]` badly there is a [guess][^pref-route]. Tier 2b's exp-decay `D = 4` cells
  carry the same cost: IR-2 applies before 2b runs.

[^pref-route]: settled by plotting `p_ref[fastest]`'s posterior at a few of those data against
    the Laplace proposal, and by profiling one whole row of the cell.

`p_ref`'s routing, measured (IR-2, 2026-12-03; scripts in the session scratchpad, not kept).
At exp-decay `D = 4` most of the cost is in `p*`'s and its relatives' worlds, where `p*` puts
states on the faces of `Θ` and `p_ref` has little mass: 58 of 100 data are thin for
`p_ref[fastest]` in `p*`'s world, 3 in `p_J`'s. On thin points the per-point estimate keeps a
median of 1.2% of its draws effective (`p_J`: 39%), so about nine in ten fall to the annealed
estimate (0.57 s each). Two routes tried:
- a cloud of 200 000 exact draws instead of 20 000: thin points in `p*`'s world fall to 32 of 100,
  1.7× on the dominant cost, for 1.5–3.5 min of sampling per prior and cell;
- the per-point estimate in the annealed estimate's ordered coordinates (`θ_(1)` and the log
  gaps) instead of unordered log times: 0.07 s a point, a median of 8% effective, and within
  0.1–0.25 nats of the annealed estimate on 25 thin points (the annealed estimate's own
  replicates differ by up to 0.17), where the current per-point estimate sits 0.25–1.25 nats
  below it. Why the unordered form fails for `p_ref` is a [guess][^pref-walls].

The second also bears on tier 2a's numbers: a per-point estimate accepted at 5–10% effective
draws can sit that far low, so `p_ref`'s mismatches where its data are thin (the worlds of `p*`
and its relatives) may be overstated. Against the 200 000-draw cloud, `log m` at `p*`'s-world
data moved by +0.08 nats on average, up to 2.1 at one datum. The worlds where `p_ref` does
well have few thin points (0–12 of 100), and there the larger cloud moved the mean by at most
0.004 nats. Implemented on MB's go (2026-12-03), by ranking (spec §4.4, `f244b11`; `cb1abd2`):
`p_ref[slowest]` takes the ordered form, which on 31 thin points at `p*`'s face states kept
8–40% of its draws and agreed with three annealed runs within 0.18 nats. For `p_ref[fastest]` it
kept 8–22% yet sat up to 0.6 nats low at "one gone, three frozen" and "all coincident", and ten
starts or a `t3` proposal did not help, so that ranking goes to the annealed estimate
directly.

Tier 2a's rerun at `25f9d34`: 29 cells, 253 rows, exit 0, 1 h 30 min of wall time
(`runs/tier2a_25f9d34.log`), every cell recomputed since `sampled.py` changed. Checks:
- against `7c86c9e`, every cell but exp-decay base `D = 4` declared identical: 241 of 253 rows
  match apart from build timings and cache use. The 12 that move are that cell's, in `p_ref`'s
  columns only, by at most 0.8 errors (0.08 nats). In the worlds of `p*` and its relatives
  they drop by 0.01–0.08 nats, so the overstatement feared above was small. The gate's hard
  lines are `p_proj`'s two known sample sizes (above); item 7's counts do not change;
- the scheduler ran three cells at once, at most 3.0 GB each; a cell sharing the machine took
  about 1.4× its time alone (exp-decay twin `D = 4`, 904 → 1295 s).

The cost cut is smaller than hoped: exp-decay base `D = 4` took 5395 s against 6333 s, 15%
less, and now sets the run's wall time alone.

Where the rest goes (IR-2, 2026-12-04; scripts `count.py`, `trial.py`, `trial2.py` in the
session scratchpad, not kept). Counted on the cell's own draws, priced at the uncontended rates
of the routing paragraph above:
- `p_ref[fastest]` sends 4749 points to the annealed estimate (1935 at `x̄`, 2814 at the
  predictive's second point `c`), about 2700 s;
- `p_ref[slowest]`'s 3964 thin points take the ordered estimate (about 280 s); about 1000 of
  them, three in four at `c`, still fall to the annealed one (about 580 s);
- `p_J`'s 4980 take its per-point estimate (about 300 s); none of 300 sampled fell further.
So two thirds of the scoring is annealed runs, three in five of them at `c`.

Two routes measured on `p_ref[fastest]` in `p*`'s world, against 8000 particles (the mean of
two runs):
- *the predictive by continuation*. At `N = 1`, `c = (x̄ + x′)/2` at noise `σ/√2` is one
  observation beyond `x̄`, and `log m(x′ | x̄)` is the log of the mean of `N(x′; y(θ), σ²)` over
  `x̄`'s posterior. Tempering `x′`'s likelihood in from particles of that posterior takes 2.6
  steps instead of 12: 0.15 s a point against 0.69. On 24 points it sat at +0.013 ± 0.040 nats
  (mean ± sd) from the reference, where the current route, a difference of two estimates, sat
  at +0.001 ± 0.062. Where `x̄` is not thin and the start is the cloud weighted by the
  likelihood, +0.002 ± 0.047 on 20 points (from an annealed run at `x̄`, +0.002 ± 0.022).
  Projected: the cell from 5395 s to about 3800 s;
- *fewer particles*: 1000 instead of 2000 halve the time, at −0.007 ± 0.066 against
  +0.003 ± 0.049 (24 points at `c`); 500 particles, or 5 moves instead of 10, about ± 0.11.
  With the continuation, the cell at about 3200 s.

Both change the estimator (spec §4.4), so they wait for MB. Tier 2b's cells take tier 0's cast
and `p_ref`, whose worlds hold 48% of `p_ref[fastest]`'s thin points here, so an exp-decay
`D = 4` cell of 2b should cost about 2000 s on the current route [guess][^2b-cost].

The first rerun, at `cb1abd2`, failed at exp-decay base `D = 4` with an overflow
(`runs/tier2a_cb1abd2_failed.log`). The ordered search's Powell polish took parabolic steps on
the 1e300 stand-in for a vanishing target. Fixed at the source (IR-3, `25f9d34`): outside the
target's support the objective is a finite wall, `PER_POINT_WALL` = 1e6 above the best start,
and the Laplace covariance falls back to the unit matrix where a probe meets a zero target.
The regression test runs on the failing datum. Checks: the 28 cells that finished before the
failure matched `7c86c9e` row for row; after the fix, 6600 data over `p_ref`'s worlds at
`D = 4` gave finite values (scratch sweep). The fast suite was not rerun for `25f9d34`: the fix
touches only the ordered path, which no fast case reaches (`p_ref` at `D = 4` is built only in
slow cases); at `cb1abd2` it passed, 188 cases in 13 min (session terminal, unlogged). Open
IR-3 risk: the unordered per-point estimate keeps its 1e300 stand-in, left unchanged so that
the other priors' numbers do not move; its Powell polish can overflow the same way.

Both routes implemented on MB's go (2026-12-04; spec `7da1db8`, code `3a572fc`), where they were
measured. The continuation takes a predictive pair whose combined point is thin wherever a
prior's thin points anneal directly, so `p_ref[fastest]` only. `p_ref` at `D = 4` takes 1000
particles in both rankings (`PREF_N_ANNEAL`). `p_J` keeps 2000: its `D ≥ 5` setting was chosen
at 2000, and its `D = 4` numbers stay bit for bit. Checks:
- the refactored annealed estimate against `HEAD`'s module, on `p_LN`'s cloud at `D = 3` thin
  states, at the default 2000: values, steps, bracket, routed marginal and predictive the same
  bit for bit (scratch `bitcheck.py`);
- against `p_LN`'s grid at `D = 3`, at 1000 particles: +0.007 ± 0.035 nats on 16 thin pairs, at
  most 0.073, in 2–5 steps (`test_t7a_predictive_by_continuation_matches_the_grid_at_thin_states`,
  bar 0.1 on each state's mean);
- at `D = 4`, `p_ref[fastest]` on pairs at `FACES_D4`, against 4000 particles (the mean of two
  runs): −0.022 ± 0.090 on 16 pairs, at most 0.218, in 2–5 steps
  (`test_t7a_pref_fastest_predictive_by_continuation`, bars 0.3 per pair and 0.1 on the mean).
  Wider than the trial's 0.040 in the cell's `p*` world: 1000 particles, and harsher faces;
- the particles' memo: the predictive is the same bit for bit from the memo, from a cold prior
  and after the memo is cleared, and a warm prior draws no run at `x̄` again
  (`test_the_predictive_reuses_the_marginals_particles`, added when MB asked what the fast suite
  reached: neither new test had reached the memo);
- the slow `p_ref` cases at `D = 4`, 4 passed in 6.4 min on `3a572fc`'s source before the
  commit (`runs/slow_continuation_uncommitted.log`);
- the tier-0 gate, every cell declared identical: clean (`runs/tier0_gate_continuation.log`).
The fast suite was stopped unfinished (MB, 2026-12-04). Apart from the new fast cases, no fast
case reaches the continuation or `p_ref`'s particle count. The paths it does reach, the thin
test and the plain routed marginal, were checked bit for bit against `HEAD` directly.

Tier 2a rerun on `3a572fc` (MB asked for the whole tier, to check that nothing else moved;
`runs/tier2a_3a572fc.log`): 70 min of wall time and 2.3 h of compute, against 90 min and 2.7 h
at `25f9d34`. Exp-decay base `D = 4` took 3115 s, against 5395 s (projected: 3200 s). Against
`25f9d34`'s table (`compare.py`, every other cell and prior declared unmoved), 241 of 253 rows
are bit-identical apart from timings. The 12 that move are that cell's, in `p_ref`'s columns
only: `R_N` by at most 0.007 nats and `r_N` by at most 0.018 (0.2 errors). The gate's two hard
lines, `p_proj`'s effective sample size at exp-decay `D = 4`, are in the earlier table too, at
the same values. Report `35774c3`, item 7's counts unchanged.

Tier 2b on this route: about 3–4 h of wall time and 8 h of compute, on §5.4's knobs, about 60
cells [guess][^2b-cost]. The fine cells (exp-decay `σ = 0.05`, `N = 2, 4, 8`) carry most of
it. At `D = 4`, `p*`'s build grew about as `σ_eff^{−3.8}` from the base cell (under 60 s at
0.1) to `p*_10N` (3856 s at 0.032), so about 45 min at exp-decay `N = 8`. Scoring tier 0's cast
and `p_ref` would take about 1000 s an exp-decay `D = 4` cell at base resolution and about
3000 s at the fine ones, where most points go thin.

Tier 2b's probes, settling [^2b-cost] (`c8d9e7f`, `runs/tier2b_probe_*.log`). Revised
estimate [guess]: 2b-coarse about 30 min of wall time; 2b-fine about 1.5–2 h and 4 h of compute,
its longest cell exp-decay `N = 8`, `D = 4`, at about 40 min of scoring, its priors now cached.

- *Thin shares* at exp-decay `D = 4`, over 1000 points drawn from five of the cell's natures
  (`p*`'s left out), at the marginal's `x̄` / at the predictive's point: `p_J` 0.16 / 0.31 at
  base and 0.88 / 0.93 at `N = 8`; `p_ref[slowest]` 0.04 / 0.13 and 0.55 / 0.61;
  `p_ref[fastest]` 0.13 / 0.23 and 0.65 / 0.70; `σ = 0.05` and `N = 2` fall between. A thin
  point costs 0.07–0.35 s at every resolution. The cell already runs 33–42% thin at base, so its
  thin count about doubles at `N = 8` [guess].
- *Builds* at `D = 4` (the cell's priors, nearly all `p*`): exp-decay 215 s at `N = 2` and
  5313 s at `N = 8` (1242 atoms; the fit said 2500 s, and between the two the cost grows about
  as `σ_eff^{−4.6}`); cone 81 s and 823 s (the fit said 1090 s). All four are in the build
  cache for 2b-fine.
- *Round cap.* Exp-decay `N = 8`'s solve stopped at the 24-round cap with 0.0016 nats of
  violation, under the `2·10^{−3}` at which the solver accepts the equalizer. Spec §4.2 lets
  such a build stand when its certificate (§6.5) passes; the cell run checks it.
- *Sleep.* The run took 3.0 h of wall clock for 1.5 h awake: the machine slept, on battery.
  A long run goes under `caffeinate -i`.

Tier 2b-coarse (`runs/tier2b-coarse_d3251c0.log`; git `81e51e0`, code as at `c8d9e7f`): 33
cells, 169 rows, in 32 min of wall time and 1.0 h of compute (estimate: 30 min). No warnings;
every `p*` converged and passed its certificate; every value finite. The longest cell,
exp-decay `matched` `D = 4`, took 1665 s, nearly all scoring. One build is out of line: the
cone `σ = 2`, `D = 4` `p*` took 942 s, against 5 s at `σ = 4` and 60 s at `σ = 2`, `D = 3`;
the fit predicts about 5 s. It converged and passed, so this is a cost, not a result; its
cause is open. Tier 2's table now holds these cells only: 2a's, on the previous `cell.py`, wait
for a 2a rerun, and the 3a572fc table is kept in `output/tier2_3a572fc/`.

Tier 2b-fine (`runs/tier2b-fine_fef3385.log`; code as at `c8d9e7f`): 32 cells, 172 rows, in
3.1 h of wall time and 5.8 h of compute, against 1.5–2 h and 4 h estimated. Every value is
finite. The one warning is the cached exp-decay `N = 8`, `D = 4` build's round cap (0.0016 nats);
its certificate passed, as did every other build's. Cells that share `σ/√N` (`N = 4` and
`σ = 0.05`; on the cone `N = 4` and `σ = 0.5`) should agree in `R_N`, which depends on
`σ/√N` only: 8 of 160 prior-and-nature pairs differ by more than 2 Monte-Carlo errors, none by
3. The estimate missed two costs. (1) Exp-decay's `D = 3` builds, which it left out: 499 s at
`N = 4` and 3696 s at `N = 8`, the critical path (4671 s). (2) Scoring at `D = 4`, 2100–4100 s
a cell against 2000–2700 s estimated. Tier 2's table holds 2b's 65 cells, 341 rows.

Tier 2a rerun on `c697da9` (`runs/tier2a_c697da9.log`), since `c8d9e7f`'s edit to `cell.py` changed
every cell's label. MB asked whether a rerun was needed: under both versions of `cell.py`, 2a's
29 cells get the same model arguments and cast, so it could not move them; PLAN's *Caches and
reuse* keeps a value across a label change only by a pin, which `run.py` has for builds and not
for cells, so MB chose the rerun (2026-12-06). 75 min of wall time. Against 3a572fc's table
(`compare.py --identical-cells`, every 2a cell; `runs/tier2a_gate_c697da9.log`), all 253 rows
are bit-identical apart from timings and cache use. The gate's hard lines are 2b's 341 rows,
absent from the old table, and `p_proj`'s two effective-sample-size warnings, at the old values.
Tier 2's table now holds 94 cells, 594 rows; report `e6d5e6d`. Its cap line reads `R_N(p*)` 3.6
errors above `C_N` (cone `σ = 0.5`, `D = 1`, in `p*`'s world). That is noise: the cone's `N = 4`,
`D = 1`, on the same `p*` build, reads −0.4, and over the 94 `p*` worlds the excess averages
+0.01 ± 0.10 errors. Their spread is 1.23 errors (2a's alone: 1.25), so the Monte-Carlo
errors run about 20% small there [guess: in other rows too].

[^2b-cost]: settled by counting the thin points of one `σ` and one `N` cell of 2b once they are
    coded, and timing `p*`'s build at the finest (`N = 8`, `D = 4`): a smaller `σ` or a larger
    `N` thins more points.

[^pref-walls]: Jeffreys' density vanishes wherever two rates meet, so each posterior mode sits
    inside one ordering; `p_ref`'s stays finite where the ranked rate meets another, so a mode
    can sit on the wall between orderings, where the Laplace fit in unordered coordinates
    breaks. Settled by locating the per-point modes of the weak points relative to those walls.

| Test | Cases | Status | Last-passing commit |
|---|---|---|---|
| `test_002_certificate.py` (spec §6.5) | 6 | passing (new, 2026-11-29) | e5d0ab4 |
| `test_002_numerics.py` (IR-3 in the solver: empty states refused, isolated members dropped, finite sums, the binomial's true infinity; the boundary a state, entrants seeded only when isolated, the equilibrated step, 2026-11-29; a step to the boundary exact and not a stall, the fourth quadrature direction against Sobol, 2026-11-30) | 17 | passing | 8d6f7aa |
| `test_002_compare.py` (the tier-0 gate) | 8 | passing (new, 2026-11-30) | b94c8f9 |
| `test_002_report.py`: the tails (`test_tails_*`, `test_jeffreys_minus_pstar_*`, `test_the_tails_figure_is_written`), no order read with `p_proj` (`test_no_order_is_read_*`, `test_twin_moves_*`), the priors figure (`test_face_distance`, `test_prior_axis_*`, `test_face_mass`, `test_the_priors_figure_is_written`) | 9 | passing (new, 2026-11-30) | 416d775 |
| `test_002_runner.py::test_a_cells_priors_are_saved_as_built`, `::test_priors_only_is_an_option` | 2 | passing (new, 2026-11-30) | 416d775 |
| `test_002_compare.py::test_build_timings_do_not_count_as_a_move` | 1 | passing (new, 2026-11-30) | 6b54d27 |
| `test_002_priors.py::test_t15d_exp_decay_pref_beyond_d2_normalises_and_differs` | 3 | passing (new, 2026-12-03; `D = 4` slow) | ed952ee |
| `test_002_priors.py::test_t15d_exp_decay_pref_draws_follow_its_density` | 4 | passing (new, 2026-12-03; `D = 4` slow) | ed952ee |
| `test_002_priors.py::test_t15d_exp_decay_pref_matches_the_berger_bernardo_formula_at_d3` | 4 | passing (new, 2026-12-03) | ed952ee |
| `test_002_numerics.py::test_pref_tables_against_direct_quadrature` | 4 | passing (new, 2026-12-03; `D = 4` slow) | ed952ee |
| `test_002_runner.py`: tier 2b (`test_tier2b_cells`, `test_tier2b_parts_split_it_by_resolution`, `test_one_knob_cells_follow_5_4`, `test_one_knob_cells_build_their_models`; `test_tier2a_cells` and `test_tier2_cast_per_cell` extended) | 4 | passing (new, 2026-12-04) | c8d9e7f |
| `test_002_runner.py`: tier 2a (`test_tier2a_cells`, `test_tier2_streams_keep_the_earlier_tiers`, `test_falloff_cells_follow_5_4`, `test_tier2_cast_per_cell`, `test_tier2_rows_put_p_refs_worlds_last`, `test_p_refs_gap_in_the_cones_is_read_off_p_U`) | 6 | passing (new, 2026-12-03) | 815badd |
| `test_002_report.py`: item 7 (`test_tier2_fills_item_7`, `test_pref_readings_*`, `test_a_lead_under_only_some_rankings_*`, `test_p_ref_is_drawn_*`) | 4 | passing (new, 2026-12-03) | 468d13f |
| `test_002_runner_rows.py::test_rows_match_the_stored_rows[tier2]` | 1 | passing (new, 2026-12-03; slow) | 7265e14 |
| `test_002_runner.py::test_an_unmeasured_cell_expects_twice_its_own_earlier_peak` | 1 | passing (new, 2026-12-03) | 6e06a2c |
| `test_002_report.py::test_item_7_names_where_p_ref_is_read_off_p_U`, `::test_a_parts_report_names_the_part` | 2 | passing (new, 2026-12-03) | caa2cb9 |
| `test_002_report.py::test_a_wide_heat_map_is_split_by_group_of_natures`, `::test_the_priors_maps_wrap_into_balanced_rows` | 2 | passing (new, 2026-12-03) | 06ab232 |
| `test_002_report.py`: tier 2b's kinds (`test_every_cell_kind_is_registered`, `test_an_unregistered_kind_fails_loudly`, `test_item_4_reads_both_boxes_and_both_fall_offs`, `test_the_tails_figure_keeps_to_the_kinds_before_2b`, `test_pooled_counts_keep_to_the_kinds_before_2b`) | 5 | passing (new, 2026-12-06) | f4431e3 |
| `test_002_report.py::test_a_table_of_several_parts_names_them` | 1 | passing (new, 2026-12-06) | b9b3555 |
| `test_002_report.py`: tier 2b across its knobs (`test_resolution_series_put_sigma_and_N_on_one_axis`, `test_shape_series_start_from_the_base_cell`, `test_knob_lines_keep_to_shared_natures_away_from_home`, `test_the_knob_figures_are_written`) | 4 | passing (new, 2026-12-06) | 4818027 |
| `test_002_report.py`: the summary (`test_the_practical_reading_treats_close_calls_as_ties`, `test_summary_counts_keep_to_rows_away_from_home_outside_the_relatives`, `test_a_summary_written_against_another_table_says_so`) | 3 | passing (new, 2026-12-06) | 735ca2a |
| `test_002_report.py::test_an_order_with_p_proj_is_read_beyond_its_build_noise`, replacing `test_no_order_is_read_between_p_proj_and_another_budget_conscious_prior` (spec §6.4 item 3, 2026-12-06) | 1 | passing (new, 2026-12-06) | daa60b7 |
| `test_002_scores.py::test_t7a_pref_thin_points_in_ordered_coordinates_or_annealed` | 2 (`slowest`, `fastest`) | passing (new, 2026-12-03; slow, `D = 4`; `runs/slow_pref_route_25f9d34.log`) | 25f9d34 |
| `test_002_scores.py::test_ordered_per_point_stays_finite_where_the_target_vanishes` | 1 (the failing datum) | passing (new, 2026-12-04; slow, `D = 4`; IR-3 regression) | 25f9d34 |
| `test_002_scores.py::test_t7a_predictive_by_continuation_matches_the_grid_at_thin_states` | 1 | passing (new, 2026-12-04) | 3a572fc |
| `test_002_scores.py::test_the_predictive_reuses_the_marginals_particles` | 1 | passing (new, 2026-12-04) | 3a572fc |
| `test_002_scores.py::test_a_sampled_prior_carries_its_annealed_particle_count` | 1 | passing (new, 2026-12-04) | 3a572fc |
| `test_002_scores.py::test_t7a_pref_fastest_predictive_by_continuation` | 1 | passing (new, 2026-12-04; slow, `D = 4`) | 3a572fc |
| `test_002_runner.py::test_tier1_parts_split_it_by_dimension`, `::test_a_part_is_tier1_in_its_labels_and_streams`, `::test_a_parts_table_takes_every_matching_cell_of_the_tier` | 3 | passing (new, 2026-11-30) | b9fcaac |
| `test_002_report.py::test_a_partial_tier_names_its_pending_cells` | 1 | passing (new, 2026-11-30) | 774dcdb |
| `test_002_report.py::test_face_dimension_counts_the_active_constraints`, `::test_codimension_slopes_recover_a_known_slope`, `::test_cap_readings_count_the_labels_away_from_home` | 3 | passing (new, 2026-12-06) | dbba91c |
| `test_002_runner.py::test_a_cell_records_its_warnings` | 1 | passing (new, 2026-11-29) | e5d0ab4 |
| `test_002_diagnostics.py::test_t21a_mass_bound` | 2 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t21a_mass_bound_in_the_hypercone` | 1 (`D = 6`; 11, 26 left out, Testing notes) | passing (slow); `p*` at the cap (3.15e-3) | 6f839d2 |
| `test_002_diagnostics.py::test_t21a_mass_near_is_a_sum_of_weights` | 1 | passing (precondition fixed; Testing notes) | e5d0ab4 |
| `test_002_diagnostics.py::test_t21b_insurance_inequality` | 4 | passing (slow) | 6f839d2 |
| `test_002_diagnostics.py::test_t21c_full_loss_exceeds_the_relevant_datum_divergence` | 2 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t21c_jeffreys_cone_loss_formula` | 2 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22a_moment_matched_predictive_is_as_defined` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22a_split_on_every_row` | 2 | passing (slow) | cad3bfe |
| `test_002_diagnostics.py::test_t22a_split_terms_vanish_on_the_diagonal` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22b_beyond_cap_label` | 7 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22b_capacity_gap_and_capacity` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22c_covered_fraction_matches_the_interval` | 2 | passing (slow) | 6f839d2 |
| `test_002_diagnostics.py::test_t22d_joint_width_in_the_cone_is_closed_form` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22d_joint_width_ratio_is_recorded` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22e_failure_map_coordinates` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22f_budget_tuning_pairs_and_ranking` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22f_exchange_and_the_cast_present_at_every_D` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22f_gap_to_jeffreys_and_to_the_privileged_priors` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t22f_relatives_world` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t5_gaussian_kl_split_matches_numeric_kl` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t5_gaussian_kl_split_vanishes_when_matched` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t5_pure_shift_and_pure_spread` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t6_hypercone_jeffreys_deviation` | 3 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t6_hypercone_jeffreys_mode_is_the_exact_root` | 3 | passing | e5d0ab4 |
| `test_002_models.py::test_t13a_metric_matches_finite_differences` | 5 | passing | e5d0ab4 |
| `test_002_models.py::test_t13a_metric_with_curvature_matches_finite_differences` | 2 | passing | e5d0ab4 |
| `test_002_models.py::test_t13b_exp_decay_map_known_values` | 1 | passing | e5d0ab4 |
| `test_002_models.py::test_t13b_exp_decay_symmetry_and_ordered_theta` | 1 | passing | e5d0ab4 |
| `test_002_models.py::test_t13b_matched_box_is_the_window` | 1 | passing | e5d0ab4 |
| `test_002_models.py::test_t13c_constant_cross_section_has_flat_volume` | 1 | passing | e5d0ab4 |
| `test_002_models.py::test_t13c_hypercone_covolume_and_widths` | 6 | passing | e5d0ab4 |
| `test_002_models.py::test_t13d_curvature_knob_through_the_model` | 2 | passing | e5d0ab4 |
| `test_002_models.py::test_t13d_curvature_off_is_identity` | 1 | passing | e5d0ab4 |
| `test_002_models.py::test_t13d_vertex_warp` | 2 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14a_round_robin_draws_come_from_the_prior` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14a_samplers_match_their_densities` | 7 | passing (closed-form reference for product laws; Testing notes) | e5d0ab4 |
| `test_002_natures.py::test_t14b_nested_cone_laws` | 2 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14c_agent_fixes_ignored_coordinates_at_centre` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14d_few_rates_share_one_rate_in_the_window` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14e_interior_nature_is_truncated_normal` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14e_vertex_nature_is_uniform_by_area` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14e_vertex_nature_lies_on_faces_near_v` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14f_qbar_is_the_average_of_the_rows` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14g_nature_marginals_match_brute_force` | 4 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14h_submodel_floor_is_the_projection_loss` | 1 | passing | e5d0ab4 |
| `test_002_natures.py::test_t14i_nested_cell_is_one_nature_for_every_agent` | 1 | passing | e5d0ab4 |
| `test_002_pipeline.py::test_t10_seed_determinism` | 1 | passing | e5d0ab4 |
| `test_002_pipeline.py::test_t10_scoring_R_alone_leaves_R_unchanged` | 1 | passing (alone, 2026-11-26) | e5d0ab4 |
| `test_002_pipeline.py::test_t10_skipping_the_split_leaves_scores_unchanged` | 1 | passing (alone, 2026-11-28) | e5d0ab4 |
| `test_002_runner.py` (experiment 002's runner: labels and reuse) | 15 | passing (alone, 2026-11-28) | e5d0ab4 |
| `test_002_pipeline.py::test_t2_pipeline_pJ_equals_pU` | 4 | passing | e5d0ab4 |
| `test_002_priors.py::test_t11_nml_normaliser_in_the_1d_cone` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t11_pproj_cloud_is_slab_and_spike_in_the_1d_cone` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t11_pproj_information_below_capacity` | 4 | passing | e5d0ab4 |
| `test_002_priors.py::test_t11_pproj_projection_recovers_mle` | 4 | passing | e5d0ab4 |
| `test_002_priors.py::test_t11_projection_maps_outside_data_to_the_endpoints` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t11_projection_of_data_beyond_the_manifold_lands_on_a_face` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t15a_cone_schur_complement` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t15b_c_cone_pref_is_uniform` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t15d_exp_decay_pref_matches_the_berger_bernardo_formula` | 4 | passing | e5d0ab4 |
| `test_002_priors.py::test_t15d_exp_decay_rankings_normalise_and_differ` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t15e_stiffest_ranking_ignores_transversal` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t15f_cone_pref_with_curvature` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t16a_b_plat_conditional_equalizer_and_bounds` | 3 | passing (DD-S1 tolerance at the cheap cell; Testing notes) | e5d0ab4 |
| `test_002_priors.py::test_t16c_plat_at_zero_budget_is_pstar` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t16d_conditional_capacity_is_a_difference_of_informations` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t16e_gaussian_plat_matches_a_direct_maximisation` | 4 | passing | e5d0ab4 |
| `test_002_priors.py::test_t19a_b_misbudgeted_is_pstar_of_its_budget` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t19c_misbudget_worst_case_exceeds_capacity` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t23_lognormal_is_as_defined` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t23_tuned_lognormal_information_order` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t23_tuned_lognormal_is_a_local_maximum` | 3 | passing (slow) | 4ef2520 |
| `test_002_priors.py::test_t3_pstar_equalizer` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t4_jeffreys_cone_marginal` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t4_sampled_jeffreys_normaliser_matches_brute_force` | 3 | passing (slow) | 4ef2520 |
| `test_002_priors.py::test_t4_pointwise_marginals_agree` | 1 | passing (slow) | 4ef2520 |
| `test_002_priors.py::test_t4_jeffreys_normaliser_converges_on_whole_manifold` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t4_jeffreys_normaliser_matches_an_independent_quadrature` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t4_jeffreys_normalises` | 2 | passing | e5d0ab4 |
| `test_002_priors.py::test_t4_jeffreys_density_matches_high_precision` | 5 | passing | e5d0ab4 |
| `test_002_priors.py::test_t4_annealed_jeffreys_normaliser_matches_brute_force` | 1 | passing (slow) | 4ef2520 |
| `test_002_priors.py::test_t4_uniform_density_is_absolute` | 1 | passing | e5d0ab4 |
| `test_002_priors.py::test_t7b_pstar_method_agreement` | 1 | passing (slow) (the adaptive pool) | cad3bfe |
| `test_002_references.py::test_t12a_exp_decay_map_and_metric` | 1 | passing | e5d0ab4 |
| `test_002_references.py::test_t12b_pstar_matches_atomicpriors` | 2 | passing | e5d0ab4 |
| `test_002_references.py::test_t12c_capacity_at_reduced_noise` | 2 | passing | e5d0ab4 |
| `test_002_references.py::test_t12d_mutual_information_of_a_fixed_prior` | 1 | passing | e5d0ab4 |
| `test_002_references.py::test_t12e_pproj_port_matches_transtrum` | 1 | passing | e5d0ab4 |
| `test_002_references.py::test_t12f_atomic_path_not_below_atomicpriors` | 2 | passing (slow); the atomic path unconverged after 15 pool rounds at both `D` (DD-A1) | 6f839d2 |
| `test_002_references.py::test_t18_plat_matches_tanaka` | 2 | passing | e5d0ab4 |
| `test_002_references.py::test_t9_am_prior_side_dominance` | 4 | passing (slow) | 6f839d2 |
| `test_002_scores.py::test_t17_one_step_score` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t17c_predictive_is_the_ratio_of_marginals` | 2 | passing | e5d0ab4 |
| `test_002_scores.py::test_t17d_cumulative_score_depends_on_sigma_over_root_N_only` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t1_redundancy_decomposition` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t1b_score_matches_quadrature_in_the_1d_cone` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t1c_mcse_is_the_standard_error_of_the_draws` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t1d_floor_and_mismatch_errors_match_their_spread` | 1 | passing (slow) | cad3bfe |
| `test_002_scores.py::test_t1e_gap_error_comes_from_per_draw_differences` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t20_round_robin_mismatches_are_non_negative` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t7a_continuous_quadrature_matches_a_fine_atom_sum` | 3 | passing (reference grid fixed; Testing notes) | e5d0ab4 |
| `test_002_scores.py::test_t7a_discrete_marginal_is_the_atom_sum` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t7a_discrete_predictive_is_the_atom_sum` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t7a_tapered_cone_marginal_matches_brute_force` | 4 | passing | e5d0ab4 |
| `test_002_scores.py::test_t7a_sampled_marginal_matches_the_grid_at_thin_states` | 2 | passing (OQ-14's per-point estimate; Testing notes) | e5d0ab4 |
| `test_002_scores.py::test_t7a_annealed_marginal_matches_the_grid_at_thin_states` | 2 | passing (slow) | 4ef2520 |
| `test_002_scores.py::test_t7a_routed_marginal_at_thin_states_in_d5` | 2 | passing (slow) | 4ef2520 |
| `test_002_scores.py::test_t7c_budget_through_the_noise` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t7c_two_fold_divergence_by_explicit_monte_carlo` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t8_floors_and_matched_prior` | 1 | passing | e5d0ab4 |
| `test_002_scores.py::test_t8_floors_on_every_row` | 2 | passing (slow) | 6f839d2 |
| `test_002_scores.py::test_t8_qbar_wins_the_row_average_and_splits_the_mean` | 1 | passing | e5d0ab4 |
| `test_002_diagnostics.py::test_t21a_mass_bound_with_a_sampled_prior` | 1 | passing (slow) (new, implementation red-team) | 6f839d2 |
| `test_002_diagnostics.py::test_t22b_cap_marks_never_label_pstar` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_diagnostics.py::test_t22b_capacity_gap_takes_face_states` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_models.py::test_t13e_curvature_cells_refuse_d_outside_2_to_4` | 2 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_natures.py::test_t14f_qbar_nested_rows_live_on_the_nature_model` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_natures.py::test_t14j_nested_nature_refuses_the_agent_submodel` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_priors.py::test_t15e_stiffest_ranking_on_the_matched_box_is_its_own` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_priors.py::test_t16b_two_sided_bound_at_the_cone_cell` | 1 | passing (slow), with the fourth quadrature direction: its `p_lat` stops at the cap as reported (bound 1.11e-3, certificate passed; docs DD-S1) | 6f839d2 |
| `test_002_priors.py::test_t3_solver_reports_convergence` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_priors.py::test_t4_grid_jeffreys_density_matches_high_precision` | 2 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_priors.py::test_t4_sampled_jeffreys_normaliser_on_the_matched_box` | 4 | passing (slow) (new, implementation red-team) | 4ef2520 |
| `test_002_priors.py::test_t4_sampled_jeffreys_refuses_a_start_outside_theta` | 1 | passing (new, implementation red-team) | e5d0ab4 |
| `test_002_priors.py::test_t4_sparse_cloud_warns` | 1 | passing (new, implementation red-team) | e5d0ab4 |

## Eye test status

| Eye test | Status | Figure path |
|----------|--------|-------------|
| A&M Fig. 5, default run `D <= 4` (band for `B`, §5.3 as revised) | passed (MB, 2026-11-27, implementation red-team Stage 3d): rerun on the fixed code in 274 s with no solver warning, pixel-identical to the figure approved 2026-11-27; `D = 5, 7, 11` redrawn from their saved rows, pinned (PLAN, *Caches and reuse*; MB) | tests/figures/002_foreign_q_prediction/eyetest_am_fig5.png |
| A&M Fig. 5, extended run `D in {5, 7, 11}` | passed (MB, 2026-11-27): `D ≤ 11` on the corrected Jeffreys density (stable determinant, annealed build at `D = 11`) and the routed marginal, with the IR-2 speed-ups (`D = 5` in 611 s, `D = 7` in 2729 s, 2026-11-26; `D = 11` in 3321 s, 2026-11-27). `I` in bits for `p*`, `p_J`, `p_LN`: 4.80, 2.30, 2.52 at `D = 5` (A&M 4.76, 2.29, 2.53); 4.86, 1.68, 2.29 at `D = 7` (4.86, 1.71, 2.25); 4.90, 1.08, 1.93 at `D = 11` (4.91, 1.19, 1.87). A&M's `B` bounds lie inside our bands at every extended `D` (`D = 11`: `p_J` 6.5–295 bits against 250–280, `p_LN` 8.0–118 against 80–91) | tests/figures/002_foreign_q_prediction/eyetest_am_fig5.png |
| Komaki Fig. 1 (binomial `p_lat`) | passed (MB, 2026-11-25); byte-identical after the IR-3 sweep (2026-11-29) | tests/figures/002_foreign_q_prediction/eyetest_komaki_fig1.png |

2026-11-29, the solver's fix and the IR-3 sweep (`431ca2f`..`e5d0ab4`): the default run reran
byte-identical to the approved figure, with no solver warning; the extended rows stay pinned
(MB: the eye test is a canary; PLAN, *Caches and reuse*).

Changes after the approval, off the eye test's path, so the approval stands without a redraw:
- 2026-11-27, DD-K4: the posterior moments and `mass_within` in batches, with cached node
  predictions. Bit-identical outputs on fixed data; the eye test's computation at `D = 1`–4
  completes with both methods made to raise (docs DD-K4).

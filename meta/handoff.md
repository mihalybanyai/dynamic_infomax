# Handoff — 2026-11-29

Science session (2026-11-28/29): spec 002's tiers 0 and 1, their report, and a solver bug that
tier 1 exposed. One meta-science branch, in its own commit (`0343ded`): **IR-3**, non-finite
values fail loudly at the line that makes them (AGENTS.md; `skills/write-implementation.md`
Rule 3). The previous handoff is in git history (`78edf55`).

## Where we left off

- **Tiers 0 and 1 have run, on the solver as it was** (outputs gitignored, under
  `experiments/002-foreign-q-prediction/output/`): tier 0 at 500 and 2000 draws, tier 1 at 500
  (26 cells, 1.84 h wall, 5.2 h compute). `REPORT.md` reads tier 1 per §3.7's groups (`882a272`).
  Readings, provisional until the rerun below: `p*` beats Jeffreys from `D = 2` except on the
  cone's thick nested nature, which θ1 alone predicts; `p_proj` beats `p*` in 96 of 141 rows on
  `R_N`; `p*_{10N}` beats `p*` in 69 of 120; the uniform in ξ was strong in tier 0's narrower set
  of natures.
- **The solver bug, fixed in `431ca2f`.** `p_lat` at the square cone `D = 3` reported convergence
  with 320 candidates uncovered and 14 nats of violation: a weightless entrant with no
  weighted neighbour had `f = +inf`, which made every Newton step NaN, and the stopping rule
  ignored the support's weightless members. Fixed and tested (converges, 170 atoms, passes the
  independent check). Every solve now starts differently, so **every `p*` and `p_lat` build
  changes**: the tiers must be rerun, and the stored rows of `tests/test_002_runner_rows.py`
  will fail until regenerated (on purpose). The mechanism, with the trace and the experiment
  that settled it, is in the docs' Testing notes (*Tier 1 exposes a false convergence*); the
  fix's design in DD-S1 (*Entrants*).
- **The independent check of the old builds** (`verify_builds.py`, `4789a6f`; MC over all
  atoms against the weighted mean, gross failures only): 82 of 104 builds checked when this
  was written, 81 pass, worst excess 0.13 nats; the one failure is that `p_lat` (74 nats, 48
  weightless candidates). So far tiers 0 and 1's `p*` builds have no uncovered region. It was
  still running in the old session's background (old code in memory), writing
  `runs/verify_builds.jsonl` (untracked). If it has fewer than 104 lines, finish it against the
  old code, which alone keys the old cache entries: `git worktree add ../di-old 013aae4`; copy
  today's `run.py` and `verify_builds.py` into its `experiments/002-foreign-q-prediction/`;
  there run `INFOMAX_BUILD_CACHE=$PWD/../dynamic_infomax/.cache/builds uv run python
  experiments/002-foreign-q-prediction/verify_builds.py --cells <the missing ones> --out
  <this repo's runs/verify_builds.jsonl>`. The cells run in `tier_cells(1)`'s order.
- **The build cache keys by dependencies** (`4789a6f`, MB): a build hashes the import closure of
  the module calling the cache, checked by a profiler test. MB chose to rebuild everything after
  the fix and the sweep, so the re-key sweep and pins were not used; the mechanisms stay.

## In progress: the IR-3 sweep (uncommitted, never yet run)

Raise mode and the first sites are written but **no test has run with them**:

- `src/infomax/__init__.py`: `np.seterr(divide, over, invalid = "raise")`, underflow silent.
- `mixture.py`: `log0` (masked log, `-inf` at zeros, raises on negative or non-finite);
  `_rows_lse` returns `-inf` for an empty row instead of NaN; `mixture_logpdf` checks its output
  finite; `SobolKernelTable._lse_post` no longer launders non-finite posteriors; both tables'
  `f_and_jacobian` take `log0`.
- `capacity.py` (sweep hunks, beside the committed fix): `log0` in the objectives; the binomial
  objective masked, with `+inf` only where a producible count has no mass (a true value for a
  weightless or outside state).

Decisions taken so far, to keep consistent: `−inf` for the log of an exact zero is a true value,
computed by `log0`'s mask; an infinity used as a flag (the kernel table's `+inf` for an empty
mixture, `_difference`'s for a member empty in both tables) meets only comparisons and masks
(`_wdot`, `_drop_flagged`), never arithmetic; the binomial objective's `+inf` for a producible
count with no mass is a true value, possible only for a weightless or outside state; outputs of
compiled code (numba, LAPACK) are checked finite where they leave it.

Remaining `np.errstate("ignore")` sites, each to be removed by a mask or kept with an `# IR-3:`
justification: `diagnostics.py` 213, 222 (masked divide); `jeffreys.py` 64, 78 (`log0`);
`plognormal.py` 19 (θ(ξ) at the box edges, explicitly), 42 (NaN laundered to `-inf`: compute on
ξ ∈ (0, 1) only); `pref.py` 102 (Schur complement, `g_tt = 0`), 126 (box edge); `priors002.py`
185 (`log0`); `sampled.py` 174 (`_theta_of_u` overflow: mask rows), 317, 441, 772 (mask invalid
rows *before* computing log densities, and drop `v[~isfinite(v)] = -inf`), 490, 814 (acceptance:
`0 · -inf` at β = 0 and `-inf - (-inf)`), 539 (`lw` laundering), 562 (singular `slogdet` as an
explicit `-inf`), 587 (`_log_sqrt_det_g_newton`: `np.where` computes both branches; mask rows
with ξ = 0), 631 (box edges). Also: `run.py`'s workers discard warnings
(`warnings.simplefilter("ignore")`), so record them per cell instead; `verify_builds.py`
likewise; pytest's `filterwarnings = error::RuntimeWarning` in `pyproject.toml`; move
`run.tier_rows`'s curvature rule into `qfamily.cell_rows` (an edit to the package is free now).

## Open threads (decisions for MB)

1. **Re-review**: IR-3 (meta); §5.4's red sentence (curvature cells drop the smooth interior; §5
   back to draft); PLAN's new sections (tier 1's settings, the runner and its tests, the cache's
   dependency rule), reviewed informally.
2. **The report's reading of "beyond Monte-Carlo error"** as two errors (`Z_READ`), unconfirmed.
3. **The eye test's pinned rows** at `D = 5, 7, 11`: their `p*` came from the same solver at older
   commits. Recompute after the fix (611 + 2729 + 3321 s, about 1.8 h), or keep the pin?
4. **`p_lat` on `R_N`** on the cone's thin nested nature: 8–10 nats with converged builds. Built
   for `r_N`, so possibly expected [guess]; worth a look after the rerun.
5. **Tier 1, after the rerun**: `p_proj` against `p*` (§3.6 point 2); the budget's value (ten times
   the budget beats the true one in the round robin, loses on the thin, few-rates and vertex
   natures); `r_N` mostly ties at 500 draws, so §5.4's 2000-draw rule applies.
6. **Notes planned "while stuff runs"**: the concentration-of-measure maths note (CoM bites only
   where the prior's measure of the unresolved directions varies along the resolved ones; the
   uniform's shell stays inside the slice) and the frame-against-budget note (the ladder
   coordinates > ordering > budget > likelihood; the POMDP parallel and its limit; a mis-framed
   uniform as a control). Two inline visualisations were made in chat, not saved.
7. Carried over: T9 at `D = 4` (5910 s); a `p*` convergence test at exp-decay `D = 3`; OQ-14 above
   `D = 5`; tier 2; exp-decay `p_ref` at `D ≥ 3`; `ruff` not installed.

## Next session — start here

1. Confirm `runs/verify_builds.jsonl` holds 104 lines; if not, finish it (recipe above) and record
   the result in PLAN, *Caches and reuse*.
2. Finish the IR-3 sweep (list above), tracing every error raise mode reports to its cause;
   iterate on single test files rather than the full suite.
3. **The eye test before the suites** (AGENTS.md, *Test gates*): the solver changed, so rerun
   `uv run python tests/eye_test_002_foreign_q_prediction.py` (default `D ≤ 4`) under raise mode,
   and MB approves the figure. Then the fast suite (`uv run pytest -n 3 --dist loadgroup
   tests/`) and the slow one (`-m slow`). Commit the sweep.
4. Regenerate `tests/fixtures/runner002/` on purpose (the fix moves `p*` and `p_lat`); rerun tier 0
   (`run.py`, and `--S_q 2000 --out output/tier0_S2000`) and tier 1 (`run.py --tier 1`), the cache
   cold, about 3–3.5 h; compare the new tables with the old ones (expect `p_lat` at the square cone
   `D = 3` to move a lot, everything else slightly); regenerate `REPORT.md`; commit.
5. Then MB's threads above, the notes first.

The run records in `runs/*.jsonl` are committed (memory peaks of the suites at `c742a06`, tier
1's `D = 4` build costs behind PLAN's table, the check's results); `verify_builds.jsonl` is to be
committed again once complete. The `.log` files there are gitignored.

# Handoff — 2026-11-28

Science session: spec 002 stage 3 (the suites), stage 4 (docs), the implementation red-team
(`workflows/invoke-red-team-on-impl.md`, all stages) and speed and memory work. One
meta-science branch, in its own commit (`62b5824`): IR-2 counts memory with time, and a new
skill, `skills/write-implementation.md` (fail loudly outside the validated regime; batch arrays
that grow with the draws). The previous handoff is in git history (`45ee4bb`).

## Where we left off

- **The implementation red-team pass is closed** (`a5eac35`). Report:
  `docs/002-foreign-q-prediction/redteam-impl.md`, every finding with its `> M:`, `> C:` and
  commits, including where Stage 3c departed from a `> C:` (F2's NaN guard, m8, m14) and a
  Stage 3d correction (F2). Spec edits `fa30a3b`, tests `86f4f79`, code and docs `c742a06`.
- **Both suites pass at `c742a06`**: fast 236 in 32 min, slow 35 in 1 h 58 min, three workers,
  peaks at most 1.4 GB. Run with `uv run pytest -n 3 --dist loadgroup tests/` (add `-m slow`
  for the slow suite; `SPEC002_MEMLOG=<path>` records each test's peak memory). The eye test
  reran pixel-identical and passed (MB, 2026-11-27).
- **Speed and memory** (all bit-identical): spec 000's tests spread over workers and share
  their solves (its file 47 → 10 min, `324f475`); posterior moments in batches (DD-K4,
  `88a8b84`); mixture chunks of 4e6 entries (4× faster, a fifth of the memory); an on-disk build
  cache, `infomax.buildcache` (DD-B1), on in the tests, off in `run.py`.
- **Spec 002**: §5 is draft for one red sentence, T16(b)'s tolerance `2e-3` beyond 1-D (MB,
  `7d6e880`). Everything else is reviewed.
- **`experiments/002-foreign-q-prediction/PLAN.md`** has a new section, *Caches and reuse*, in
  red for MB's review (`4646a0c`): every reused value carries a label (`src_hash`, git head,
  versions, threads, its arguments) and is reused only while it matches, or under a recorded
  pin. The eye test's rows at `D = 5, 7, 11` are pinned (MB).

## What blocks tier 0 (asked at the end of the session)

Nothing hard. Tier 0's code is in `run.py` and passes through the fixed library; the default
output directory (`output/tier0`) does not exist yet, so a fresh run reuses nothing.

- **The reuse hazard, before iterating.** `run.py` skips any cell whose JSON exists (unless
  `--force`), and a cell's JSON carries no code label: the label lives only in the run's
  `provenance.json`, which each invocation rewrites at its end. A run resumed after a code
  change would therefore mix old and new cells and label them all with the new commit. The
  cause: resuming was added to skip finished cells after an interruption, before anyone
  planned to iterate on the code between runs. The fix, per *Caches and reuse*: write the
  label into every cell file, and reuse a cell only when it matches. Small; do it first.
- **One decision for MB:** skip §3.3's split in tier 0. It is not part of §3.7's verdict, but
  `run.py` computes it for every row (about 12 s per prior and row at exp-decay `D = 4`).
- **Watch, not block:** `run.py` now records `pstar_converged` and `pstar_max_violation` per row
  (warnings are silenced in its workers). The cone base cell's `p*` at `D = 4` converges in 15
  rounds and exp-decay's in 7–8; the nested cells' agents (fall-off 0.5) are unchecked.
  Recorded peaks predate DD-K4, so the scheduler is conservative.
- Tier 0 cost: about 6–12 min with cells in parallel [guess; 22 min serially measured before
  the fixes].

## Open threads (decisions for MB)

1. **Re-review**: §5's red sentence (T16(b)), and `PLAN.md`'s *Caches and reuse*.
2. **Three builds stop unconverged, now loudly** (tests pass): `p*` at the cone `D = 6`
   (0.0053 nats short), a `p*` in the cone cell's cast, most likely `p*_{10N}` (0.0156; tier 1
   needs it), and the atomic path at `D = 7` (15 pool rounds). See docs, Testing notes.
3. **T9 at `D = 4` takes 5910 s** since F5 routes sampled priors' per-state loss: compute `B` as
   the eye test does (cloud screen, routed refinement of the top states)? A test change.
4. **A `p*` convergence test at exp-decay `D = 3`** would have caught the Stage 3c regression
   (F2, Stage 3d correction). A test change.
5. **Speed, deferred by MB in favour of tier 0**: a lock per build-cache key, so concurrent
   processes wait for one build instead of duplicating it (cone `p_lat` was built twice at
   once, about 15 min each).
6. Carried over: `r_N`'s tier (PLAN puts it in tier 1); OQ-14 above `D = 5`; the untested
   `p_lat` beyond `D_switch` and `p_proj` above `D = 4`; `run.py`'s tiers 1–2, figures and
   report; exp-decay `p_ref` at `D ≥ 3` (DD-A2); `ruff` not installed; DD-S1's 32-entrant
   timing comparison not redone on converged solves.

## Next session — start here

1. Implement the per-cell label and the matching reuse in `run.py` (*Caches and reuse*), and
   label the eye test's saved rows while at it.
2. Ask MB about the split in tier 0 (thread above), then run tier 0:
   `uv run python experiments/002-foreign-q-prediction/run.py` (defaults: 500 draws, 2 threads
   per cell, memory budget 75% of RAM). Read §3.7's verdict off the rows, with each row's
   `pstar_converged`.
3. Iterate on tier 0 with MB; tiers 1–2 wait. `experiments/002-foreign-q-prediction/runs/`
   holds untracked memory records (`*.jsonl`); the `.log` files there are gitignored.

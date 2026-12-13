# Handoff — 2026-12-13

One long session since 2026-11-29. It began as **science**: spec 002's tiers, report and
result red-team. It ended as **meta-science**: an audit of the workflow and the changes that
followed. The previous handoff (2026-11-29) is in git history (`73f925f`); everything it
asked for is done, except what is listed below.

## Where we left off

- **Spec 002 is closed** (MB, 2026-12-07): every section reviewed, tiers 0, 1, 2a and 2b run
  up to `D = 4`, the result red-team processed. `experiments/002-foreign-q-prediction/REPORT.md`
  opens with a summary in Claude's words and its open questions. The report stays as it is;
  the next spec gets a better one (MB, 2026-12-12).
- **The workflow changed** (2026-12-11 to 13). What a new session should know:
  - skills load by themselves and can be called by name (`/start-session`, `/write-math-spec`, …);
  - **IR-4**: a spec answers one question with the fewest concepts (`AGENTS.md`);
  - problems found in closed specs are in `specs/known-issues.md`, read before building on one;
  - the consistency check runs on Mondays and only reports. `bootstrap.py` and
    `meta/workflow-overview.md` are brought up to date at a spec's close, so `bootstrap.py` is
    behind the skills until then, on purpose.
- **Uncommitted, MB's own:** `writing/principle.tex` and its PDF, the essay. Its four figures are
  committed, in `writing/figures/`; most of the text is still the template's.
- Nothing is running.

## Open threads (decisions for MB)

1. **What comes next.** Candidates: block towers as spec 003 (`notes/block-towers.md`, parked until
   spec 002 finished, so now free; not yet reviewed by MB), the two daisy-chain notes
   (`README.md`, *Artifacts in need of action*), and the essay.
2. **Two notes planned in November, never written.** Write them, or drop them?
   - Concentration of measure hurts a prior only where its mass over the unresolved directions
     varies along the resolved ones.
   - The frame against the budget: how much each kind of knowledge is worth to an agent, from the
     coordinates down through the ordering and the budget to the likelihood.
3. **Spec 002's unrun part**: tier 2c, `D ≥ 5`. The report's open question 4 (do the trends hold
   beyond `D = 4`?) and the spec's OQ-14 (estimates where a sampled prior is thin) wait on it.
   Only if spec 002 is reopened.
4. **Placeholders only MB can fill**: *What this project is* in `AGENTS.md`, and the first line of
   `README.md`.
5. **The audit's remaining proposals**: the one open entry in `meta/workflow-issues.md`.

## Next session — start here

1. MB names the artefact (thread 1).
2. If it becomes a spec: agree the one question and the smallest cast first (IR-4), and read spec
   002's entries in `specs/known-issues.md` if it uses 002's definitions, code or results.

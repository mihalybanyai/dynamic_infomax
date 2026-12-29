# Workflow issues and improvements

Tracks meta-level issues with the project's workflow itself — things to
fix, reconsider, or add to the conventions. For research and code issues,
use GitHub Issues on the repo.

## Conventions

- Every entry has: a short title, status, date opened, category, and a
  paragraph of context.
- Status: `open` / `in-progress` / `parked` / `resolved` / `dismissed`. Parked entries are
  known and left alone on purpose, until the human takes them up.
- Categories: `bootstrap`, `skills`, `conventions`, `tooling`, `meta`.
- Resolved and dismissed entries stay in the file with a resolution
  note — they are the project's institutional memory.

## Review cadence

None fixed: sessions no longer start by skimming this file
(`skills/start-session/SKILL.md`). Read the open items when the workflow itself is the work.

---

## Open

### The audit's proposals not yet decided [tooling]

*Opened 2026-12-13*

Most of `meta/audit-2026-12.md` has been carried out or ruled on. Not yet: the checks of
its change 3, namely the Stop hook on the lockfile, which can never block a turn
(`uv lock --check` exits 1, and only 2 blocks), a hook that refuses edits to a spec's §0.1,
and a test that a fully reviewed spec holds no red marking; moving the code-only rules
(IR-2, IR-3, code style, randomness) out of AGENTS.md into a rule file loaded only with
code; and one agent definition per red-team reviewer in place of the roster. The hook's fix
is one line. AGENTS.md has grown since, so the rule file matters more than it did.

### The consistency check takes the Keynote deck for a secret key [tooling]

*Opened 2026-12-30*

Rule C11 of `skills/check-consistency/` fails on `writing/figures/figures.key`, the Keynote
deck the essay's figures are exported from: it reads the `.key` ending as a private key. The
deck belongs in the repo, so it needs an entry in `EXCEPTIONS` in the script.

### AGENTS.md doesn't mention the essay [conventions]

*Opened 2026-12-30*

`writing/` holds the essay and its figures but is missing from the directory map, and
`skills/critique-prose/` governs it. One line in the map would do.

## Parked

*Parked by MB, 2026-12-12.*

### Reference handling: PDFs vs annotated bibliography [conventions]

*Opened 2026-05-18*

Two-tier convention adopted: (a) primary sources for active specs go
into `resources/` as PDFs; (b) background/secondary references live
in `resources/references.md` as an annotated bibliography with DOIs
and links, not as PDFs. Reduces repo bloat and copyright exposure
without sacrificing what red-teaming and review actually need.
Revisit if the project grows large enough that `resources/`
itself becomes unwieldy — git LFS or external paper storage may then
be appropriate.

*Update 2026-10-05.* The annotated bibliography moves to `literature/`,
a map of the field organised by cluster (MB's request). PDFs stay in
`resources/`. `resources/references.md` is absorbed cluster by cluster;
until its five entries have a home, both exist.

### Naming convention is inconsistent across the repo [conventions]

*Opened 2026-05-20*

Hyphens vs underscores vary across filenames, directory names, and
path elements with no apparent rule, and the same basename appears
under different paths in some cases (e.g. `experiments/000-static-fig1/run.py`
will collide once a second experiment lands). Cross-references already
drift — spec 000 §6 Layout lists `tests/test_static_infomax.py` while
the actual file is `tests/test_000_static_infomax_fig1.py` (now KI-000-2 in
`specs/known-issues.md`). The cost
is that filename references in specs, codegen logs, and revision logs
are not stable permalinks and have to be checked by humans.

A draft `AGENTS.md` section was sketched with three rules — `snake_case`
everywhere except externally-fixed names, globally-unique basenames
enforced by a CI check, path-prefix for files whose role isn't clear
from the basename alone — plus a "new and touched files only" migration
policy to avoid a flag-day rename pass. Deferred because the carve-outs
(kebab for diagrams? for URL-facing markdown?), the migration cadence
(reactive on touch vs scheduled passes), and the question of whether
to rename `run.py` proactively before experiment 001 lands all need
more thought than the rest of the session allowed. Draft text and the
discussion live in the chat of 2026-05-20.

Action: revisit when the second experiment is about to land (the
`run.py` collision forces a decision), when any unrelated `AGENTS.md`
revision is in flight (chance to land the section in the same edit),
or when a cross-reference breakage is found that basename uniqueness
would have caught.

### Visibility levels: private source repo, generated public repo [meta]

*Opened 2026-10-01*

The repo is public, and git history still holds
`resources/google_doc_export.md` (added `cad0a8a`, removed `da9b9eb`):
old prose, partly by others, not meant for publication. A history purge
was costed on 2026-10-01 (git-filter-repo, force-push, GitHub Support
request; it rewrites 148 of 149 commit hashes and breaks hashes cited in
`provenance.json` and red-team notes) and deliberately skipped: the doc is
low-sensitivity. The plan instead, once the publication layer and the
integration of more personal notes make visibility matter: make this repo
private, and generate the public publication repo from it, copying files
across by an explicit allowlist. Until then, assume anything committed
here is public, history included.

## Resolved / dismissed

<!-- Entries move here when closed, with a one-line resolution note. -->

### A coverage promise without a test can be stubbed and still read "done" [conventions]

*Opened 2026-12-03, resolved 2026-12-13*

Spec 002 promised exp-decay `p_ref` at `D ≤ 4` (§4.2) and tested it at `D = 2` only (§5.4),
so a first implementation that raised `NotImplementedError` at `D ≥ 3` passed and was logged
as done. `skills/derive-test-suite/` now asks for a test at the far end of every promised
range, or a "no test yet" entry in the properties-to-tests table (MB).

### Revise write-math-spec skill after first 3 specs [skills]

*Opened 2026-05-17, resolved 2026-12-12*

The skill has been revised throughout since this was opened: the eye test, sweep and
report contracts (May 2026), the brevity, provenance and symbol rules (October), §0.1
(November), the known issues of what a spec builds on and the split into `references/`
(December). MB: thoroughly revised; close.

### Evaluate status-table convention after a few specs [conventions]

*Opened 2026-05-17, resolved 2026-12-12*

Kept as it is: the status table works fine (MB).

### Evaluate downstream-approval gating after a few specs [conventions]

*Opened 2026-05-17, resolved 2026-12-12*

Kept as they are: the gates work fine (MB).

### Specs outgrow what a reviewer can hold at once [conventions]

*Opened 2026-11-21, resolved 2026-12-12*

MB's answer is an iron rule, IR-4 in `AGENTS.md`: a spec answers one question with the
fewest concepts, and anything non-essential is weighed against the reader's mental
capacity. `skills/write-math-spec/` step 3 scopes a spec by it before writing.

### Codify session-end routine after a few cycles [skills]

*Opened 2026-05-17, resolved 2026-12-12*

`skills/start-session/`, *Ending*: file what is open, rewrite the handoff, commit.

### Randomness/reproducibility conventions [conventions]

*Opened 2026-05-18, resolved 2026-12-12*

Randomness has caused no issue so far, and the rules stay (MB). What a new spec must do is
say what issues its randomness can cause and how each is handled
(`skills/write-math-spec/`, *Algorithm*). The known gaps are listed at the end of
`skills/manage-randomness/`, each to be settled by the work that first meets it.

### Spawn-configuration gate vs autonomous invocation [skills]

*Opened 2026-06-11, dismissed 2026-12-12*

The gate works fine as it is (MB). `skills/red-team/SKILL.md` §1 already makes the wait
for an explicit "go" unconditional; the skip of 2026-06-10 is the only one recorded.

### Review brevity and epistemic-tag conventions after 3 sessions [conventions]

*Opened 2026-10-01, resolved 2026-12-12*

Both conventions are kept: they work well enough for now (MB).

### Wire experiment commit hashes through to the report automatically [conventions]

*Opened 2026-05-20, resolved 2026-12-11*

Experiment 002's `run.py` records the commit and the `src/infomax` tree hash in
`provenance.json`, and its `REPORT.md` quotes the recorded hashes rather than
hand-edited ones.

### Test traceability to spec sections [conventions]

*Opened 2026-05-17, resolved 2026-12-11*

Spec 002's property-to-tests table (§5.1, per `skills/derive-test-suite/`) maps each
property to its tests, and its test docstrings name the sections they verify.

### Experiment-to-spec-commit traceability [conventions]

*Opened 2026-05-17, resolved 2026-12-11*

Experiment 002's `provenance.json` records the spec's last commit (`spec_commit`), and
its `REPORT.md` names it.

### Handle parallel work tracks via separate handoffs [conventions]

*Opened 2026-05-18, dismissed 2026-12-11*

Never applied. Parallel tracks now run as separate sessions in the Claude app, each with
its own context.

### AGENTS.md should mention red teaming in a dedicated section [conventions]

*Opened 2026-05-20, dismissed 2026-12-11*

Superseded: `skills/red-team/SKILL.md` opens with a table of the stages, AGENTS.md's
*Test gates* and roster name them, and `meta/workflow-overview.md` shows where each
runs.

### Apply symbol-choice rules to older documents [conventions]

*Opened 2026-10-04, dismissed 2026-12-11*

Older documents stay as they are, since artefacts older than a convention are not
backfilled (MB, 2026-12-11). The notation of specs 000 and 001 is recorded as KI-000-3
and KI-001-1 in `specs/known-issues.md`, for whoever builds on them.

### Skills vs. workflows: maintain the boundary [conventions]

*Opened 2026-05-18, resolved 2026-12-11*

The boundary had eroded: annotation, resolution and the result stage's upstream check
were written in both a skill and a workflow, and the paste-in prompts went unused.
`workflows/` was merged into `skills/` (red-team stages into `skills/red-team/`,
`implement-spec` with `write-implementation`, the wake-up prompt into
`skills/start-session.md`).

### Settle on transcript-capture conventions [conventions]

*Opened 2026-05-17, dismissed 2026-12-11*

Transcripts stopped being captured after 2026-05-19, and nobody read them back. Claude Code
keeps its own session logs locally. `transcripts/` was removed from the tree and is now
gitignored, since the repo is public (infrastructure audit, 2026-12-11); git history still
holds it.

### Default to lightweight PDF tools in skills [skills]

*Opened 2026-05-16, dismissed 2026-05-24* 

Deemed unimportant by the human.

### Session-resume rhythm and wake-up cost [conventions]

*Opened 2026-05-18, dismissed 2026-05-24*

Other issues basically cover this.

### Codify Claude Code session-start prompt [skills]

*Opened 2026-05-18, resolved 2026-05-24*

This has been done in a worflow file.

### Clarify red-team resolution workflow in skills [skills]

*Opened 2026-05-18, resolved 2026-05-24*

This has been done.

### Add red-team skills to bootstrap.py [bootstrap]

*Opened 2026-05-16, resolved 2026-05-24*

Resolved in the v2 bootstrap pass on 2026-05-24. All four red-team
skills (`red-team-spec`, `red-team-tests`, `red-team-implementation`,
`red-team-result`) are now seeded by `bootstrap.py`. The originally
proposed `## Red-teaming` section in `AGENTS.md` was not added as a
separate section; the test-gates section and the explicit references
to red-team skills throughout the conventions and reproducibility
sections cover the same ground.

### Add macOS git HTTP/1.1 fix to bootstrap.py [bootstrap]

*Opened 2026-05-16, resolved 2026-05-24*

Resolved in the v2 bootstrap pass on 2026-05-24. `bootstrap.py` now
calls `git config http.version HTTP/1.1` on Darwin after `git init`,
with a printed note explaining the workaround on macOS and a
shorter explanatory note on other platforms.

### Bootstrap should set up uv + pyproject.toml [bootstrap]

*Opened 2026-05-18, resolved 2026-05-24*

Resolved in the v2 bootstrap pass on 2026-05-24. `bootstrap.py` now
seeds a minimal `pyproject.toml` (project name, `requires-python =
">=3.11"`, empty `dependencies`, `dev` dependency group with `pytest`
and `ruff`) and invokes `uv sync` at the end of bootstrap. If `uv` is
not on PATH the script prints an install pointer and continues; if
`uv sync` fails (e.g. no Python 3.11 available) the script reports
the error and continues, leaving the labmate to fix the issue and
re-run `uv sync` themselves. Specific Python version pinning remains
at `>=3.11`; tighter pinning can wait for a concrete reason.

### Next bootstrap revision: skills, tutorials, uv, macOS fix [bootstrap]

*Updated 2026-05-18, resolved 2026-05-24*

Resolved in the v2 bootstrap pass on 2026-05-24. All bundled items
landed: red-team skills, macOS git fix, uv setup, the
`manage-randomness.md` skill, the `tutorials/` directory (`README.md`,
`uv.md`, `gh.md`, `rng-passing.md`, and the `math/kkt.md` math
explainer), and the current `AGENTS.md` seed content (which already
includes the reproducibility section, the iron-rules section, the
test-gates section, the dependencies/uv section, and the
status-transition direction asymmetry). The original three procedural
skills (`write-math-spec`, `derive-test-suite`, `document-experiment`)
were not refreshed in this pass and have been split off into their
own follow-up entry; see "Bootstrap still ships pre-evolution copies
of three procedural skills" under Open.

### Bootstrap still ships pre-evolution copies of three procedural skills [bootstrap]

*Opened 2026-05-24, resolved 2026-05-24*

Resolved manually.
# AGENTS.md — Project handbook for human and AI collaborators

> Read first by Claude Code (and other agentic tools) at the start of every
> session, and the entry point for any human collaborator. Keep it short,
> opinionated, and current. When a convention changes, update it here first.

## What this project is

`dynamic_infomax` is a research project in [theoretical ML / representation
learning]. Replace this paragraph with a one-paragraph description of the
specific research question once it's stable.

## How we work

Claude is a collaborator, not an autocomplete. The goal is not code produced
faster but **reliable scientific understanding** that a supervisor, a
reviewer, or a future collaborator can audit. Hence:

1. **Math first, then code.** Nontrivial code is preceded by a spec in
   `specs/` stating the math and the algorithm in prose. The spec is the
   contract; the code is one implementation of it.
2. **Tests as specification.** The test suite is written before the
   implementation and doubles as executable documentation.
3. **Diagrams where prose fails.** Architecture, data flow, and mathematical
   structure get a diagram in `diagrams/` (Mermaid for flowcharts, TikZ or
   SVG for math).
4. **Honest review.** Reviewing what you don't understand is delegation in
   review's clothing. When content touches mathematics the human does not
   yet command, flag the gap (`> M?:`, see *Epistemic tags*) rather than
   wave it through. Growing the human's command of the mathematics is a goal
   of the project, not a side-effect.
5. **Brevity.** The human's attention is the project's scarcest resource.
   See *Brevity*.
6. **Marked provenance.** Every claim is either shown or tagged with how we
   know it. See *Epistemic tags*.

### Session types

Every session starts with one main intention, either **science** (specs,
notes, code, tests, experiments) or **meta-science** (`AGENTS.md`, `skills/`,
`meta/`: how we work and communicate). Declare it in the first
message and in the handoff, and carry it forward. Branching into the other
territory is fine when the work calls for it: keep those changes in their own
commits and name them in the handoff. An item from the other territory left
unhandled becomes an entry under "Open" in `meta/workflow-issues.md` (title,
date, category, one paragraph) or, for science, a GitHub issue or the handoff.

### Brevity

The ideal is Seb Krier's one-page *On Brevity*
([2026](https://x.com/sebkrier/status/2104286780304617912/photo/1)): an
abstract, an introduction reading "See abstract", and a single reference, to
Pascal's apology for a letter made long because he lacked the time to make it
short. Or, as was said of Ulysses Grant's orders: not one unnecessary word,
and no one could mistake the intent.

Text too long to review does not get reviewed; it gets waved through. So:

- **Intent first.** Anything written for human review opens with at most
  three lines: what it claims, and what the reader must decide.
- **The necessity test, continuously.** For each passage, ask whether the
  argument needs it. If not, move it to a footnote, where the human may
  delete it, or delete it outright. There are no word budgets: the test is
  necessity, not length.
- **Core and apparatus.** The core holds every claim the argument rests on;
  it is what the human reviews. The apparatus (footnotes, appendices,
  sibling files) holds only *support* for claims the core already states:
  derivation steps, alternatives considered, provenance, minor findings.
  Each apparatus item is pointed to from the core claim it supports. A
  load-bearing claim found only in the apparatus is a defect; red-teams
  check for it.
- **Readable top to bottom.** A linear reader must be able to parse every sentence:
  each symbol, acronym, label (test IDs, finding IDs) and document nickname is defined
  or linked at or before its first use. Forward references are explicit pointers
  (`see §4.1`), never bare use.
- **Define once, link everywhere.** Terms a computational neuroscientist, cognitive
  scientist or theoretical ML researcher may not know are defined in `GLOSSARY.md` and
  linked at first use in each section, not defined inline. A document defines only its
  own core objects. Glossary entries link to each other the same way.
- **Deletion is cheap.** Git is the archive. Cut freely; the human sees the
  cuts in `git diff`.
- **Archives are not reading obligations.** Resolved red-team files are records.

### Epistemic tags

Mark *how we know* a claim, not how sure we feel: a provenance claim can be
checked, a stated probability cannot. An unmarked claim means "shown in this
document, or checked by code or a test". Anything else is tagged:

- `[read: source §X]` — the source was opened and says this.
- `[recalled]` — from memory; not checked.
- `[guess]` — conjecture.

A load-bearing `[recalled]` or `[guess]` gets a footnote naming what would
settle it: `[guess][^4]` with `[^4]: settled by computing b(θ) at d = 10.`
Use GFM footnotes (`[^n]`); they can later render as sidenotes. A reference
you cannot pin down is `[CITATION NEEDED]`, never invented.

The tags route attention: unmarked claims are cheap to accept, tagged ones
are where review goes, and `grep -rn '\[guess\]'` lists the project's
epistemic debt. They apply in chat too, where Claude also says what would
change its mind about a load-bearing claim. Existing documents get tags when
next revised.

The human's mirror is `> M?:` ("I can't evaluate this") in any review of
LLM-generated content (see `skills/red-team/SKILL.md` §7). Claude then writes an explainer
calibrated to what the evaluation needs: in chat, or in `tutorials/` if the
concept recurs.

If a spec is ambiguous, ask. If a result seems too good, double-check.
Confident-sounding wrong content is the failure mode this project exists to
avoid.

### Iron rules

Constraints on what may happen at all, binding every session, skill, and
workflow; a conflicting skill or workflow loses. The list stays short: a rule
is added only when a failure mode has recurred enough to justify another
always-active constraint, and each rule cites the failure that motivated it.

#### IR-1 — Missing structural context: stop and ask, don't reconstruct

**Rule.** When the *structure or format* of requested output is determined
by a repo artefact (an existing file's conventions, a skill's prescribed
shape, a spec's section layout, a log's entry format) that is not in
context, stop and ask for it. Do not reconstruct the structure from priors.

This binds even when the request feels urgent; a plausible structure can be
guessed with high confidence; the work is "just a draft" or "a starting
point"; reading the artefact looks like a soft prerequisite ("if you have
access, also look at..."); or the artefact was mentioned but not attached,
as though the human assumed access.

**Scope.** Structural context only: formats, conventions, file layouts, the
shape of an entry in an existing list, a spec's section structure, a skill's
voice. Not covered: *content* shaped at the margin (a stylistic preference,
a terminology choice), where one flagged best guess is allowed and often
preferable; *adjacent* artefacts the human did not name as required (asking
for everything is its own failure mode); *unknowable* facts, where you
proceed and flag the uncertainty.

**Action.** (1) Name the missing artefact. (2) Name what depends on it.
(3) Stop: no partial draft, "rough version", or "starting point" of the
structure-dependent work in the same response. Conversation and unrelated
work are fine.

**Anti-pattern.** "I'll write a generic version and you can adapt it to your
existing format." The human can adapt anything; what they cannot recover is
the time spent reading a misformatted draft.

#### IR-2 — Hours of compute: look for minutes first

**Rule.** Before running a computation expected to take hours or more, or
planning around one, spend a few minutes looking for a way to bring it down
to minutes. That holds for one run, or a sweep summed over its cells. Look
for a cheaper algorithm or estimator, a precision matched to what the
conclusion needs, reuse across cells, or a smaller design that answers the
same question. Motivating failures, spec 002: the cheap cell's cast went from
over 40 minutes to 5 once someone looked (2026-11-25). The `p_proj` sampler
went from 20-minute Julia chains per seed to seconds per cell by importance
sampling, after hours of chain runs had been spent on it first (2026-11-26).

**Memory counts with time.** On a fixed machine, peak memory sets how many
computations run side by side, so it is wall time too. Estimate both; a
computation that holds gigabytes it does not need gets the same few minutes of
looking. Motivating failure, spec 002: §3.3's split held the posterior weights
of every draw at once, about 7 GB at tier 0's 500 draws at `D = 4`, while the
suites ran on two or three workers and the experiment's scheduler budgeted
around such peaks. Batching made it 304 MB, bit-identical (DD-K4, 2026-11-27).

This binds even when the slow route is the one a spec or a reference
implementation prescribes, the hours cost only machine time, or the run is
already planned. Exploration runs at the speed of the loop. An hour-scale
computation gets run once and believed; a minute-scale one gets varied,
checked and understood. That is the difference between a principled
conclusion and a shot in the dark.

**Scope.** Computations whose results feed a conclusion: experiments,
sweeps, reference fixtures, test suites. Not installs or downloads. The check
is minutes, not a redesign. Its output is a cheaper route, or one sentence on
why none was found.

**Action.** (1) Estimate the cost: wall time, or evaluations times their
rate, and peak memory against the machine's and the parallel runs'. (2) At
hours or more, or at a peak that limits the runs side by side, spend a few
minutes on alternatives, measuring where measuring is cheap. (3) Report the
estimate, what was tried, and the route chosen. A speed-up that changes what is computed (an estimator, a
tolerance, the design) is a content change, and goes to the human like any
spec change.

**Anti-pattern.** "This will take about five hours; I'll start it in the
background." Starting it costs nothing. The hours it takes, and the checks
nobody runs because of them, are the cost.

#### IR-3 — Non-finite values fail loudly, at the line that makes them

**Rule.** No computation may produce a NaN, silently or otherwise; a NaN means a bug,
and the bug is fixed where the NaN arises, never patched where it lands. An infinity
is allowed only as a true value (the log of a weight that is exactly zero, a divergence
that is truly infinite), justified at the site; never as a flag (MB, 2026-11-29).
Warnings and floating-point errors are never silenced by default.
Motivating failures, all in spec 002: a NaN in `p_lat`'s solve (implementation
red-team, Stage 3c) was patched by defining `inf − inf` as `+inf` rather than traced;
the infinity it kept, the kernel table's flag for an empty mixture, then broke every
Newton step on the square cone `D = 3`, and the solver reported convergence with 320
candidates uncovered and 14 nats of violation (2026-11-29). Before them: Jeffreys'
density overflowed to `−t·∞·0 = NaN`, and the runner's workers discarded every warning.

This binds even when the NaN or infinity "cannot reach" a result, the warning is
known noise, a fallback value looks harmless, or the code already guards the next
line.

**Scope.** All code in `src/`, `tests/` and `experiments/`.

- *NaN.* Numpy raises on invalid operations, division by zero and overflow (the
  package sets it on import); where numpy cannot see (numba kernels, linear algebra,
  compiled scipy, plain Python floats), values are checked finite at the boundary.
- *Infinity.* A true value only, and the site says why the result is truly infinite and
  where it is consumed without being misread. Never a flag or a sentinel, even one read
  only by comparisons: a flag read as a number is one consumer away from the failure
  above. Mark the state with a boolean mask, a status array or an explicit branch. An
  infinity a library returns as a flag (`cKDTree.query` beyond `distance_upper_bound`)
  becomes a mask on the line that receives it.
- *Log of zero.* `−inf` for an exactly zero weight is a true value, but compute it
  without the warning where a cheap way exists (take the log of the positive entries
  only); suppress the warning only where none does.
- *Suppression.* Every `np.errstate(... "ignore")`, warnings filter or bare `except`
  carries, at the site, a justification: what is suppressed, why it is harmless there,
  and where the value is consumed. Blanket suppression is never the default; record
  warnings instead of discarding them.

**Action.** (1) When a NaN or an unexpected infinity appears, find the operation that
made it and why its operands were what they were. (2) Fix that cause; do not redefine
the arithmetic that exposed it. (3) Add a test that the case now stays finite.

**Anti-pattern.** "`inf − inf` gives NaN here, so take it as `+inf`." The NaN was the
symptom; the infinities were the bug, and they went on to break the next consumer.

#### IR-4 — A spec stays small enough to hold in mind

**Rule.** A spec answers one question, with the fewest concepts that can answer it. A
concept is whatever the reader must keep in mind to judge the rest: a prior, a model, a
score, a condition, a tier, a definition. Anything the question can be answered without is
non-essential. It stays out by default, and goes in only when the human decides it is
worth its cost in the reader's mental capacity. Motivating failure: at some 3,600 lines,
spec 002 was too large for a review to be useful, because of the number of its concepts
more than its length (MB, 2026-11-21); it closed at 4,375.

This binds even when the addition is small, cheap to compute, already supported by the
code, interesting, or asked for by a red-team finding. Each addition looks affordable
alone; the cost is in the sum, and every later section pays it again.

**Scope.** Specs, and what grows out of them: test suites, experiments, reports. A
correction to what is already there is not an addition.

**Action.** (1) Before writing, agree the question and the smallest cast with the human,
and say what each member is needed for. (2) Before adding a concept, say what the question
loses without it. If nothing, leave it out: give it a line in `notes/parked_ideas.md`, or
propose a follow-up spec. If it still seems worth having, ask the human, naming what it adds
to keep in mind and what could go in exchange. (3) When the human can no longer hold the
spec in mind, stop adding, and propose a cut or a split by question.

**Anti-pattern.** "The code already handles it, so adding one more prior costs almost
nothing." It costs the reader one more thing to hold, in every comparison from then on.

## Directory map

- `GLOSSARY.md` — definitions of terms used across the repo; documents link here.
- `notes/` — ideas and sketches we develop; `notes/README.md` maps where each came from
  and what it fed. `notes/proto-specs/` holds a stub for each direction that could become
  the next spec.
- `resources/` — pre-existing material: papers, prior drafts, LaTeX sources.
- `literature/` — map of the field: clusters of prior work, what our claims take from
  each, and what the human should read.
- `specs/` — math and algorithm specifications: what we will do, before code.
  `specs/known-issues.md` lists problems found in closed specs since they closed.
- `src/` — implementation code. `tests/` — one test suite per `src/` module.
- `experiments/` — one subdirectory per experiment, each with its own `PLAN.md`.
- `empirics/` — behavioural evidence on which priors humans and animals use; same line
  of thinking as the specs, but no spec depends on it.
- `docs/` — user-facing documentation of each spec's artefacts.
- `diagrams/` — Mermaid, TikZ, SVG.
- `skills/` — procedures for Claude, one folder per skill, each linked from
  `.claude/skills/` so Claude Code loads it (see `skills/README.md`).
- `tutorials/` — explainers for tools and mathematics.
- `meta/` — notes about the workflow itself; material for the eventual guide.
  `meta/workflow-overview.md` maps how the stages and skills fit together.
- `bootstrap.py` — the workflow (AGENTS.md, skills, tool tutorials, templates) packed
  into one script that sets up a new project in this shape; `--refresh` repacks it.

## Conventions

### Nontrivial requests

1. **Plan first.** A short markdown plan before editing files: the files that
   will change, the order, open questions. Wait for confirmation unless the
   task is small and reversible.
2. **Spec before code** for new mathematical content or a new algorithm.
3. **Tests before implementation**, even if rough.
4. **One artefact per concern.** Don't mix data processing with
   visualisation, or spec with code, in one file.

### Test gates

From spec design to verified implementation, in order:

1. **Spec written**, including its **eye test**: a figure a human inspects
   for qualitative correctness (`skills/write-math-spec/SKILL.md`).
2. **Test suite derived** from the spec, with a property-to-test table and a
   standalone eye-test file (`skills/derive-test-suite/SKILL.md`).
3. **Test suite red-teamed** before any implementation is written.
4. **Implementation written** against the red-teamed tests.
5. **Eye test run and human-approved** before the quantitative suite. If it
   fails, debugging comes first; running the full suite as a debugging aid
   is an active choice, not the default.
6. **Full test suite run** only after the eye test passes.

The eye-test gate exists because quantitative tests can all pass while the
implementation is qualitatively wrong (e.g. optimising the right objective
along the wrong dimension); a glance at a figure is the cheapest catch. The
procedures are in `skills/`: `implement-spec` covers steps 4–6.

### Certificates

Tests check the code on inputs chosen in advance; a conclusion rests on the inputs
actually run, and every code change makes new outputs. So where a computation decides its
own convergence (a solver, a sampler) and its output must satisfy a condition that is
cheap to check, the spec's report section states that condition as a **certificate**:
checked on every output a conclusion rests on, by code that shares nothing with the
computation, and failing loudly. A certificate catches gross failures; precision stays
the tests' job. Motivating failures, spec 002: the capacity solver reported convergence
with 14 nats of violation, which its own check could not see (2026-11-29); before that, a
silent round cap stopped three of five builds (red team F2, 2026-11-27).

### Code style

Python 3.11+. Type hints on any function that crosses module boundaries.
`ruff` for linting and formatting (config goes in `pyproject.toml`). Numerical
code uses `numpy` / `pytorch`; specs stay framework-agnostic.

### Dependencies

The environment is managed by [uv](https://docs.astral.sh/uv/).

- **Never `pip install`.** `uv add <pkg>` for a runtime dep; `uv add --group
  dev <pkg>` for tooling the algorithms don't use (PDF reading, plate
  diagrams). `uv add` updates `pyproject.toml` and `uv.lock` atomically.
- **Commit `pyproject.toml` and `uv.lock` together**, with a message naming
  what the dep is for.
- **Run `uv sync` before committing** a dependency change, to confirm the
  lockfile resolves and the deps import.
- **System-level installs** (`brew install`, installer scripts) the project
  depends on get a line under *Local setup* in `README.md`, in the same task.
  Deliberately avoided installs (e.g. poppler, in favour of `pypdf`) go under
  "What we deliberately don't install".

### Git

One logical change per commit: imperative mood, first line under 72
characters, optional body with the *why*. Never commit secrets or
session transcripts (see `.gitignore`). `meta/` is committed: it is the record of
how we worked. All work is done on the main branch: no other branch or worktree is
created without the human's explicit instruction, and a worktree the harness creates at
session start is torn down first, after switching back to main.

### Repo consistency

The rules that keep the repo's parts in step (skill links, paths that resolve, spec
structure, one test suite per module, …) are listed in
`skills/check-consistency/SKILL.md`, each with the convention or the drift behind it, and
checked by its script. It runs weekly, as a report-only scheduled task in the Claude app
(Mondays), and after moving or renaming files. At each spec's close it also brings
`meta/workflow-overview.md` and `bootstrap.py` up to date. A rule is added
when drift turns up that a check would have caught.

### Spec status changes

`draft → reviewed`: the human only, by direct edit. `reviewed → draft` or
`needs-revision → draft`: whoever revises flips the status in the same edit;
Claude does this automatically, without being asked.

### Human summary (§0.1)

Every spec opens with `### 0.1 Human summary`: the human's outline, in the human's own
words, of every main point the spec tries to get at. The rest of a spec is mostly
Claude's writing; §0.1 is the fully human part it answers to. It is an outline, so it
need not carry technical detail.

- **Claude never edits §0.1**, not even a typo, and writes no comment inside it. In a new
  spec it leaves the heading with a one-line placeholder for the human.
- **Claude checks the body against §0.1** whenever it reads or edits the spec. It looks
  for a main point of the body that §0.1 misses, a statement in §0.1 that the body
  contradicts or does not support, and a body that has drifted from §0.1's aim.
- **A mismatch comes first.** Claude raises it at the top of its next message, before
  anything else it reports about that spec, saying where §0.1 and the body each stand.
  Which side changes is the human's decision; work whose content depends on that
  decision waits for it. A mismatch still open at the end of a session goes in the
  handoff.

### Known issues of closed specs

Closed specs are not reworked when a later check finds a problem in them, their tests,
code or experiment: the finding goes into `specs/known-issues.md`, under its spec, and
waits there. Work that builds on a closed spec (its definitions, code or results), or
reopens it, reads that spec's entries first and puts any that could bear on the work in
front of the human before relying on it: in a new spec, in §0
(`skills/write-math-spec/SKILL.md`); in a session, at the top of the opening summary.

### Red-team reviewer roster

Red-team sub-agents are the project's main quality gate, so they run on the
strongest available configuration, not the session default:

- **Model.** The two latest models intended for *conceptual* work: the
  newest is the primary/default, the second the independent diversity pass
  (`skills/red-team/SKILL.md` §1).
- **Effort.** Always the highest available tier.

Neither fact is machine-discoverable; this table is the single source of
truth. The main agent sets effort at spawn from it (`skills/red-team/SKILL.md` §2);
the model is inherited from the session and checked by the human at the
spawn-configuration gate (§1).

| Approved red-teamer (declared identity) | Role | Highest effort tier | Availability |
|---|---|---|---|
| Claude Fable 5.2 | conceptual — experimental | Max | not included in Pro tier without usage credits |
| Claude Opus 5.5 | conceptual — primary | Max | all paid tiers (not free) |
| Claude Opus 5 | conceptual — diversity | Max | all paid tiers (not free) |

Mechanical sibling red-teams (tests, implementation) may use a cheaper model
(the latest Sonnet); the conceptual spec red-team does not.

**Last verified:** 2026-12-11 (human), except Fable 5.2's tier and availability,
carried over from Fable 5.1, and Opus 5's availability, carried over from Opus 4.8
(row changed 2026-12-14, MB). The spawn-configuration gate prints
this table at every invocation and refreshes this date on "go", so a stale
roster (a model shipped, a tier changed) is caught by the human noticing it,
not by an automated check. Update the cells by direct edit.

## Reproducibility

Strict from the first line of code, never retrofitted:

1. **Environment via uv.** Dependencies declared in `pyproject.toml`, pinned
   in `uv.lock`; labmate setup is `uv sync`. No system Python, no installs
   outside the project venv.
2. **No global random state; every result provenance-recorded.** All
   randomness flows through explicitly passed generators; every experiment
   has a recorded seed; every run writes `provenance.json` (git hash, package
   versions, spec commit hashes). Details in `skills/manage-randomness/SKILL.md`.

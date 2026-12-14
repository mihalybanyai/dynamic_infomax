---
name: check-consistency
description: >-
  Check that the repo's parts are in step: skills linked and in the standard
  format, paths in live documents resolving, spec structure, a test suite per
  module, experiment plans, diagram pairs, the notes map, uv only, nothing
  committed that should not be, and a comment on every warning suppression. Use
  weekly, at each spec's close, after moving or renaming files, or when asked to
  check the repo's consistency.
---

# Check repo consistency

Each rule below keeps two parts of the repo in step that drift apart when one is changed
without the other. Rules `C…` are checked by
[scripts/check_repo.py](scripts/check_repo.py) in a few seconds; rules `M…` need a reader;
rules `S…` run only at a spec's close.

## Procedure

A weekly scheduled task in the Claude app (Mondays, 09:00) runs this procedure in
report-only mode: it changes nothing and lists every fix or removal as a proposal.

1. Run `uv run python skills/check-consistency/scripts/check_repo.py`. It prints PASS or
   FAIL per rule, with the offending items, and exits 1 on any FAIL.
2. For each failure, fix it if the fix is mechanical and has one right answer (a stale
   path in a live document, a missing link). Otherwise list it for the human with the fix
   you propose. Never edit a record to make a rule pass: specs, red-team reports,
   handoffs, codegen logs and resolved workflow issues keep the paths they were written
   with. Spec edits follow `skills/write-math-spec/SKILL.md`; §0.1 is never edited.
   A finding in a closed spec, its tests, code or experiment is not fixed in place: once
   the human agrees, it goes into `specs/known-issues.md` and becomes an exception.
3. Do the manual rules.
4. Report one line per failing rule: what you fixed, and what waits for the human.

## Rules

- **C1. Skills are linked.** Every skill folder `skills/<name>/` has a link
  `.claude/skills/<name> → ../../skills/<name>`, and `.claude/skills/` holds nothing
  else. *Why:* Claude Code loads skills only from `.claude/skills/`, while the skills stay
  public in `skills/` (MB, 2026-12-11).
- **C2. Skills follow the standard.** Each `SKILL.md` opens with frontmatter whose `name`
  equals its folder name (lowercase letters, digits, hyphens) and whose `description` has
  at most 1024 characters; it stays under 500 lines; `skills/README.md` lists it.
  *Why:* the Agent Skills format [read: agentskills.io/specification], so the skills work
  in other tools and repos.
- **C3. Live paths resolve.** Every repo path (backticked, or bare with a file
  extension) and relative link in a live document points at something that exists,
  heading anchors included. Live: `AGENTS.md`,
  `README.md`, `GLOSSARY.md`, `notes/README.md`, `skills/`, `tutorials/`,
  `docs/*/README.md`, and the links (not the bare paths, which may name files proposed or
  gone) in the Open and Parked sections of `meta/workflow-issues.md`. *Why:* moving the skills on
  2026-12-11 left about 70 stale paths, found by hand.
- **C4. The lockfile is in sync.** `uv.lock` matches `pyproject.toml`. *Why:*
  `AGENTS.md`, *Dependencies*; the Stop hook meant to enforce it never blocks
  (`meta/audit-2026-12.md`).
- **C5. Specs have their structure.** Each spec from 002 on has a status table whose rows
  link to its own headings, with status `draft`, `reviewed`, `needs-revision` (or `n/a`
  for the revision log), and a `### 0.1 Human summary`. *Why:* `AGENTS.md`, *Spec status
  changes* and *Human summary (§0.1)*. Specs 000 and 001 predate the format.
- **C6. Every module has a test suite.** Each module in `src/infomax/` is imported by a
  file in `tests/`. *Why:* `AGENTS.md`, *Directory map*: one test suite per `src/` module.
- **C7. Every experiment has a plan.** Each `experiments/NNN-*/` has a `PLAN.md`. *Why:*
  `AGENTS.md`, *Directory map*; `skills/document-experiment/SKILL.md`.
- **C8. Diagrams come in pairs.** Every script in `diagrams/` has its rendered `.svg`
  committed beside it, and every `.svg` its script. *Why:* the script is the source of
  truth and the SVG what a spec embeds (`skills/write-math-spec/references/visuals.md`).
- **C9. The notes map is complete.** `notes/README.md` names every note in `notes/`.
  *Why:* `AGENTS.md`, *Directory map*.
- **C10. uv only.** No live document or code tells anyone to install with pip. *Why:*
  `AGENTS.md`, *Dependencies*; the spec-writing skill told readers to install daft with
  pip until 2026-12-11.
- **C11. Nothing on the never-commit list is tracked:** transcripts, `__pycache__`,
  compiled Python, experiment `output/`, `.venv`, `.env`, keys, `settings.local.json`.
  *Why:* `AGENTS.md`, *Git*; the transcripts were removed from the public tree on
  2026-12-11.
- **C12. Suppressions carry a comment.** Every `np.errstate(... "ignore")`, "ignore"
  warnings filter, and bare or blanket `except` in `src/`, `tests/` and `experiments/`
  has a comment at the site. *Why:* IR-3. The check sees only that a comment is there;
  whether it justifies the suppression is for the reader.
- **M1. The red-team roster is current.** Compare the newest Claude models with the
  roster in `AGENTS.md`; a mismatch goes to the human, who edits the table. *Why:* the
  roster is not machine-discoverable, and Fable 5.2 had shipped unlisted by 2026-12-11
  (`meta/audit-2026-12.md`).
- **M2. Skills match practice.** Compare each skill's Output section with what the
  latest spec and experiment actually produced. *Why:* on 2026-12-11
  `document-experiment` still prescribed a `README.md` after each run, while experiments
  write a `REPORT.md`.
- **M3. The README to-do lists hold nothing stale.** For each item under *TODO* and
  *Artifacts in need of action* in `README.md`, check whether it is done or moot (the git
  log, the artefact's status, `notes/README.md`); remove those, and list the removals in
  the report. Add nothing: the lists are MB's reminders to self, so work need not appear
  there to be done. *Why:* on 2026-12-11 three of their thirteen items were already done.
- **M4. The parked ideas are still parked.** For each entry of `notes/parked_ideas.md`, look
  for work that has overtaken it since its date: a note, a proto-spec, a spec, an experiment's
  report, or a later entry that answers it, builds it, or contradicts what it assumes. A link
  from a proto-spec does not count: the stub draws on the entry, which stays. For each one
  overtaken, name what overtook it and propose one of three: delete it, cut it to what is still
  open, or replace it by a pointer. MB decides, and links to a deleted entry are repointed
  (`grep -rn 'parked_ideas.md#'`). *Why:* MB's request, 2026-12-13; that day the entry on
  particle `p*` still offered spec 002 a Python solver beyond the grid, which spec 002 had
  built in November.

## At a spec's close

`bootstrap.py` and the workflow overview are updated once per spec, not weekly (MB,
2026-12-11). When a spec closes, run the script with `--spec-close`, bring
`meta/workflow-overview.md` in line with what the spec changed in the workflow, then run
`uv run python bootstrap.py --refresh` so the pack carries the updated files.

- **S1. `bootstrap.py` is current.** Its pack holds the repo's current workflow files.
  *Why:* the old bootstrap shipped copies of skills that had diverged for six months
  (`meta/audit-2026-12.md`); MB chose to keep it updated rather than retire it.
- **S2. The workflow overview names every skill.** `meta/workflow-overview.md`
  mentions each skill folder by name. *Why:* the overview went unchanged from
  2026-05-19 through every restructuring after it; MB chose to keep it updated.
- **S3 (manual). The workflow overview matches the skills.** Read it against the skills
  and `AGENTS.md`'s *Test gates*: each step, artefact path and human decision it shows
  should still be what the skills prescribe. *Why:* S2 sees only names; a renamed stage
  or a moved artefact needs a reader.

## Adding or changing a rule

A rule is added when drift turns up that a check would have caught, and it cites that
drift or the convention it enforces. Its check goes into `scripts/check_repo.py` under the
same ID, or it is a manual `M…` rule when it cannot be mechanised; a rule that only needs
checking once per spec is an `S…` rule. Rules change like any
convention: by the human.

## Exceptions

An item that should not fail its rule goes into `EXCEPTIONS` in the script, with its
reason; the run still lists it, marked `~`. There are two kinds:

- **Older than the convention.** Artefacts made before a convention existed, or in its
  first days, are not backfilled (MB, 2026-12-11).
- **Known issues.** A finding recorded in `specs/known-issues.md` waits there until a
  spec builds on it; its reason is the entry's ID. When the entry is addressed, its
  exception is deleted.

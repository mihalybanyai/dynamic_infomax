# skills/

Each folder here is a procedural skill that Claude follows when the relevant task comes
up, in the [Agent Skills](https://agentskills.io/specification) format: a `SKILL.md`
whose frontmatter gives the skill's `name` and a `description` of what it does and when to
use it, plus any files the procedure points to. The skills live here, in plain view,
because they are among the most reusable things this project makes. Claude Code finds them
through one link per skill in `.claude/skills/` (`.claude/skills/<name> →
../../skills/<name>`), which loads each description at session start and makes the skill
callable as `/<name>`. A skill holds the whole procedure for its task, including the steps
that wait for the human.

## Current skills

- `start-session/` — opening a session (handoff, artefact, §0.1 check, summary, wait) and
  ending it (file what is open, rewrite the handoff, commit)
- `write-math-spec/` — turning an idea into a specification in `specs/`; the
  section-specific rules (typesetting, visuals, properties to verify, report) are in
  `references/`
- `derive-test-suite/` — going from spec to test suite before code
- `implement-spec/` — from a red-teamed test suite to a passing, documented
  implementation; and the conventions for any code in `src/` (fail loudly outside the
  regime, budget memory with time, no silent non-finite values)
- `document-experiment/` — structuring an entry in `experiments/`
- `manage-randomness/` — seeds, generators and provenance for any code
- `red-team/` — red-teaming an artefact and processing the annotated report.
  `SKILL.md` holds the shared core (spawn gate, sub-agent rules, report shape,
  annotation, deciding, spec edits, red marking, routing); `spec.md` (with its
  conceptual variant), `tests.md`, `implementation.md` and `result.md` hold what each
  stage attacks and how its decisions are applied
- `critique-prose/` — reading the human's own prose as a literary critic: notes in the margin
  and in chat, never an edit
- `check-consistency/` — the rules that keep the repo's parts in step, and the script
  that checks them

## Adding a new skill

1. Create `skills/<name>/SKILL.md`, `<name>` in lowercase letters, digits and hyphens.
2. Open it with frontmatter: `name: <name>` and a `description` (at most 1024
   characters) saying what the skill does and when to use it. Claude decides from the
   description alone whether to load the skill.
3. Write the procedure for Claude to follow, including when to stop for the human. Keep
   `SKILL.md` under 500 lines; move material only some steps need into files beside it
   (`references/` for text, `scripts/` for code), linked from `SKILL.md`.
4. Link it: `ln -s ../../skills/<name> .claude/skills/<name>`, and add it to the list
   above.
5. Run the consistency check (`check-consistency/`).

Skills should be discovered, not designed: when you find yourself repeating
the same instruction across sessions, extract it into a skill.

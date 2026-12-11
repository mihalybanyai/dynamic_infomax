# skills/

Each file in this directory is a procedural skill that Claude follows when the relevant
task comes up. Claude Code reads `AGENTS.md` first, then loads skills from here as needed.
A skill holds the whole procedure for its task, including the steps that wait for the
human; there is no separate folder of orchestrating prompts (merged in on 2026-12-11).

## Current skills

- `start-session.md` — opening a session: handoff, artefact, §0.1 check, summary, wait
- `write-math-spec.md` — turning an idea into a specification in `specs/`
- `derive-test-suite.md` — going from spec to test suite before code
- `implement-spec.md` — from a red-teamed test suite to a passing, documented
  implementation; and the conventions for any code in `src/` (fail loudly outside the
  regime, budget memory with time, no silent non-finite values)
- `document-experiment.md` — structuring an entry in `experiments/`
- `manage-randomness.md` — seeds, generators and provenance for any code
- `red-team/` — red-teaming an artefact and processing the annotated report.
  `README.md` holds the shared core (spawn gate, sub-agent rules, report shape,
  annotation, deciding, spec edits, red marking, routing); `spec.md` (with its
  conceptual variant), `tests.md`, `implementation.md` and `result.md` hold what each
  stage attacks and how its decisions are applied

## Adding a new skill

A skill is a markdown file, or a folder with a `README.md` when it has parts, with:

1. A clear name (kebab-case, .md extension)
2. A one-sentence description at the top (used for matching)
3. The procedure itself, written for Claude to follow, including when to stop for the
   human

Skills should be discovered, not designed: when you find yourself repeating
the same instruction across sessions, extract it into a skill.

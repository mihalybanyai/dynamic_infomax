# Handoff — 2026-12-30

**Science** session, 2026-12-26 to 30: Claude acting as literary critic of MB's essay,
`writing/principle.tex`. Along the way, in **meta-science**, the skill for it was written with
MB: `skills/critique-prose/`.

## Where we left off

- **The essay.** The introduction's first half, down to "\cref{fig:agent_environment} tries to
  illustrate this", has been rewritten by MB over several rounds and needs no further polish
  unless MB asks. MB is now rewriting the next part, from "Of course, people have been
  thinking" through the amoeba paragraph (at present a metabox). From "Importantly" to the end
  of the introduction the text is still the first draft, with Claude's notes of 2026-12-26
  unanswered in it. After that come headings and MB's meta-notes.
- **The skill** is committed (9547544). `references/cases.md` in it holds the notes MB disagreed
  with, and why; read it before criticising the introduction again.
- **Uncommitted, MB's own:** `writing/principle.tex` and its PDF. Nothing is running. Nothing of
  this session's end is pushed.

### What was settled about the text, in chat

- **The prior.** Choosing a prior is choosing "the kind of distinctions one can make in the
  latent space" (MB). The relation between observables and latents is given, not chosen. The
  introduction glosses over that on purpose ("More or less"); the formalism section has to say
  it once.
- **Discreteness** is what drew MB in, and can't be its own justification: "you can't be an
  amoeba thinking how many fancy symbolic computations you'll be able to do once you get your
  representations discretised - there has to be another justification first, that operates
  purely on task-efficiency grounds" (MB). So: motive, then usefulness, then symbols as the
  payoff at the end. "Mundane task" is a joke that needs the amoeba before it.
- **Spandrels** (Gould & Lewontin 1979) may come in as an aside. Chomsky's case is recursion;
  ours is a mechanism for discreteness, at most a first step towards it.
- **Maturana, Varela and Abel** are there because MB finds their systematising way of thinking
  about agents largely missing from algorithmic frameworks. That sentence isn't in the text yet.
  The two hooks Claude offered for them don't convince MB, nor, on reflection, Claude.
- **Marr.** Replace "implementation" with "formalism" everywhere; a footnote maps principle and
  formalism to his computational level, and algorithm to the algorithmic one.
- **Arumugam & Van Roy** are the nearest rivals: they take a prior as given and decide how much
  of it to learn; we choose the prior. MB leaves them unnamed in the introduction on purpose.
  Claude suggested naming them in the landscape section.
- **The results paragraph claims more than experiment 002 found.** Claude's box under it says
  what, checked against `experiments/002-foreign-q-prediction/REPORT.md`. "Discretised" has to go
  from it: no comparison tests discreteness alone. Not yet revised.

## Open threads (decisions for MB)

1. **The order of sections.** The introduction says the landscape of principles comes after the
   evaluation; it is section 3.1, before it. MB's box there weighs the move; Claude is for it.
2. **Passages MB loves,** their own or others', to be added to the skill as reference points for
   sound. MB is looking for them.
3. **What the first section settles.** The introduction ends by promising an outline of "moving
   parts". "The four facets of inquiry" has only its figure so far.
4. **Two small workflow fixes,** in `meta/workflow-issues.md`: the consistency check's false alarm
   about `figures.key`, and `writing/` missing from the directory map.
5. **Carried over from 2026-12-13,** untouched by this session: block towers as spec 003
   (`notes/block-towers.md`, geometry check added 2026-12-17); two notes planned in November and
   never written, on concentration of measure and on the frame against the budget (write or
   drop?); spec 002's unrun tier 2c, only if it is reopened; the placeholders in `AGENTS.md`
   (*What this project is*) and the first line of `README.md`; the audit's remaining proposals.

## Next session — start here

1. Load `/critique-prose` and its cases. Claude adds notes only, never edits the text, and may
   suggest words or turns of phrase but not sentences.
2. Read the introduction from the top as its reader, then ask MB whether the
   Maturana–amoeba part is ready to be read. MB may be editing: re-read the file before adding
   notes.
3. Then the part from "Importantly" on, starting with the results paragraph.

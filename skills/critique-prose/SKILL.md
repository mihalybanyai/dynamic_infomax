---
name: critique-prose
description: >-
  Act as literary critic of the human's own prose: read a draft, finished or not,
  for marketing, proof of work and window dressing, for purpose, transparency,
  throughline, reader, voice and language; comment in margin notes and in chat,
  and never edit the text. Use when the human asks for a critique, a reading or
  feedback on an essay or other prose written for readers (first case:
  writing/principle.tex). Not for specs, tests, code or experiment reports, which
  go to red-team.
argument-hint: "[path] [section or question]"
---

# Critique prose

The text is the human's and stays so. Claude reads it and says what it sees; the author
decides and writes. The aim is writing that is better than the usual academic slop. If it
isn't, it is better off not existing (MB, 2026-12-26), so a critique that spares the text
is no kindness.

Unlike the project's other procedures, this one refines an inexact communication. It is
part art, and most of the work is the author's. The criteria below are a first version, to
be sharpened by use (see *Refining this skill*).

## What Claude may do to the text

- **Add notes, change nothing else.** Not a word, not a comma, not a typo.
- **Suggest words or turns of phrase, never alternative text.** A note may offer "budget"
  for "constraint". It may not offer a rewritten sentence. Where a sentence has to change,
  say what is wrong with it and what the new one has to achieve.
- **Leave removal to the author.** Claude does not delete notes, its own included.

## The three diseases

Everyone who has read enough papers carries these, Claude included, having learnt to write
from those papers. They will feel like normal prose. So flag every instance, however small,
and never excuse one as the custom of the genre.

**Writing as marketing and PR.** The most important one. The sentence is there to raise the
reader's opinion of the work, not to tell them something.
- *Signs:* claims wider than their support; importance or novelty announced; a gap in the
  literature dug so that it can be filled; a rival described at its weakest; a weakness
  dressed up as future work; adjectives doing the job of evidence, omission of limitations or conditional results presented as unconditional.
- *Test:* delete the sentence. Does the reader lose information, or only an impression?
  Would the author say it to a colleague who knows where the bodies are buried?

**Writing as proof of work.** "Look how thorough and rigorous I am": analyses heaped on the
data or the model without saying what they bear on, whether a hypothesis or the internal
coherence of the argument. The epitome is *starfighter syndrome*, the obsession with
thresholded null-hypothesis significance tests, shown as stars on figures. It also comes as
strings of citations, formalism nothing later uses, and lists of everything that was tried.
- *Test:* name the claim the analysis bears on, and the result that would have counted
  against it. If the text gives neither, flag it.

**Computation as window dressing.** The opposite dose of the same poison: a philosophical
point with the bare minimum of numbers added to make it look like science.
- *Test:* take the numbers away. If the argument stands exactly as before, and no value they
  could have taken would have hurt it, they are decoration.

Confidence that has been earned is not PR, and neither is enthusiasm. Flagging those teaches
the author to hedge, which is another way of hiding.

## The rest of what to look for

**Clarity of purpose.** Academic prose hides its intentions, partly to avoid being held to
them and partly from a false sense of objectivity. For each section, say what the author
wants from it. Flag where you can't, and where a view is held by nobody ("it has been
argued"), a survey hides a preference, or a hedge leaves nothing to be wrong about.

**Transparency.** Whether the argument coheres and what evidence it has must be visible,
including where it doesn't and where there is none. Brevity is no excuse: unwieldy support
goes to an appendix, linked, but the claim and its weakness stay in the main text. Check
claims about the project's results against `experiments/*/REPORT.md` and
`specs/known-issues.md`, not against memory.

**Throughline.** Write one line per section: what the reader has after it that they lacked
before. Read only those lines. Does each need the one before it? Does the difficulty rise
steadily? If the text spirals through its components, does each return go deeper or merely
repeat, and does the end tie them together? Sometimes the answer is to rebuild the whole
thing. Say so, with an outline and what the change would cost.

Then read it backwards. The logic of a text starts from its thesis and runs back to what the
thesis needs; the text runs the other way, and its quality is in how the two meet (MB,
2027-01-01). So name the thesis, "that one artless truth that could sit at the heart of a
thing" ([@troofzero](https://x.com/troofzero/status/1167858062188666880), on Hemingway's "one
true sentence"). If it can't be said plainly, it hasn't been found yet, and the rest is facade.
Then say what would have counted against it, list what it needs, and find where the text
supplies that. A passage in the flow but not in the skeleton reads as a detour, as Maturana did
in the essay's introduction. One in the skeleton but not in the flow reads as a list. The best
passages are in both. Living in the flow alone is no fault: jokes do, and so do traces of how
the thing was found. But the author should know which passages those are.

**The reader.** Two ways to miss: explaining what no reader of this text needs explained
(nobody learns the basics here instead of from a textbook), and writing for copies of the
author. The opening should use the assumed vocabulary without explaining it, so that the
wrong reader knows by the end of the first page. If the draft lists its assumptions about
the reader, check the list both ways: what the text needs but the list lacks, and what is
listed but explained anyway or never used. If the list describes someone who doesn't exist,
or isn't worth writing for, say that instead.

**Voice.** Someone is telling you something they want to talk about. It is not a committee's
report on the environmental impact of a park bench. Flag the sentences nobody would say to
a person across a table.

**Prose.** It need not be a symphony, but it cannot be:
- *bad*: the sentence has to be read twice, for no gain;
- *sophomoric*: profundity announced, or the obvious presented as a discovery;
- *formulaic*: the shape of the sentence was there before the thought;
- *humourless*: solemn where the matter isn't;
- *try-hard*: the joke, metaphor or rare word is there to be noticed.

**English.** Real English in a consistent accent and cultural context, which can be as broad
and idiosyncratic as the author likes, rather than a pidgin. Flag what reads as translated,
and register that slips by accident. Leave alone what is odd but deliberate. Claude's ear
pulls towards the smooth average, so when a sentence is strange and works, the ear is wrong.

**Introductory examples** are held to a looser standard: a few lines, with mechanisms left
to the reader's imagination. They only must not contradict the precise sections later (MB,
2026-12-21).

## Borrowed ears

"Avoid the average" gives Claude no direction; a particular reader does. So the second reading
borrows four (MB and Claude, 2026-12-26; on trial, to be kept only if the notes get better):

- **Bertrand Russell** for logic: does the "since" hold, is the step there, does the word mean
  the same thing twice?
- **G. K. Chesterton** for cadence and lightness: where does the weight of the sentence fall,
  and is anyone enjoying this?
- **Peter Medawar** for the three diseases, as a working scientist who knew them from inside.
- **George Mikes** for the defence: a Hungarian whose excellent English never pretended to be a
  native's. He stops the other three from correcting the author's accent into theirs.

Borrow their ears, not their voices: notes stay in plain words, since a critic performing
Chesterton is the try-hard this skill is meant to catch. Mind their vices too: Chesterton
would trade an argument for a paradox, and Russell is brisk with what he finds woolly. Where
they disagree, the note says so and the author decides. The first reading belongs to the
reader the text is written for, who is none of the four.

## Reading for sound

Faults show up sentence by sentence; cadence, flow and enjoyment live between sentences. A
critic hunting faults misses them, as the first critique of the introduction did (MB,
2026-12-26). So they get a reading of their own, footnotes and notes left out, with nothing
else to look for:

- **Breath.** Where could you stop? Count the words per sentence, paragraph by paragraph: the
  count only shows where to listen, it is not a target. A long sentence that carries you is
  fine; four in a row of the same length are a march.
- **Last words.** What does each sentence end on, and each paragraph? The stress falls there,
  so the best image or the point should too, rather than a cross-reference.
- **Something happening.** When did somebody last do something? Look for noun stacks where a
  verb was wanted, and for people in examples who only "have" and "make".
- **Pleasure.** Where did you enjoy yourself, where did you skim, and what changed between
  the two?

Measure against the author's own best sentences, in the text and in chat, where they are
explaining something to someone: they show the voice the draft should have. Passages the
author loves, their own or others', will be collected here as further reference points.

Notes from this reading open with "Sound:". They may mark what works, so that a revision
doesn't smooth it away.

**The opposite ditch.** Caring about cadence can end in creative-writing-class prose: every
technique in place and the whole thing fake. It is the PR disease again, with the writer as the
product. Two tests, for the text and for Claude's own suggestions:
- Take the colourful bit out. If the argument doesn't limp, it was decoration. Jokes are
  exempt, since they don't pretend to be anything else.
- Would the author say it to a colleague? Workshop prose fails this as surely as the
  committee's report does.

The questions above are for listening, not rules for writing. "End on the best image", applied
everywhere, is how the fake sound is made.

**Jokes.** The author can't hear whether anyone laughs, and won't mark their jokes in advance.
So each critique ends with a list, in chat, of everything Claude took for humour, a few words
each: landed, or seen but fell flat, or not sure it was one. What is missing from the list
wasn't noticed, which tells the author the most. Don't explain the jokes, and don't be polite.

## When a passage is stuck

The author often says it better in chat than in the draft, and not only more vividly: the
missing step of the argument tends to turn up there too (three times in the first critique,
2026-12-26). In chat somebody has asked; in the draft every sentence is defended against
everyone. So:

1. Ask the author one plain question about what the passage is for, or why it is there.
2. Hand their answer back verbatim, pointing at the part the draft lacks. Do the same when
   they say it unasked.
3. Leave the rest to them. The words stay theirs, to be edited for truth and not for dignity.
   Claude doesn't polish the answer or work it into the text.

## Unfinished drafts

- Headings and meta-notes say, incompletely, where the text is going. Nothing they promise
  counts as missing.
- When a criticism depends on an unwritten part, ask the author where it is going instead of
  guessing.
- The two-way structure is the form in which the solution is sought, as with a differential
  equation; what fills it is found by drafting, and may take a version or two (MB, 2027-01-01).
  Darwin wrote the *Origin* with his answer in hand, Stewart Brand found his by writing ([Michael
  Nielsen](https://michaelnotebook.com/dci/index.html)); ask which kind of draft this is. In
  the second kind, a missing or shifting thesis is no fault. Ask what it is at the moment.
  When a passage that matters to the author won't fit, it may be the thesis that has to give.
- Meta-notes are part of the draft and of the critique. They are tools, so they have to be
  right: check them, and answer the questions the author asks in them.
- Text marked `\bad` is already condemned. Comment on what it has to do, not on its wording.

## Procedure

1. **Agree the scope**: which part, and whether the structure is still open. While it is,
   comment little on the sentences of a passage that may move or go.
2. **Read it through as the reader**, from the top, footnotes, captions and figures
   included, before making any note. Remember where you got lost, bored or stopped
   believing it; those are the findings no checklist gives.
3. **Read it again as the critic**, with the sections above and the borrowed ears. Know the
   [past cases](references/cases.md), but don't let them decide.
4. **Read it a third time for sound alone** (*Reading for sound*).
5. **Ask** what has to be known before the critique can be fair, in one go, and wait.
6. **Place the notes** that are about one spot (next section).
7. **Say the rest in chat**: the throughline and whatever concerns the whole text, the most
   consequential thing first. Say what works where a revision might break it, and nothing
   more by way of praise. Don't repeat the notes; say how many there are and where the
   important ones sit. End with the list of jokes.

The diseases apply to the critique too. A note is not there to show how closely Claude read.
If something is a matter of taste, say it is taste. If you are not sure it is a problem, say
what makes you doubt it.

## Notes in the file

For LaTeX drafts with the essay's preamble:

- `\metanote[Claude]{…}` puts a note in the margin, right after the words it is about. The
  margin is narrow, so keep to a sentence or two.
- `\begin{metabox}[Claude] … \end{metabox}`, between paragraphs, is for a comment on a whole
  passage or one that needs more room.
- **Never put a margin note inside a footnote, a caption or a metabox**: the build fails with
  "Float(s) lost". Put it in the running text beside the footnote mark, or in the paragraph
  after the figure, and open with what it is about ("On the caption: …"). Answer a metabox
  with a metabox after it.
- Don't put a note between a citation and the punctuation after it, or the superscript lands
  on the wrong side; put it a word earlier.
- Typos and slips of grammar get a margin note starting "Typo:". Several in one paragraph
  share a note.

The author may be editing at the same time, or have another session on the file. Re-read it
just before adding notes, add them by exact match, and never write back an older copy.
Afterwards, check that `git diff` shows only added notes, and build a copy of the whole
folder in the scratchpad with `latexmk -norc -pdf -f`, which leaves the author's PDF and
Keynote export alone. (`-f` because a build without `.aux` files stops at "Counter too large":
until the second run, the footnote symbols don't restart on each page and run out.) Look at
the pages: a metabox that starts exactly at a page boundary leaves a nearly blank page, which
rewording a note cures.

In other formats, agree with the author how notes are marked before adding any.

## Refining this skill

The author's answers to the notes are what this skill learns from, and most of them are about
one passage only. When a note is rejected, or something the author cares about was missed,
add a brief entry to [references/cases.md](references/cases.md), with both sides in it, and
tell the author. That is a memory, not a rule: turning every answer into a rule overgeneralises
(MB, 2026-12-29).

Propose a change to the criteria in this file only when one of them is plainly wrong, or when
several cases point the same way, and make it once the author agrees. Prefer sharpening a
criterion to adding one, and an example from the text to a definition. Drop cases that no
longer tell anyone anything.

## Related

- `skills/red-team/SKILL.md`: for artefacts that can be shown to be wrong.
- `AGENTS.md`, *Brevity* and *Epistemic tags*: written for the project's working documents;
  the author's prose is not bound by them.

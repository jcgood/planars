# Claude-assisted annotation: integrity, provenance and reliability

Design, not yet built (Jeff, 2026-12-08). How an annotator who wants Claude's
help fills a sheet without damaging it, with a record of what Claude drafted,
and how that record gives a measured reliability for Claude per criterion.

## Why

On 2026-10-27 Adam's Claude filled English's phrasal_accent pair tab
through his own Google access: it removed two tabs, made a new one, split
the Example column and shared the sheet with anyone holding the link
(repaired by `migrations/repair_phrasal_accent_stan1293.py`; #328, #330).
Two gaps:

1. **Integrity.** An annotator's own Claude writes outside the Drive door,
   so nothing stops a structural change; only detection (import's
   `collaborator-check`, integrity-check's sharing check) catches it, after
   the fact.
2. **Provenance.** The only record that Claude drafted an answer is
   `claude_draft_source_prefix` ("Claude draft") typed at the start of
   Source (schemas/planar.yaml). It depends on the annotator remembering,
   and says nothing of the model, the prompt, what Claude read or how sure
   it was.

## Design

1. **A command that drafts, so the sanctioned route is the easy one.**
   A new command (proposed name `draft-answers`, taking a language, class
   and construction) assembles the prompt (the codebook entry, the planar structure, the
   construction's description, the answered rows of the language as
   examples), has Claude answer the blank cells, and writes them through
   the Drive door: answer cells and Source only, never tabs, columns or
   sharing. An annotator who cannot use a terminal asks the coordinator,
   or their own Claude runs the command. Detection stays as the backstop
   for anything written outside it.

2. **Provenance recorded by the tooling.** Each drafted cell gets a line
   in a drafts log in planars-data (`coded_data/<L>/records/drafts.tsv`):
   when, who asked, the model ID, a fingerprint of the prompt, the
   answer, Claude's reasons and the sources it cited, and its confidence.
   The command writes the "Claude draft" mark into Source itself.
   `is_claude_draft` keeps reading that mark, so chapters and releases
   go on counting drafts unchanged.

3. **Review is what annotators already do.** The annotator checks the
   answer and replaces the mark with their own source. On import, each
   cell that was drafted is compared with the log: same answer is
   **accepted**, a different one **corrected**, still marked is
   **unchecked**. That is written to the log; nobody records it by hand.

4. **Two kinds of reliability, kept apart.**
   - *Claude's confidence* (stated, or better, the agreement of several
     independent runs of the same question): recorded, used only to order
     what the annotator checks first. Never a quality score.
   - *Measured agreement* (the reliability score): Claude's drafts against
     the annotator's final answers, per criterion, class and language
     (Cohen's kappa, with counts), computed from the accepted/corrected
     record. Before drafting for a new language, a calibration run
     answers tabs already reviewed elsewhere with their answers hidden,
     so each criterion has a score before any draft reaches an annotator.

5. **Fed back into the system.**
   - A criterion whose agreement falls below a threshold is not drafted
     (the threshold and the list read from the log, never typed).
   - The status sheet and the reports show agreement per criterion.
   - Chapters and releases mark drafts as now.
   - The analysis can be run with unchecked drafts and without them, to
     show whether they move any span.

6. **Adam's 1,415 English drafts** go into the log afterwards, from the
   Source mark and the sheet's revision history (model and prompt
   unknown, recorded as such).

7. **The collaborator guide** gets one section: use the command, not a
   free-hand session; Claude drafts, the annotator decides.

## An annotation checker (Jeff, 2026-12-08)

The same machinery, turned on human answers: look for answers that are
probably wrong, from the patterns in the data, and ask the annotator to
look again. Like a spell-checker it only flags; it never changes an
answer. (The research name is *annotation error detection*; Klie, Webber
and Gurevych 2023 survey it.)

What it looks at, from cheapest to most involved:

1. **Breaks in a span.** A diagnostic picks out a run of neighbouring
   positions, so a single `n` inside a run of `y`s, or the reverse, is
   suspect: the span would have a hole. This is specific to planar
   structures and needs no model.
2. **Disagreement with related answers.** For each cell, predict it from
   the rest of the language's answers (the same element in the class's
   other constructions, criteria that usually go together) with that one
   cell left out, and flag cells where the prediction is confident and
   differs. A simple model is enough for a few hundred rows per language;
   nothing deep.
3. **Across languages**, once there are enough of them: a criterion whose
   answers here look unlike its answers everywhere else for comparable
   positions.
4. **Claude as a second reader:** Claude answers the cell from the
   codebook, without seeing the annotator's answer; where it confidently
   disagrees, flag it. Its measured agreement (above) says how much
   weight that deserves per criterion.

**What the checker must never use (Jeff and Claude, 2026-12-08).** Any
measure that relates one diagnostic's span to another's (nesting,
convergence, agreement between classes) is what the project's three
hypotheses are about. Flagging a deviation from nesting or convergence as a
likely error would push annotators toward the tree hypothesis and
make the data confirm it. The checker looks at one diagnostic at a time:
holes in its span, its answers against the same criterion elsewhere, its
span against the same kind of test in other languages. Check 2's "the same
element in the class's other constructions" is at the edge of this rule:
constructions of one class can legitimately differ, so its flags must say
so and carry less weight.

**Measured on English (2026-12-08; 4,355 answered cells in 37 criterion
columns of the element-row tabs, Claude drafts left out).**
- Predicting each cell, held out, from the five rows most alike on every
  other column: 95% right (always-the-commonest-answer: 80%); 98.6% on the
  86% of cells where all five agree. But using only the cell's own class:
  89% (baseline 83%), and its confident disagreements are mostly right
  answers (nouns that N-combine). The difference is convergence between
  classes, which is what the project measures: **a filler or checker that
  learns across classes is ruled out**, however accurate it looks.
- The same element at different positions has the same answer to the same
  criterion 91% of the time (21 elements occur at more than one position).
  Within one criterion, so usable, once each criterion is known to be a
  property of the element or of its position (Adam's call).
- 14 of 37 columns change value at most twice along the planar.
- 3% of answered rows (83 of 2,644) have an example. Almost no answer
  carries its evidence.

**Test sentences, then judgement (Jeff, 2026-12-08: built as a trial for
Adam; `draft-answers --mode tests`).**
Instead of drafting answers, Claude drafts the test for each row: the
sentence or minimal pair that applies the criterion to that element (for
phrasal_accent, the "shared | independent" pair the tab already uses). The
annotator judges the sentences, which is quicker than building a test and
keeps every judgement theirs, and the sentence goes into Example. Every
answer then carries its evidence, which makes three things possible that
are not now: checking an answer against its own example (Claude reads
both; nothing circular, since it is one cell's own evidence), a data
release whose answers can be checked by a reader, and measuring how often
annotators disagree with Claude's reading of a sentence rather than with
its guess. **It does not scale as built (Jeff, 2026-12-08).** Claude can write good
test sentences only where it knows the language well and where an example
needs no gloss or translation: English. For most languages the project
will take in, it cannot produce correct sentences, glosses or
translations on its own, so tests mode refuses any language whose examples
are glossed. Those need **few-shot drafting**: the annotator (or a
grammar, with references) supplies a handful of glossed, judged examples
per construction, and Claude adapts them, swapping in the row's element,
rather than inventing sentences; the annotator then judges each adapted
sentence as before, and the measured agreement says per language and
criterion whether the adapted sentences can be trusted. Designing that is
the step after the English trial. A small double-annotated sample (5% of rows, judged again
weeks later or by a second linguist) gives the human agreement every other
measure is compared with.

**A cross-linguistic reference from the CCDB (check 3, before we have
several languages of our own).** CCDB records one span per test, not
per-element answers: 463 tests over 21 planar structures, each with its
type (`Abstract_Type`: ciscategorial.selection, free.occurrence,
noninterruption, nonpermutability, proform, segmental, suprasegmental,
recursion.based, deviations ...), its edges and size relative to the
planar, its distance from the root, and whether it is a minimal or maximal
version. That is too little, and at the wrong grain, to train a classifier
that predicts cells (about 20 tests per language, a few per type). What it
does support is a reference distribution: for each of our derived spans,
where it falls among CCDB spans of the same type (size relative to the
planar, edges counted from the root), flagging only spans outside
everything CCDB has seen and naming the cells that set the unusual edge.
Caveats it must carry: CCDB is languages of the Americas, mostly
polysynthetic, so an analytic language like English will look unusual
without being wrong; relative size depends on how finely each planar is
cut; "unusual" is never "wrong". Which CCDB type matches which of our
classes is a linguistic call for Adam (most are obvious; recursion.based
against subspanrepetition, and the minimal/maximal pairs against our
strict/loose and partial/complete spans, are not). A cell-level classifier
becomes possible once our own languages, annotated per element, number
enough to learn from (the planned 30–40).

**Parked (Jeff, 2026-12-08).** As an error check it is not worth Adam's
time now: English against languages of the Americas would raise mostly
false alarms, and an edge error large enough to leave CCDB's range usually
also shows as a break in the span. Build it when the class-to-type
matching exists for another reason (setting our languages beside the
CCDB's in the cross-language comparison), or when typologically closer
languages come in.

How it fits the rest:

- It is part of `validate-coding`, as advisory "worth a second look"
  notes (checkers don't proliferate), not a new command.
- Flags reach the annotator through the existing `needs-fixing` issue or
  the sheet's Comments cell, a few at a time, ranked by how sure the
  checker is, so it costs little annotation time.
- On import, a flagged cell the annotator changed counts as a **hit**,
  one they left alone as a **false alarm**. That gives each kind of check
  a measured precision, and a check that mostly raises false alarms is
  turned down or off, read from that record.
- A linguistically surprising answer is often right: the flag asks the
  annotator to look again, and a note in Comments settles it so it
  isn't raised again.

## Decided (Jeff, 2026-12-08)

1. **Drafts land in the real tab**, marked in Source (as Adam's are); the
   accepted/corrected record keeps it honest.
2. **The drafting command is built before the next annotator starts or
   the next large Claude-assisted fill**, whichever comes first (Jeff
   then asked for it to start straight away).
3. **The Claude that answers is the session's** (the Claude Code session
   running the command), not an API call: no key, no new bill, nothing
   sent anywhere new. So calibration and repeated runs need a session
   each, not a loop.

## State

- **Breaks in a span: built** (2026-12-08; `coding/annotation_checks.py`,
  whose docstring has the rule). `validate-coding` prints its lines; they
  reach no annotator yet. On English: 14 positions across 6 classes.
- **Keyed rows, free entry and pre-filled cells: built** (2026-12-31,
  for Chichewa's biuniqueness tabs): keyed tabs drafted by their key,
  free-entry criteria drafted (blank means none), the tooling's own
  pre-fills given rather than blocking a row, and `--with-drafts` to build
  a keyed tab from the elements tab's drafts before they are written.
- **`draft-answers`: built for element-row and pair-row tabs**
  (2026-12-08; `coding/draft_answers.py`, whose docstring has the steps
  and rules): questions to a folder, answers checked, whole blank rows
  written with the Source mark, one line per cell in `records/drafts.tsv`.
  Not yet run live. English's tabs with blank rows: `proform/vp_ellipsis`
  (118), the three coreference pair tabs (38 each) and
  `phrasal_accent/general` (853). The last has no answered row that is not
  a Claude draft, so its questions show no examples of Adam's own.
- **`--mode tests`: built as a trial for Adam** (2026-12-08): Claude's
  test sentences go into Example, the answers and Source stay blank for
  him, and Claude's expected answer goes only into the log. English only
  (unglossed examples); English `proform/vp_ellipsis` has 115 rows for it.
- **Confidence shown in the sheet: built** (2026-12-31, Jeff): each cell
  still Claude's draft carries a note with the confidence and reasons and
  a colour by confidence, drawn from `records/drafts.tsv` by
  `draft-answers --apply` and redrawn daily by `validate-coding` until the
  annotator replaces the draft (`draft_answers.draft_marks`). A tab with
  a row still a draft is no longer marked ready-for-review by the check.
- **Next pieces, in order:** (a) on import, compare each drafted cell with
  the annotator's answer and fill the log's `review` column (accepted,
  corrected, unchecked); (b) the questions show the class's other
  constructions' answers for the same element; (c) agreement per
  criterion from (a); (d) Adam's 1,415 drafts into the log (design item 6);
  (e) after the trial, few-shot test sentences for glossed languages
  (above); (f) checking each answer against its own example.

## Open with Jeff

1. **How flags reach the annotator** (a live write): a cell note on the
   flagged cells (as invalid values get, but not pink), a list in the
   Status tab, or a line in the `needs-fixing` issue. The hit/false-alarm
   record is built with whichever is chosen, since it compares what was
   flagged with what changed on the next import.
2. **What comes after breaks in a span:** checks 2 and 4 next (3 once
   there are several languages), or wait for span breaks' hit/false-alarm
   record first. Claude recommended waiting: check 4 needs the agreement
   record the deferred drafting command produces, and check 2 on one
   language risks noisy flags.

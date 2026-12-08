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

## Open with Jeff

1. **Where drafts land:** in the real tab, marked (as Adam's are), or in a
   separate drafts tab the annotator accepts rows from. Recommended: the
   real tab, since it is what annotators already do and the
   accepted/corrected record keeps it honest.
2. **When to build:** recommended before the next annotator starts or the
   next large Claude-assisted fill, whichever comes first.

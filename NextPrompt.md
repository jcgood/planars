# Next session

Standing prompt for resuming work in a fresh Claude session. Open a new session
and say: **"Read NextPrompt.md and carry on."**

**This file holds no state.** What is done, what is next, and why lives in
each plan's progress doc and in the issue tracker, which own those facts. The
table below is a map to them: one line per plan, kept to what fits on a
screen. The one thing here that needs editing between sessions is the *Now*
section. Everything else is standing instruction and should change rarely. If
you find yourself writing a paragraph of status here, it belongs in the
progress doc or issue instead: a second description of the same fact is the
exact defect this project is trying to remove.

**Before telling Jeff where something stands, open the owner the table
names.** The data layer's plan has Phases 0–11 and Phase 10 has its own
units 1–20; don't answer from this table alone.

---

## Now

**What waits on Jeff is `gh issue list --label Jeff`** (since 2026-12-08:
#338's open questions, #340 laminar ramps, #70).
Point him there rather than recapping it here.

**First: Claude-assisted annotation and the annotation checker** (#338,
`docs/claude-assisted-annotation-design.md`, whose "State" and "Open with
Jeff" are current). Built: the checker's breaks in a span (prints in
`validate-coding`) and `draft-answers` for element-row and pair-row tabs,
with `--mode tests` (Claude writes test sentences, the annotator judges)
as a trial for Adam on English. Next: the
doc's "State" lists the drafting pieces in order, starting with the
import-time accepted/corrected record; how the checker's flags reach
annotators waits on Jeff (#338).

**Chichewa [nyan1308], span coding to element coding** (2026-12-29).
Clear-prompt: `coded_data/.drafts/nyan1308/NextPrompt.md` (read it FIRST;
private, in planars-data). Onboarded 2026-12-31 (sheets on Drive,
blank). Claude drafts the answers from the ms. (draft-answers, #338);
segmental drafted and reported; the trigger-target /
environment-target rule kinds built and live (2026-12-31, tabs on Drive
on their new columns). Next: confidence notes and colour in draft-answers,
then redraft segmental and write to Drive on Jeff's yes; then keyed rows
for biuniqueness; contexts as annotation (unit 4) as a session of its own.

**Also: the Zenodo progress report** (done: all published) (`docs/zenodo-report-plan.md`).
Everything under "What has to be built" is built, and the report volume
(`.papers/report/`) has every part since 2026-11-26 (summary, intro,
method, who did what, English, results, status and limits, next steps;
the introduction covers English's classes only; it compiles, 67 pages).
Every one of its 46 prose slots was drafted by Claude on 2026-11-26 and
opens with `\claudedraft{2026-11-26}` ("Drafted by Claude" in the PDF;
Jeff: the aim is getting to Zenodo, not work for the authors), so the
authors read and delete that line rather than write. English's freeze
point is change-log line 59 (set 2026-11-26; the report's pin already).
No sandbox run (Jeff, 2026-11-26). The three Zenodo drafts are made
and filled, DOIs reserved and printed in the report (2026-11-27; plan
phase 5a has the DOIs and ids). **Published 2026-12-15** (plan phase
6), with software 0.1.0a88 (fixes the dataset's rebuild check) and the
dataset record's note the same day; #339 closed. Claude never presses Publish. Who did what is counted up
to the end of the day of English's pin (2026-11-08): moving the pin
recounts it, which needs a full clone and GitHub.
Zenodo's GitHub link is now on for this repository: **do not make a GitHub
release**, since each one publishes a permanent DOI. The plan's open
questions were all settled with Jeff on 2026-11-26 (its "Decided").

**Laminar, waiting on Jeff (2026-11-15): he reads the per-juncture result.** The Gini was
replaced and the conflict slide redrawn
(`NonCollaborative/results/nyan1308/slides/nyan1308_conflict_profile.png`).
Chichewa's conflict is confined to 5–19, but its edges are ramps, not
single cliffs (largest step p = 0.074). The open question for Jeff (ramp
as quantum? test an edge as a run of steps?) is in
`docs/laminar-analysis-progress.md` ("Domain support and resolution").
Don't add a new test before he answers.

**Then:** package charts for the three modules (progress doc, step 2; they
are in the bundle and the weekly run since 2026-11-25). Only the resolution
test waits on English's word (#335, Jeff and Adam).
Chichewa: #70's answer, the target + trigger design, is built and pushed
(see the Chichewa clear-prompt above).

| Plan | Owner of its state | Where it stands | Next | Waiting on |
|---|---|---|---|---|
| Laminar analysis on English | `docs/laminar-analysis-plan.md`, `docs/laminar-analysis-progress.md` | Phases 1–5 done (5 on 2026-11-03); domain support, resolution test and profile in the bundle and weekly run 2026-11-25 | their charts | #335 (English's word, for the resolution test only) |
| Data layer (#271) | `docs/data-layer-implementation-plan.md`, `docs/data-layer-progress.md` | Phases 0–9 done; Phase 10's units 1–20 all built; unlabelled Drive targets refused (2026-11-02) | enforce notes Docs after their first clean real write (every other kind is in `drive_door.LIVE_ENFORCED_KINDS`, reports since 2026-11-06); Q4 (notebooks shared by name only) untested live | Adam: #332 (decision backfill; then `--apply` it and move `decisions.CHECK_FROM` back) |
| Data layer Phase 11 (research logic as a spec) | implementation plan § Phase 11 | not started; worked examples go in `tests/span_examples/` (none yet: the suite's one skip) | design pause with Jeff | #321 finished (0 of 7 classes) — don't propose starting it |
| Span-rule review with Adam | #321; coordinator guide § "Reviewing a span rule with the domain expert" | 0 of 7 classes | review each `Span rule: {class}` pull request as it arrives | Adam |
| Chapters from the annotation | `docs/chapter-generation-plan.md` | Phases 1–6 built; synced with Overleaf | Phase 7 (Word); one Overleaf project per chapter when a second contributor comes | the plan's "Open with Jeff" |
| Adam's English requests | #318 (and #322, #319, #314) | (a)–(d), (f), item 6 done | build the impossible-pairs plan (point 8) once he agrees | Adam: point 8, the (b) questions, (e) construction descriptions |
| Biuniqueness deviations | #254 (body checklist, 2026-10-11 design comment) | built, on English | — | Adam: span/type review, morphs tab, #298 |
| CCDB charts across languages | `NonCollaborative/docs/CROSS_LANGUAGE_PROGRESS.md` (plan `PLAN_cross_language_charts.md`) | built 2026-09-23 | freeze references for the charts kept; write "what they show" | Jeff's cuts |
| Progress report on Zenodo (English) | `docs/zenodo-report-plan.md` | published 2026-12-15 (software 0.1.0a87 and 0.1.0a88, dataset, report) | the next report's version, when there is one | — |
| Claude-assisted annotation and an annotation checker | `docs/claude-assisted-annotation-design.md`, #338 | span-break check and `draft-answers` (element and pair rows) built 2026-12-08 | the accepted/corrected record on import | Jeff: the doc's "Open with Jeff" |
| Bundle storage | #333 | full bundles in planars-data for now | move before a third language gets weekly runs | — |

Daily: check the refresh and Sheet validation are green, and any open
`door-violation` issue first (each line is a command bug or a spec gap).
A green Sheet validation run can still have found errors (they go into a
`sheet-validation` issue), so list open issues by label too, one label per
`gh issue list --label` call: several labels in one call match only issues
carrying all of them.

### Settled, don't re-ask

- **Data layer (2026-10-12):** light maintenance beats speed; a registry
  only if the code runs from it; no `[y, n]` default; sharing by name
  only; planar/diagnostics = reviewed source + locked copies + one
  proposal sheet per language, reviewed by issue + `accept-proposal` (not
  git pull requests); the daily refresh is one command. Unit designs'
  § 7 answers (drive-door, ownership, plain-record, change-log,
  result-stamp design docs) are settled too.
- **English phrasal_accent (2026-10-27):** answers Adam's Claude filled are
  marked "Claude draft (Adam, 2026-10-27)" in Source, for Adam to replace as
  he checks; one Example column ("shared: … | independent: …"); `untestable`
  allowed for joint_accent (#232); the three coreference pair tabs have 38
  pairs each at v:obj-R. The repair is `migrations/repair_phrasal_accent_stan1293.py`.
- **Biuniqueness (2026-10-11, #254):** contractions count as allomorphs;
  `members` on a filled `y` row lists its variant forms; open categories
  list known/suspected members only; the Sheet owns these facts; no
  separate import command; `Morpheme` not `Element`; one row per (form,
  position).
- **Laminar:** plan decision 6 (charts to contributors by workflows on
  Drive); Jeff's cross-language cuts go between phases, not during one.
- **Chapters:** the plan's "Decisions" (2026-10-25).
- **Araona (arao1248) is a trial only:** don't propose expanding it.

### Things that will bite

- **A full bundle re-export needs every permutation test**, or the tables
  left un-asked-for drop out of the bundle. `python -m laminar charts
  <dataset> --apply` passes them all (5000 draws, side by side). The CCDB
  bundles and charts were made before the three 2026-11-25 tests, so a
  `--ccdb` re-export adds their tables.
- **Redrawn PDFs always show as modified**: R stamps the date in each, and
  the Quartz-drawn ones (IPA labels) differ in internal details too. Compare
  as images before committing; if the pictures are identical, restore the
  committed PDFs with `git checkout`.
- **After any re-export, `git status` on `results/chart_data/<dataset>/` is the
  check that matters.** Every committed bundle file should come back
  byte-identical except what you meant to change. That settles in seconds what
  the 9-minute suite samples, because unchanged inputs plus untouched shared
  code means unchanged charts by construction.
- **`R CMD INSTALL` runs once per check**, so the full suite is ~9 minutes and
  the renderer test alone ~2.5. The renderer test compares all 137 charts in
  one pass, so it is usually the one worth running.
- **If the Python suite slows down sharply, profile one slow test first**
  (`python -m cProfile -o out.prof -m pytest -n 0 <one test>`; without
  `-n 0` the test runs in a worker process the profile never sees). On 2026-10-17 it
  had gone from ten minutes to an hour because one schema file was parsed a
  thousand times per test; one cache fixed it (unit 20).
- **Run the *full* suite before pushing, not one test file.** Saved command
  outputs and the warning-print check catch changes far from the file you
  edited.
- **Adam's clone must be pulled before his Claude runs the tooling**, or it
  writes retired files back (the diagnostics TSV). Install the planars-data
  hook in his clone with his next pull (`../.venv/bin/pre-commit install`
  inside `coded_data/`).
- **The tooling's state files are in `coded_data/.state/`** and every
  command commits and pushes them itself. A machine that ran the tooling
  before 2026-10-20 has old copies at the repo root (untracked in
  `git status`): run `python migrations/move_state_into_planars_data.py --apply`
  once there.
- **Tests use a placeholder annotator email** (`tests/conftest.py`); real
  addresses live only in planars-data's `people.yaml`.
- **Jeff runs parallel sessions.** Anything uncommitted you did not write may
  be another one's work in flight: do not commit it and do not revert it, stage
  your own files by name, and ask whose it is.
- **During live Drive work, push each `coded_data/` commit at once.** The
  daily refresh (cron 06:00 UTC; GitHub's delay means it starts ~10–12 UTC)
  runs from what is on GitHub; on
  2026-10-13 it ran mid-session against unpushed YAML edits, pushed the old
  YAMLs back onto two diagnostics Sheets, and filed four false issues (one,
  #305, would have had `prune-manifest` archive a brand-new sheet).
- **The command tests' saved data lives in planars-data**, at
  `coded_data/.test_fixtures/` (moved there 2026-10-10). If `coded_data/` is
  behind, those tests *skip* rather than fail, so a green local run can be
  hollow: pull `coded_data/` first. Change that data only with
  `python -m coding capture-drive-state --apply`, never by hand.
- **An untracked or modified file under `planarsviz/` (now at the repo root) jams the roxygen
  pre-push guard.** Check the guard passes on its own rather than reaching for
  `--no-verify`, which has silently disarmed it before.
- **R's cairo devices don't work on this Mac** (they need XQuartz, and fail
  with only a warning). The renderer uses Quartz for charts with IPA; don't
  reach for `cairo_pdf` here.
- **R does not go into the CI image.** The porting checks pixel-compare against
  Mac-rendered references and Linux fonts differ, so they stay a local gate.
  Don't reopen this.

### Recently finished, so don't redo it

The `results/` restructure and all of absorption (2026-09-20/22). Nothing under
`NonCollaborative/` writes a chart into `results/` except
`render_planarsviz.R`; the renderer check reports "references with no render:
none". Four permutation tests now exist — fragmentation, span placement,
boundary strength, arbitrary layers — each integrated the same way: a
`run_test()`, an exporter flag, bundle tables, a chart, a contract entry and a
bundle invariant test. Three superseded scripts are archived behind the
`OlderFiles/` run guard and must not be deleted or run.

Two numbers worth not misquoting: the arbitrary-layers test's pooled result is
`P(chance <= 69) = 0.2866`, not the scratch's 0.4380, which asked about 25
layers where nyan1308 has 26. And its per-group breakdown is the interesting
part — syntax-like p=0.014, morphosyntactic p=0.044. Separately,
`scripts/exploratory/max_fragmentation_search.py`'s 1238-family figure is still
at the old 25-layer count and has not been re-derived.

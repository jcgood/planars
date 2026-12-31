"""`python -m coding draft-answers`: Claude drafts, the annotator decides
(#338; design: docs/claude-assisted-annotation-design.md).

The sanctioned way for Claude to help fill a class sheet: it writes only
blank cells of blank rows, never tabs, columns or sharing, and records
everything it drafted in a log. Two kinds of help (``--mode``):

- **answers** (the default): Claude drafts each row's answers. They go
  into the criterion cells, with ``Claude draft (NAME, YYYY-MM-DD)`` in
  Source (``CLAUDE_DRAFT_SOURCE_PREFIX``, which chapters and releases
  already count); the annotator checks each and replaces the mark with
  their own source.
- **tests** (a trial with Adam on English, 2026-12-08): Claude writes, for
  each row, the test sentence or minimal pair that applies the criterion
  to that element, and it goes into Example; the criterion cells and
  Source stay blank for the annotator, who judges the sentences. Claude's
  own expected answer goes only into the log, never the sheet, so it can
  be compared with the annotator's judgement later without having steered
  it. Every answer then carries its evidence. Only for a language whose
  examples are unglossed (``TESTS_STYLES``: English): for any other,
  Claude would also have to gloss and translate, which it cannot do
  reliably for most languages; those need examples it adapts from ones the
  annotator or a grammar supplies (few-shot; the design doc's "State",
  "Next pieces").

Two steps, both run by a Claude Code session (the coordinator's, or an
annotator's own Claude); the session's Claude is the one that drafts
(Jeff, 2026-12-08: no API key, nothing sent anywhere new):

1. **Questions.** ``draft-answers --lang L --class C --construction X
   [--mode tests] --out DIR`` writes ``DIR/questions.md`` (the class and
   criterion definitions from ``schemas/diagnostic_criteria.yaml``, the
   planar's positions and elements, the rows the annotator has answered, as
   examples of how they apply the definitions (Claude's own drafts left
   out), and the rows to draft) and ``DIR/answers.tsv``, one line per cell
   to draft, for Claude to fill in (``COLUMNS[mode]``). DIR must be outside
   both repositories (the annotation is unpublished). Read from the local
   TSV, so run ``import-sheets`` first if the sheet changed today.
2. **Answers.** ``draft-answers ... [--mode tests] --answers DIR/answers.tsv
   --model MODEL_ID --by NAME [--apply]`` checks each line (an allowed
   value, a confidence, reasons; in tests mode a sentence too), then, with
   ``--apply``, writes the rows into the live tab through the Drive door
   and appends one line per cell to the language's drafts log
   (``file_door.drafts``: ``records/drafts.tsv``, ``LOG_COLUMNS``).
   Without ``--apply`` it shows what it would write.

**Which rows.** Element-row and pair-row tabs (``DRAFTED_ROW_TYPES``); a
keyed-row tab is refused with a message, not guessed at. A row is named
by its shape's identifying columns (``row_columns``: Element, Position_Name
and Position_Number; or a pair shape's), joined into one ``item``. A row
is drafted only whole: every criterion blank and Source blank (and, in
tests mode, Example blank; free-entry criteria aside, which may stay
blank). On an element-row tab the keystone's row is drafted only where
the keystone is active (``keystone_active``, read through
``make_forms.resolve_keystone_active``; unset or "[NEEDS REVIEW]" counts
as inactive, as the schema says), and then its ``keystone_na_criteria``
must be answered ``na``; where it is inactive the row is left for the
annotator's ``na``. A pair naming the keystone is drafted like any other.
Source is per row, and a row-level mark
(``is_claude_draft``) on a row the annotator half-filled would call their
answers drafts. For the same reason a row in answers.tsv is written only
if every criterion in it is drafted; a row left wholly blank is skipped.

**Staying safe against the annotator's own edits.** The answers carry the
questions' fingerprint, and step 2 rebuilds the questions from today's
local TSV: if they differ, nothing is written (run step 1 again). Then it
re-reads the live tab and writes a row only if that row still has the same
item and is still blank; any other row is reported and left alone. The
Drive door refuses a change to a filled cell in any case.

**What the annotator sees of a draft** (Jeff, 2026-12-31): besides the
answer and the Source mark, each drafted criterion cell carries a note
giving Claude's confidence and reasons (``draft_note``, beginning with one
of ``DRAFT_NOTE_MARKERS``) and a background colour by confidence
(``DRAFT_COLOURS``), so a low-confidence draft does not look like a certain
one. Both are drawn from the drafts log, the one place the confidence is
kept, onto every cell that is still Claude's draft (``draft_marks``: the
row's Source still the Claude-draft mark, and the cell still holding the
logged answer). They are drawn by the daily check (validate-coding repaints
every tab's colours and its own notes from scratch), and by step 2 as soon
as it writes; once the annotator replaces the Source mark or the answer,
the next check run takes both away. A cell note, not the Comments cell,
which check-comments reads as the annotator's. Tests mode shows nothing of
this: its expected answers stay out of the sheet.

**The log's ``review`` column** is left blank here; comparing what Claude
drafted (or, in tests mode, expected) with the annotator's final answers
on import (accepted, corrected, unchecked) is the design's next piece.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import io
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from planars.languages import get_display_name
from planars.schema_values import (
    CLAUDE_DRAFT_SOURCE_PREFIX, ELEMENT_ROW_COLUMNS, ELEMENT_ROWS, EXAMPLE_SEPARATOR,
    EXAMPLE_STYLES, PAIR_ROWS, TRAILING_COLUMNS, example_style, is_claude_draft, is_keystone,
    row_columns, row_type,
)

from . import drive, drive_ids, file_door
from .drive_doorway import get_doorway
from .schemas import free_entry_kind, load_diagnostic_criteria

ROOT = Path(__file__).resolve().parent.parent

SOURCE_COLUMN = "Source"
EXAMPLE_COLUMN = "Example"
for _col in (SOURCE_COLUMN, EXAMPLE_COLUMN):
    if _col not in TRAILING_COLUMNS:
        raise RuntimeError(f"schemas/planar.yaml's trailing_columns {TRAILING_COLUMNS} have no "
                           f"{_col!r}; draft-answers writes there")
# The column that marks the keystone's row on an element-row tab.
POSITION_NAME = next(c for c in ELEMENT_ROW_COLUMNS if c == "Position_Name")

ANSWERS, TESTS = "answers", "tests"
MODES = (ANSWERS, TESTS)
# The example styles (schemas/planar.yaml) tests mode can draft for: ones
# with no gloss or translation for Claude to supply.
TESTS_STYLES = ("unglossed",)
for _style in TESTS_STYLES:
    if _style not in EXAMPLE_STYLES:
        raise RuntimeError(f"TESTS_STYLES names {_style!r}, not one of planar.yaml's "
                           f"example_styles {list(EXAMPLE_STYLES)}")

QUESTIONS_FILE = "questions.md"
ANSWERS_FILE = "answers.tsv"
# Filled by the command: questions .. criterion. Filled by Claude: the rest.
_GIVEN = ("questions", "row", "item", "criterion")
COLUMNS = {
    ANSWERS: _GIVEN + ("answer", "confidence", "reasons", "sources"),
    TESTS:   _GIVEN + ("test", "expected", "confidence", "reasons"),
}
# The column whose being filled means Claude drafted that cell.
DRAFTED = {ANSWERS: "answer", TESTS: "test"}
CONFIDENCES = ("high", "medium", "low")
LOG_COLUMNS = ("when (UTC)", "asked by", "model", "questions", "mode", "class",
               "construction", "row", "item", "criterion", "test", "answer", "confidence",
               "reasons", "sources", "review")
# How a row's identifying cells are joined into its ``item``.
ITEM_SEPARATOR = " | "
# The row shapes drafted; keyed rows (biuniqueness_deviations) are refused.
DRAFTED_ROW_TYPES = (ELEMENT_ROWS, PAIR_ROWS)

# A drafted cell's background, by Claude's confidence: green, yellow, orange
# (none of them the check's pink, which marks a wrong value and is painted
# over them).
DRAFT_COLOURS = {
    "high":   {"red": 0.85, "green": 0.94, "blue": 0.83},
    "medium": {"red": 1.0, "green": 0.95, "blue": 0.72},
    "low":    {"red": 1.0, "green": 0.84, "blue": 0.6},
}
if set(DRAFT_COLOURS) != set(CONFIDENCES):
    raise RuntimeError(f"DRAFT_COLOURS covers {sorted(DRAFT_COLOURS)}, not the confidences "
                       f"{list(CONFIDENCES)}")
# How a drafted cell's note begins, one per confidence; the note is drawn by
# draft_note, and validate-coding owns that part of a cell's note.
DRAFT_NOTE_MARKERS = tuple(f"{CLAUDE_DRAFT_SOURCE_PREFIX}, {c} confidence: " for c in CONFIDENCES)


class Refused(Exception):
    """Nothing can be written; the message says why and what to do."""


# ---------------------------------------------------------------------------
# The tab, from the local TSV
# ---------------------------------------------------------------------------

@dataclass
class Tab:
    lang_id: str
    class_name: str
    construction: str
    kind: str                        # the row shape (planars.schema_values.ROW_TYPES)
    ids: List[str]                   # the columns that say what a row is (row_columns)
    rows: List[List[str]]            # header first, as the TSV holds it
    criteria: List[str]              # the criterion columns drafted
    values: Dict[str, List[str]]     # what each allows
    mode: str = ANSWERS
    # Whether the keystone's row is answered in this tab (keystone_active,
    # make_forms.resolve_keystone_active), and the criteria that are always
    # 'na' on it even then (keystone_na_criteria).
    keystone_active: bool = False
    keystone_na: Tuple[str, ...] = ()

    @property
    def header(self) -> List[str]:
        return self.rows[0]

    @property
    def must_be_blank(self) -> List[str]:
        """The cells of a row that must be empty for it to be drafted."""
        return self.criteria + [SOURCE_COLUMN] + ([EXAMPLE_COLUMN] if self.mode == TESTS else [])

    def cell(self, row: List[str], name: str) -> str:
        i = self.header.index(name)
        return row[i].strip() if i < len(row) else ""

    def item(self, row: List[str]) -> str:
        """What the row is about, as one line (its identifying cells)."""
        return ITEM_SEPARATOR.join(self.cell(row, c) for c in self.ids)

    def is_blank(self, row: List[str]) -> bool:
        return all(not self.cell(row, c) for c in self.must_be_blank)

    def is_answered(self, row: List[str]) -> bool:
        return all(self.cell(row, c) for c in self.criteria)

    def is_keystone_row(self, row: List[str]) -> bool:
        # Only an element-row tab has a keystone row; a pair can name the
        # keystone as one of its elements and is drafted like any other.
        return self.kind == ELEMENT_ROWS and is_keystone(self.cell(row, POSITION_NAME))

    def is_skipped_keystone_row(self, row: List[str]) -> bool:
        """The keystone's row where it is not answered (keystone inactive:
        the annotator codes it 'na'). Where it is active, it is drafted."""
        return self.is_keystone_row(row) and not self.keystone_active

    def to_draft(self) -> List[Tuple[int, List[str]]]:
        """(sheet row number, row) for every row to draft."""
        return [(n, r) for n, r in enumerate(self.rows[1:], start=2)
                if not self.is_skipped_keystone_row(r) and self.is_blank(r)]

    def examples(self) -> List[List[str]]:
        """Rows the annotator has answered: complete, not an inactive
        keystone's, and not a Claude draft (which shows Claude's judgement,
        not theirs)."""
        return [r for r in self.rows[1:]
                if not self.is_skipped_keystone_row(r) and self.is_answered(r)
                and not is_claude_draft(self.cell(r, SOURCE_COLUMN))]


def load_tab(lang_id: str, class_name: str, construction: str, mode: str = ANSWERS) -> Tab:
    from .validate_coding import _load_param_map, _read_tsv_rows

    if mode not in MODES:
        raise Refused(f"unknown mode {mode!r}; one of {list(MODES)}")
    kind = row_type(class_name, construction)
    if kind not in DRAFTED_ROW_TYPES:
        raise Refused(f"{class_name}/{construction} has {kind}; draft-answers drafts "
                      f"{' and '.join(DRAFTED_ROW_TYPES)} tabs only (#338).")
    if mode == TESTS and example_style(lang_id) not in TESTS_STYLES:
        raise Refused(f"{get_display_name(lang_id)}'s examples are {example_style(lang_id)}: "
                      f"each test sentence would need a gloss and translation Claude cannot "
                      f"supply reliably. Tests mode drafts only {list(TESTS_STYLES)} examples "
                      f"for now; other languages wait on few-shot drafting from examples the "
                      f"annotator or a grammar supplies (docs/claude-assisted-annotation-design.md).")
    ids = row_columns(class_name, construction)
    info = _load_param_map(lang_id).get(class_name, {}).get(construction)
    if info is None:
        raise Refused(f"{class_name}/{construction} is not in diagnostics_{lang_id}.yaml.")
    rows = _read_tsv_rows(lang_id, class_name, construction)
    needed = ids + [SOURCE_COLUMN] + ([EXAMPLE_COLUMN] if mode == TESTS else [])
    missing = [c for c in needed if c not in rows[0]]
    if missing:
        raise Refused(f"the local TSV for {class_name}/{construction} has no {missing} column; "
                      f"run python -m coding import-sheets --lang {lang_id}, then try again.")
    values = info["values"]
    criteria = [c for c in info["params"] if c in rows[0] and not free_entry_kind(values.get(c))]
    if not criteria:
        raise Refused(f"{class_name}/{construction} has no criterion to draft.")
    from .make_forms import resolve_keystone_active, resolve_keystone_na_criteria
    # None ("[NEEDS REVIEW]" or unset) is treated as inactive, as the schema
    # says (diagnostic_classes.yaml, keystone_active_default).
    active = bool(resolve_keystone_active(lang_id, class_name, construction))
    keystone_na = tuple(c for c in resolve_keystone_na_criteria(class_name) if c in criteria)
    return Tab(lang_id, class_name, construction, kind, ids, rows, criteria, values, mode,
               keystone_active=active, keystone_na=keystone_na)


def _positions(lang_id: str) -> List[List[str]]:
    """[number, name, elements] for each position of the language's planar."""
    import pandas as pd
    planar = pd.read_csv(file_door.planar(lang_id).path, sep="\t", dtype=str,
                         keep_default_na=False)
    return [[r["Position"], r["Position_Name"], r["Elements"]] for _, r in planar.iterrows()]


# ---------------------------------------------------------------------------
# Step 1: the questions
# ---------------------------------------------------------------------------

def _definitions(class_name: str) -> Tuple[str, Dict[str, str]]:
    """The class's description and each criterion's, from the codebook."""
    for analysis in load_diagnostic_criteria()["analyses"]:
        if analysis["name"] == class_name:
            return (" ".join(str(analysis.get("description", "")).split()),
                    {c["name"]: " ".join(str(c.get("description", "")).split())
                     for c in analysis.get("diagnostic_criteria", [])})
    return "", {}


def _table(header: List[str], rows: List[List[str]]) -> str:
    def esc(v: str) -> str:
        return str(v).replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(esc(v) for v in r) + " |" for r in rows]
    return "\n".join(lines)


def _sources_rule(lang_name: str) -> str:
    return ("Name a reference only if you have it in front of you in this session; never cite "
            "a grammar, page or example from memory. Otherwise write what it really was: "
            f"`Claude's knowledge of {lang_name}` or `constructed examples`.")


def _instructions(tab: Tab) -> str:
    lang = get_display_name(tab.lang_id)
    if tab.mode == ANSWERS:
        return (
            "You are drafting answers for the annotator of this language, who will check every "
            f"one. Fill in `{ANSWERS_FILE}` beside this file: for each line, `answer` (one of "
            f"the criterion's values below), `confidence` ({', '.join(CONFIDENCES)}), `reasons` "
            "(a sentence or two: the test you applied, with an example where it helps) and "
            f"`sources` (what you relied on). {_sources_rule(lang)} Answer every criterion of a "
            "row, or leave the whole row blank if you cannot: a row is written only when "
            "complete. Answer from the definitions; use the answered rows to see how this "
            "annotator applies them, not as a pattern to copy (answers already drafted by "
            "Claude are left out of them). Do not edit the first four columns.")
    return (
        "You are writing test sentences for the annotator of this language, who will judge "
        "them and give every answer themselves. For each line of "
        f"`{ANSWERS_FILE}` beside this file, write in `test` the sentence, or a minimal pair "
        "separated by ` | `, that applies the criterion to that row's element in that "
        "position: natural sentences a speaker could judge, as short as the test allows, "
        "with the element where the planar puts it. Write the forms only, without marking "
        "any as good or bad: the annotator judges them, and a mark would decide for them. "
        f"Do not use `{EXAMPLE_SEPARATOR}` in a sentence. Then, for the record only (the "
        "annotator never sees it): `expected`, the answer you expect their judgement to "
        f"give (one of the criterion's values), `confidence` ({', '.join(CONFIDENCES)}) and "
        "`reasons` (why the test bears on the criterion, and what judgement you expect). "
        "Write a test for every criterion of a row, or leave the whole row blank if you "
        "cannot. Use the answered rows, and their examples where they have them, to see how "
        "this annotator tests each criterion. Do not edit the first four columns.")


def questions_text(tab: Tab) -> str:
    """The questions file. Holds no date or run detail, so the same tab
    gives the same text: its fingerprint ties answers to it."""
    about, defs = _definitions(tab.class_name)
    trailing = [c for c in TRAILING_COLUMNS if c in tab.header]
    answered = tab.examples()
    drafts = tab.to_draft()
    title = "Draft answers" if tab.mode == ANSWERS else "Test sentences"
    out = [
        f"# {title}: {get_display_name(tab.lang_id)}, {tab.class_name} / {tab.construction}",
        "",
        _instructions(tab),
        "",
        f"## {tab.class_name}",
        "",
        about or "(no description in schemas/diagnostic_criteria.yaml)",
        "",
        "## Criteria",
        "",
    ]
    for c in tab.criteria:
        allowed = ", ".join(tab.values.get(c) or [])
        out.append(f"- **{c}** ({allowed}): "
                   f"{defs.get(c) or '(no definition in schemas/diagnostic_criteria.yaml)'}")
    if tab.kind == ELEMENT_ROWS:
        if tab.keystone_active:
            na = (f" except {', '.join(f'`{c}`' for c in tab.keystone_na)}, which are `na` "
                  f"there" if tab.keystone_na else "")
            out += ["", "The keystone's row (the verb stem) is answered in this tab like any "
                        f"other row{na}."]
        else:
            out += ["", "The keystone's row (the verb stem) is not drafted: in this tab it is "
                        "`na`, for the annotator to enter."]
    out += ["", "## The planar structure: positions and their elements", ""]
    out.append(_table(["position", "name", "elements"], _positions(tab.lang_id)))
    out += ["", f"## Answered rows ({len(answered)})", ""]
    shown = tab.ids + tab.criteria + trailing
    out.append(_table(shown, [[tab.cell(r, c) for c in shown] for r in answered])
               if answered else "(none yet)")
    out += ["", f"## Rows to draft ({len(drafts)})", "",
            f"Each row's `item` in `{ANSWERS_FILE}` is these cells joined by "
            f"`{ITEM_SEPARATOR.strip()}`.", ""]
    out.append(_table(["row"] + tab.ids,
                      [[str(n)] + [tab.cell(r, c) for c in tab.ids] for n, r in drafts]))
    return "\n".join(out) + "\n"


def answers_template(tab: Tab, fingerprint: str) -> str:
    columns = COLUMNS[tab.mode]
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    w.writerow(columns)
    for n, r in tab.to_draft():
        for c in tab.criteria:
            w.writerow([fingerprint, n, tab.item(r), c] + [""] * (len(columns) - len(_GIVEN)))
    return buf.getvalue()


def out_problems(out: Path) -> List[str]:
    out = out.resolve()
    problems = []
    for name, repo in [("this public repository", ROOT), ("planars-data", file_door.CODED_DATA)]:
        repo = repo.resolve()
        if out == repo or repo in out.parents:
            problems.append(f"{out} is inside {name}; choose a folder outside both repositories "
                            f"(the annotation is unpublished).")
    for name in (QUESTIONS_FILE, ANSWERS_FILE):
        if (out / name).exists():
            problems.append(f"{out / name} already exists; choose an empty folder, so answers "
                            f"already written are never overwritten.")
    return problems


def write_questions(tab: Tab, out: Path) -> Tuple[int, str]:
    """Write the two files; return (rows to draft, the fingerprint)."""
    problems = out_problems(out)
    if problems:
        raise Refused("\n".join(problems))
    text = questions_text(tab)
    fp = file_door.fingerprint(text)
    out.mkdir(parents=True, exist_ok=True)
    (out / QUESTIONS_FILE).write_text(text, encoding="utf-8")
    (out / ANSWERS_FILE).write_text(answers_template(tab, fp), encoding="utf-8")
    return len(tab.to_draft()), fp


# ---------------------------------------------------------------------------
# Step 2: the answers
# ---------------------------------------------------------------------------

@dataclass
class Draft:
    row: int
    item: str
    # criterion: {"answer", "confidence", "reasons", "sources", "test"}; in
    # tests mode "answer" is Claude's expected answer (the log's only).
    cells: Dict[str, Dict[str, str]]


def _line_problem(tab: Tab, c: str, ln: dict) -> Tuple[Optional[str], Dict[str, str]]:
    """What is wrong with one drafted line (None if nothing), and its cell."""
    from .validate_coding import _ALWAYS_ALLOWED, _POSITION_NUMBER_PLACEHOLDER, _value_problem

    answer_col = "answer" if tab.mode == ANSWERS else "expected"
    val = ln[answer_col].strip().lower()
    allowed = {v.lower() for v in tab.values.get(c) or []} | _ALWAYS_ALLOWED
    if val not in allowed:
        problem = _value_problem(val, allowed, _POSITION_NUMBER_PLACEHOLDER in allowed,
                                 tab.lang_id)
        if problem or not val:
            return f"{answer_col} '{val}' — {problem or 'blank'}", {}
    conf = ln["confidence"].strip().lower()
    if conf not in CONFIDENCES:
        return f"confidence must be one of {list(CONFIDENCES)}", {}
    if not ln["reasons"].strip():
        return "no reasons given", {}
    test = ln.get("test", "").strip()
    if tab.mode == TESTS and (EXAMPLE_SEPARATOR in test or "\n" in test):
        return f"the test may not contain '{EXAMPLE_SEPARATOR}' or a line break", {}
    return None, {"answer": val, "confidence": conf, "reasons": ln["reasons"].strip(),
                  "sources": ln.get("sources", "").strip(), "test": test}


def read_answers(tab: Tab, text: str) -> Tuple[List[Draft], List[str], List[str]]:
    """(drafts to write, rows skipped with why, problems that stop everything).

    The fingerprint must match today's questions; every drafted line must
    pass ``_line_problem``."""
    columns = COLUMNS[tab.mode]
    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    if tuple(reader.fieldnames or ()) != columns:
        other = [m for m in MODES if tuple(reader.fieldnames or ()) == COLUMNS[m]]
        hint = f" (it is a {other[0]}-mode file: pass --mode {other[0]})" if other else ""
        return [], [], [f"{ANSWERS_FILE} must have the columns {list(columns)}; "
                        f"it has {reader.fieldnames}{hint}."]
    lines = list(reader)
    expected = file_door.fingerprint(questions_text(tab))
    stale = {ln["questions"] for ln in lines} - {expected}
    if stale:
        return [], [], ["the tab has changed since these questions were written (their "
                        "fingerprint no longer matches); run the first step again and "
                        "answer the new questions."]

    targets = {n: r for n, r in tab.to_draft()}
    by_row: Dict[int, List[dict]] = {}
    problems: List[str] = []
    for ln in lines:
        try:
            by_row.setdefault(int(ln["row"]), []).append(ln)
        except ValueError:
            problems.append(f"row {ln['row']!r} is not a row number")
    drafts: List[Draft] = []
    skipped: List[str] = []
    drafted = DRAFTED[tab.mode]
    for n, row_lines in sorted(by_row.items()):
        if n not in targets:
            problems.append(f"row {n} is not one of the rows to draft")
            continue
        r = targets[n]
        label = f"row {n} ({tab.item(r)})"
        if any(ln["item"] != tab.item(r) for ln in row_lines):
            problems.append(f"{label}: its item was edited in {ANSWERS_FILE}")
            continue
        filled = [ln for ln in row_lines if ln[drafted].strip()]
        if not filled:
            skipped.append(f"{label}: left blank")
            continue
        got = {ln["criterion"] for ln in filled}
        if got != set(tab.criteria):
            skipped.append(f"{label}: not every criterion drafted "
                           f"(missing {sorted(set(tab.criteria) - got)}), so not written")
            continue
        cells = {}
        for ln in filled:
            problem, cell = _line_problem(tab, ln["criterion"], ln)
            if (not problem and tab.is_keystone_row(r) and ln["criterion"] in tab.keystone_na
                    and cell["answer"] != "na"):
                problem = (f"must be 'na' on the keystone's row (keystone_na_criteria, "
                           f"schemas/diagnostic_classes.yaml)")
            if problem:
                problems.append(f"{label}, {ln['criterion']}: {problem}")
            else:
                cells[ln["criterion"]] = cell
        if len(cells) == len(tab.criteria):
            drafts.append(Draft(n, tab.item(r), cells))
    return drafts, skipped, problems


def source_mark(by: str, today: Optional[datetime.date] = None) -> str:
    return f"{CLAUDE_DRAFT_SOURCE_PREFIX} ({by}, {(today or datetime.date.today()).isoformat()})"


def example_text(tab: Tab, d: Draft) -> str:
    """The Example cell for a row's tests: the one test, or each criterion's
    labelled and separated by the schema's example separator."""
    if len(tab.criteria) == 1:
        return d.cells[tab.criteria[0]]["test"]
    return f"{EXAMPLE_SEPARATOR} ".join(f"{c}: {d.cells[c]['test']}" for c in tab.criteria)


def written_cells(tab: Tab, d: Draft, mark: str) -> Dict[str, str]:
    """What a drafted row puts in the sheet, column by column."""
    if tab.mode == TESTS:
        return {EXAMPLE_COLUMN: example_text(tab, d)}
    cells = {c: d.cells[c]["answer"] for c in tab.criteria}
    cells[SOURCE_COLUMN] = mark
    return cells


def live_check(tab: Tab, drafts: List[Draft], live: List[List[str]]) -> Tuple[List[Draft], List[str]]:
    """The drafts whose live row is still the same row and still blank."""
    header = live[0] if live else []
    absent = [c for c in tab.ids + tab.must_be_blank if c not in header]
    if absent:
        raise Refused(f"the live tab has no {absent} column; it no longer matches the local "
                      f"TSV. Run import-sheets, then the first step again.")
    col = {h: i for i, h in enumerate(header)}

    def cell(row: List[str], name: str) -> str:
        return row[col[name]].strip() if col[name] < len(row) else ""

    ok, left = [], []
    for d in drafts:
        row = live[d.row - 1] if d.row - 1 < len(live) else []
        if ITEM_SEPARATOR.join(cell(row, c) for c in tab.ids) != d.item:
            left.append(f"row {d.row} ({d.item}): the live row is now a different one; "
                        f"left alone")
        elif any(cell(row, c) for c in tab.must_be_blank):
            left.append(f"row {d.row} ({d.item}): someone has filled it since; left alone")
        else:
            ok.append(d)
    return ok, left


def log_text(old: Optional[str], tab: Tab, drafts: List[Draft], *, by: str, model: str,
             fingerprint: str, when: str) -> str:
    records = []
    if old:
        reader = csv.DictReader(io.StringIO(old), delimiter="\t")
        if tuple(reader.fieldnames or ()) != LOG_COLUMNS:
            raise Refused(f"the drafts log's columns are {reader.fieldnames}, not "
                          f"{list(LOG_COLUMNS)}; nothing was written.")
        records = list(reader)
    for d in drafts:
        for c in tab.criteria:
            x = d.cells[c]
            records.append(dict(zip(LOG_COLUMNS, (
                when, by, model, fingerprint, tab.mode, tab.class_name, tab.construction,
                str(d.row), d.item, c, x["test"], x["answer"], x["confidence"], x["reasons"],
                x["sources"], ""))))
    return file_door.tsv_text(LOG_COLUMNS, records)


# ---------------------------------------------------------------------------
# What the annotator sees of a draft: its confidence, as a note and a colour
# ---------------------------------------------------------------------------

LogKey = Tuple[str, str, str, str]   # (class, construction, item, criterion)


def logged_drafts(lang_id: str) -> Dict[LogKey, Dict[str, str]]:
    """Each cell's latest drafted answer in the language's drafts log (answers
    mode only: a tests-mode line's answer is Claude's expectation, never shown)."""
    text = file_door.read(file_door.drafts(lang_id))
    if not text:
        return {}
    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    if tuple(reader.fieldnames or ()) != LOG_COLUMNS:
        raise ValueError(f"{file_door.drafts(lang_id).relpath} has the columns "
                         f"{reader.fieldnames}, not {list(LOG_COLUMNS)}")
    out: Dict[LogKey, Dict[str, str]] = {}
    for rec in reader:
        if rec["mode"] == TESTS:
            continue
        if rec["mode"] != ANSWERS or rec["confidence"] not in CONFIDENCES:
            raise ValueError(f"{file_door.drafts(lang_id).relpath}: a line with mode "
                             f"{rec['mode']!r} and confidence {rec['confidence']!r}; modes are "
                             f"{list(MODES)}, confidences {list(CONFIDENCES)}")
        out[(rec["class"], rec["construction"], rec["item"], rec["criterion"])] = rec
    return out


def draft_note(rec: Dict[str, str]) -> str:
    """A drafted cell's note: Claude's confidence, reasons and sources."""
    sources = rec["sources"].strip()
    return (f"{CLAUDE_DRAFT_SOURCE_PREFIX}, {rec['confidence']} confidence: "
            f"{rec['reasons'].strip()}" + (f" (Sources: {sources})" if sources else ""))


def draft_marks(class_name: str, construction: str, grid: List[List[str]],
                logged: Dict[LogKey, Dict[str, str]]
                ) -> Dict[Tuple[int, int], Tuple[Dict[str, float], str]]:
    """{(row_idx, col_idx) 0-based: (colour, note)} for each cell of the tab
    (``grid``, header first, as the sheet holds it now) that is still
    Claude's draft: its row's Source is the Claude-draft mark and the cell
    holds the answer the log has for that row (by item, not row number, so
    a row moved since is still found) and criterion."""
    mine = {(item, crit): rec for (cls, cons, item, crit), rec in logged.items()
            if cls == class_name and cons == construction}
    if not grid or not mine:
        return {}
    header = [h.strip() for h in grid[0]]
    ids = row_columns(class_name, construction)
    if SOURCE_COLUMN not in header or any(c not in header for c in ids):
        return {}
    at = {name: i for i, name in enumerate(header)}

    def cell(row: List[str], i: int) -> str:
        return row[i].strip() if i < len(row) else ""

    marks = {}
    for r, row in enumerate(grid[1:], start=1):
        if not is_claude_draft(cell(row, at[SOURCE_COLUMN])):
            continue
        item = ITEM_SEPARATOR.join(cell(row, at[c]) for c in ids)
        for name, c in at.items():
            rec = mine.get((item, name))
            if rec is not None and cell(row, c).lower() == rec["answer"].strip().lower():
                marks[(r, c)] = (DRAFT_COLOURS[rec["confidence"]], draft_note(rec))
    return marks


def show_drafts(ss, ws, tab: Tab) -> int:
    """Paint the colour and note on each of ``ws``'s cells still Claude's
    draft, as the daily check will; return how many."""
    from .validate_coding import paint_cells, read_cells, write_notes
    notes, grid = read_cells(ss).get(ws.title, ({}, []))
    marks = draft_marks(tab.class_name, tab.construction, grid, logged_drafts(tab.lang_id))
    paint_cells(ws, {k: colour for k, (colour, _) in marks.items()})
    write_notes(ws, notes, None, drafts={k: note for k, (_, note) in marks.items()})
    return len(marks)


def _quoted(title: str) -> str:
    return "'" + title.replace("'", "''") + "'"


def apply_answers(tab: Tab, answers_text: str, *, by: str, model: str, apply: bool) -> int:
    """Step 2. Returns how many rows were (or would be) written."""
    from gspread.utils import rowcol_to_a1

    drafts, skipped, problems = read_answers(tab, answers_text)
    if problems:
        raise Refused("nothing was written:\n  " + "\n  ".join(problems))
    for s in skipped:
        print(f"  skipped {s}")
    if not drafts:
        print("  no complete rows to write")
        return 0

    sid = drive_ids.class_sheets(drive._load_drive_config(), tab.lang_id).get(tab.class_name)
    if not sid:
        raise Refused(f"the ID file has no {tab.class_name} sheet for {tab.lang_id}.")
    ss = get_doorway().open_spreadsheet(sid)
    ws = ss.worksheet(tab.construction)
    live = ws.get_all_values()
    drafts, left = live_check(tab, drafts, live)
    for s in left:
        print(f"  {s}")
    mark = source_mark(by)
    col = {h: i for i, h in enumerate(live[0])}
    data = []
    for d in drafts:
        cells = written_cells(tab, d, mark)
        for name, value in cells.items():
            data.append({"range": f"{_quoted(ws.title)}!{rowcol_to_a1(d.row, col[name] + 1)}",
                         "values": [[value]]})
        print(f"  row {d.row} ({d.item}): " + "; ".join(f"{k}: {v}" for k, v in cells.items()))
    what = (f"Source '{mark}'" if tab.mode == ANSWERS
            else f"test sentences in {EXAMPLE_COLUMN}, answers left to the annotator")
    if not apply:
        print(f"\nWould write {len(drafts)} row(s), {what}. Nothing written; "
              f"add --apply to write.")
        return len(drafts)
    if not drafts:
        print("\nNothing written: no row is still blank in the live tab.")
        return 0
    ss.values_batch_update({"valueInputOption": "RAW", "data": data})
    target = file_door.drafts(tab.lang_id)
    when = datetime.datetime.now(datetime.timezone.utc).strftime(file_door.CHANGE_LOG_TIME_FORMAT)
    file_door.write(target, log_text(file_door.read(target), tab, drafts, by=by, model=model,
                                     fingerprint=file_door.fingerprint(questions_text(tab)),
                                     when=when),
                    why=f"{len(drafts)} row(s) of {tab.class_name}/{tab.construction} "
                        f"drafted ({tab.mode}) by {model} for {by}")
    print(f"\nWrote {len(drafts)} row(s) to {tab.class_name} / {tab.construction}, {what}, "
          f"and logged them in {file_door.drafts(tab.lang_id).relpath}.")
    if tab.mode == ANSWERS:
        shown = show_drafts(ss, ws, tab)
        print(f"Marked {shown} drafted cell(s) with a note and a colour giving Claude's "
              f"confidence.")
    return len(drafts)


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Claude drafts answers, or test sentences, in one tab; the annotator "
                    "decides (#338).")
    ap.add_argument("--lang", required=True, metavar="LANG_ID")
    ap.add_argument("--class", required=True, dest="class_name", metavar="CLASS")
    ap.add_argument("--construction", required=True)
    ap.add_argument("--mode", choices=MODES, default=ANSWERS,
                    help="answers (Claude drafts the answers) or tests (Claude writes test "
                         "sentences into Example; the annotator answers). Same in both steps.")
    step = ap.add_mutually_exclusive_group(required=True)
    step.add_argument("--out", type=Path, metavar="DIR",
                      help=f"step 1: write {QUESTIONS_FILE} and {ANSWERS_FILE} here "
                           f"(outside both repositories)")
    step.add_argument("--answers", type=Path, metavar="FILE",
                      help=f"step 2: the filled-in {ANSWERS_FILE}")
    ap.add_argument("--model", help="step 2: the model ID of the Claude that drafted")
    ap.add_argument("--by", help="step 2: who asked for the drafts (a name in people.yaml)")
    ap.add_argument("--apply", action="store_true",
                    help="step 2: write to the sheet and the drafts log")
    return ap


def main(args: argparse.Namespace | None = None) -> None:
    if args is None:
        args = build_parser().parse_args()
    try:
        tab = load_tab(args.lang, args.class_name, args.construction, args.mode)
        if args.out:
            n, fp = write_questions(tab, args.out)
            mode = f" --mode {args.mode}" if args.mode != ANSWERS else ""
            print(f"{n} row(s) to draft in {args.class_name} / {args.construction} "
                  f"(questions {fp}).\nFill in {args.out / ANSWERS_FILE} from "
                  f"{args.out / QUESTIONS_FILE}, then run:\n"
                  f"  python -m coding draft-answers --lang {args.lang} --class "
                  f"{args.class_name} --construction {args.construction}{mode} --answers "
                  f"{args.out / ANSWERS_FILE} --model MODEL_ID --by NAME")
            return
        if not args.model or not args.by:
            raise Refused("step 2 needs --model (the drafting Claude's model ID) and --by "
                          "(who asked, a name in people.yaml).")
        from .decisions import checked_names
        try:
            by = checked_names(args.by)
        except ValueError as e:
            raise Refused(str(e))
        apply_answers(tab, args.answers.read_text(encoding="utf-8"), by=by,
                      model=args.model, apply=args.apply)
    except Refused as e:
        print(f"Refused: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

"""`python -m coding draft-answers`: Claude drafts blank answers, the
annotator decides (#338; design: docs/claude-assisted-annotation-design.md).

The sanctioned way for Claude to help fill a class sheet: it writes answer
cells and Source only, never tabs, columns or sharing, and records every
drafted cell in a log. Two steps, both run by a Claude Code session (the
coordinator's, or an annotator's own Claude); the session's Claude is the
one that answers (Jeff, 2026-12-08: no API key, nothing sent anywhere new):

1. **Questions.** ``draft-answers --lang L --class C --construction X --out DIR``
   writes ``DIR/questions.md`` (the class and criterion definitions from
   ``schemas/diagnostic_criteria.yaml``, the planar's positions and
   elements, the rows the annotator has answered, as examples of how they
   apply the definitions (Claude's own drafts left out), and the rows to
   draft) and ``DIR/answers.tsv``, one line per
   cell to draft, for Claude to fill in (``ANSWER_COLUMNS``). DIR must be
   outside both repositories (the annotation is unpublished). Read from the
   local TSV, so run ``import-sheets`` first if the sheet changed today.
2. **Answers.** ``draft-answers --lang L --class C --construction X
   --answers DIR/answers.tsv --model MODEL_ID --by NAME [--apply]`` checks
   each answer (a value the criterion allows; a confidence; reasons), then,
   with ``--apply``, writes them into the live tab through the Drive door
   and appends one line per cell to the language's drafts log
   (``file_door.drafts``: ``records/drafts.tsv``, ``LOG_COLUMNS``).
   Without ``--apply`` it shows what it would write.

**Which rows.** Element-row and pair-row tabs (``DRAFTED_ROW_TYPES``); a
keyed-row tab is refused with a message, not guessed at. A row is named
by its shape's identifying columns (``row_columns``: Element, Position_Name
and Position_Number; or a pair shape's), joined into one ``item``. A row
is drafted only whole: every criterion blank and Source blank (free-entry
criteria aside, which may stay blank), and, on an element-row tab, not the
keystone's row (a pair naming the keystone is drafted). Source is per row, and a
row-level mark (``is_claude_draft``) on a row the annotator half-filled
would call their answers drafts. For the same reason a row in answers.tsv
is written only if every criterion in it is answered; a row left wholly
blank is skipped.

**Staying safe against the annotator's own edits.** The answers carry the
questions' fingerprint, and step 2 rebuilds the questions from today's
local TSV: if they differ, nothing is written (run step 1 again). Then it
re-reads the live tab and writes a row only if that row still has the same
item and is still blank; any other row is reported and
left alone. The Drive door refuses a change to a filled cell in any case.

**What a drafted row says.** Its Source becomes
``Claude draft (NAME, YYYY-MM-DD)`` (``CLAUDE_DRAFT_SOURCE_PREFIX``), which
chapters and releases already count. The annotator checks each answer and
replaces the mark with their own source. The log's ``review`` column is
left blank here; comparing drafts with the annotator's final answers on
import (accepted, corrected, unchecked) is the design's next piece.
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
    CLAUDE_DRAFT_SOURCE_PREFIX, ELEMENT_ROW_COLUMNS, ELEMENT_ROWS, PAIR_ROWS, TRAILING_COLUMNS,
    is_claude_draft, is_keystone, row_columns, row_type,
)

from . import drive, drive_ids, file_door
from .drive_doorway import get_doorway
from .schemas import free_entry_kind, load_diagnostic_criteria

ROOT = Path(__file__).resolve().parent.parent

SOURCE_COLUMN = "Source"
if SOURCE_COLUMN not in TRAILING_COLUMNS:
    raise RuntimeError(f"schemas/planar.yaml's trailing_columns {TRAILING_COLUMNS} have no "
                       f"{SOURCE_COLUMN!r}; draft-answers writes its mark there")
# The column that marks the keystone's row on an element-row tab.
POSITION_NAME = next(c for c in ELEMENT_ROW_COLUMNS if c == "Position_Name")

QUESTIONS_FILE = "questions.md"
ANSWERS_FILE = "answers.tsv"
# Filled by the command: questions .. criterion. Filled by Claude: the rest.
ANSWER_COLUMNS = ("questions", "row", "item", "criterion",
                  "answer", "confidence", "reasons", "sources")
CONFIDENCES = ("high", "medium", "low")
LOG_COLUMNS = ("when (UTC)", "asked by", "model", "questions", "class", "construction",
               "row", "item", "criterion", "answer", "confidence",
               "reasons", "sources", "review")
# How a row's identifying cells are joined into its ``item``.
ITEM_SEPARATOR = " | "
# The row shapes drafted; keyed rows (biuniqueness_deviations) are refused.
DRAFTED_ROW_TYPES = (ELEMENT_ROWS, PAIR_ROWS)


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

    @property
    def header(self) -> List[str]:
        return self.rows[0]

    def cell(self, row: List[str], name: str) -> str:
        i = self.header.index(name)
        return row[i].strip() if i < len(row) else ""

    def item(self, row: List[str]) -> str:
        """What the row is about, as one line (its identifying cells)."""
        return ITEM_SEPARATOR.join(self.cell(row, c) for c in self.ids)

    def is_blank(self, row: List[str]) -> bool:
        return all(not self.cell(row, c) for c in self.criteria + [SOURCE_COLUMN])

    def is_answered(self, row: List[str]) -> bool:
        return all(self.cell(row, c) for c in self.criteria)

    def is_keystone_row(self, row: List[str]) -> bool:
        # Only an element-row tab has a keystone row; a pair can name the
        # keystone as one of its elements and is drafted like any other.
        return self.kind == ELEMENT_ROWS and is_keystone(self.cell(row, POSITION_NAME))

    def to_draft(self) -> List[Tuple[int, List[str]]]:
        """(sheet row number, row) for every row to draft."""
        return [(n, r) for n, r in enumerate(self.rows[1:], start=2)
                if not self.is_keystone_row(r) and self.is_blank(r)]

    def examples(self) -> List[List[str]]:
        """Rows the annotator has answered: complete, not the keystone's,
        and not a Claude draft (which shows Claude's judgement, not theirs)."""
        return [r for r in self.rows[1:]
                if not self.is_keystone_row(r) and self.is_answered(r)
                and not is_claude_draft(self.cell(r, SOURCE_COLUMN))]


def load_tab(lang_id: str, class_name: str, construction: str) -> Tab:
    from .validate_coding import _load_param_map, _read_tsv_rows

    kind = row_type(class_name, construction)
    if kind not in DRAFTED_ROW_TYPES:
        raise Refused(f"{class_name}/{construction} has {kind}; draft-answers drafts "
                      f"{' and '.join(DRAFTED_ROW_TYPES)} tabs only (#338).")
    ids = row_columns(class_name, construction)
    info = _load_param_map(lang_id).get(class_name, {}).get(construction)
    if info is None:
        raise Refused(f"{class_name}/{construction} is not in diagnostics_{lang_id}.yaml.")
    rows = _read_tsv_rows(lang_id, class_name, construction)
    missing = [c for c in ids + [SOURCE_COLUMN] if c not in rows[0]]
    if missing:
        raise Refused(f"the local TSV for {class_name}/{construction} has no {missing} column; "
                      f"run python -m coding import-sheets --lang {lang_id}, then try again.")
    values = info["values"]
    criteria = [c for c in info["params"] if c in rows[0] and not free_entry_kind(values.get(c))]
    if not criteria:
        raise Refused(f"{class_name}/{construction} has no criterion to draft.")
    return Tab(lang_id, class_name, construction, kind, ids, rows, criteria, values)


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


def questions_text(tab: Tab) -> str:
    """The questions file. Holds no date or run detail, so the same tab
    gives the same text: its fingerprint ties answers to it."""
    about, defs = _definitions(tab.class_name)
    trailing = [c for c in TRAILING_COLUMNS if c in tab.header]
    answered = tab.examples()
    drafts = tab.to_draft()
    out = [
        f"# Draft answers: {get_display_name(tab.lang_id)}, "
        f"{tab.class_name} / {tab.construction}",
        "",
        "You are drafting answers for the annotator of this language, who will check "
        f"every one. Fill in `{ANSWERS_FILE}` beside this file: for each line, `answer` "
        "(one of the criterion's values below), `confidence` "
        f"({', '.join(CONFIDENCES)}), `reasons` (a sentence or two: the test you applied, "
        "with an example where it helps) and `sources` (what you relied on). Name a "
        "reference in `sources` only if you have it in front of you in this session; never "
        "cite a grammar, page or example from memory. Otherwise write what it really was: "
        f"`Claude's knowledge of {get_display_name(tab.lang_id)}` or `constructed examples`. "
        "Answer every criterion of a row, or "
        "leave the whole row blank if you cannot: a row is written only when complete. "
        "Answer from the definitions; use the answered rows to see how this annotator "
        "applies them, not as a pattern to copy (answers already drafted by Claude are left "
        "out of them). Do not edit the first four columns.",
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
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    w.writerow(ANSWER_COLUMNS)
    for n, r in tab.to_draft():
        for c in tab.criteria:
            w.writerow([fingerprint, n, tab.item(r), c, "", "", "", ""])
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
    answers: Dict[str, Tuple[str, str, str, str]]   # criterion: (answer, confidence, reasons, sources)


def read_answers(tab: Tab, text: str) -> Tuple[List[Draft], List[str], List[str]]:
    """(drafts to write, rows skipped with why, problems that stop everything).

    The fingerprint must match today's questions; every answer must be a
    value its criterion allows, with a confidence and reasons."""
    from .validate_coding import _ALWAYS_ALLOWED, _POSITION_NUMBER_PLACEHOLDER, _value_problem

    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    if tuple(reader.fieldnames or ()) != ANSWER_COLUMNS:
        return [], [], [f"{ANSWERS_FILE} must have the columns {list(ANSWER_COLUMNS)}; "
                        f"it has {reader.fieldnames}."]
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
    for n, row_lines in sorted(by_row.items()):
        if n not in targets:
            problems.append(f"row {n} is not one of the rows to draft")
            continue
        r = targets[n]
        label = f"row {n} ({tab.item(r)})"
        if any(ln["item"] != tab.item(r) for ln in row_lines):
            problems.append(f"{label}: its item was edited in {ANSWERS_FILE}")
            continue
        filled = [ln for ln in row_lines if ln["answer"].strip()]
        if not filled:
            skipped.append(f"{label}: left blank")
            continue
        got = {ln["criterion"] for ln in filled}
        if got != set(tab.criteria):
            skipped.append(f"{label}: not every criterion answered "
                           f"(missing {sorted(set(tab.criteria) - got)}), so not written")
            continue
        answers = {}
        for ln in filled:
            c, val = ln["criterion"], ln["answer"].strip().lower()
            allowed = {v.lower() for v in tab.values.get(c) or []} | _ALWAYS_ALLOWED
            if val not in allowed:
                problem = _value_problem(val, allowed, _POSITION_NUMBER_PLACEHOLDER in allowed,
                                         tab.lang_id)
                if problem:
                    problems.append(f"{label}, {c}: '{val}' — {problem}")
                    continue
            conf = ln["confidence"].strip().lower()
            if conf not in CONFIDENCES:
                problems.append(f"{label}, {c}: confidence must be one of {list(CONFIDENCES)}")
                continue
            if not ln["reasons"].strip():
                problems.append(f"{label}, {c}: no reasons given")
                continue
            answers[c] = (val, conf, ln["reasons"].strip(), ln["sources"].strip())
        if len(answers) == len(tab.criteria):
            drafts.append(Draft(n, tab.item(r), answers))
    return drafts, skipped, problems


def source_mark(by: str, today: Optional[datetime.date] = None) -> str:
    return f"{CLAUDE_DRAFT_SOURCE_PREFIX} ({by}, {(today or datetime.date.today()).isoformat()})"


def live_check(tab: Tab, drafts: List[Draft], live: List[List[str]]) -> Tuple[List[Draft], List[str]]:
    """The drafts whose live row is still the same row and still blank."""
    header = live[0] if live else []
    need = tab.ids + tab.criteria + [SOURCE_COLUMN]
    absent = [c for c in need if c not in header]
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
        elif any(cell(row, c) for c in tab.criteria + [SOURCE_COLUMN]):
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
            answer, conf, reasons, sources = d.answers[c]
            records.append(dict(zip(LOG_COLUMNS, (
                when, by, model, fingerprint, tab.class_name, tab.construction, str(d.row),
                d.item, c, answer, conf, reasons, sources, ""))))
    return file_door.tsv_text(LOG_COLUMNS, records)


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
        cells = {c: d.answers[c][0] for c in tab.criteria}
        cells[SOURCE_COLUMN] = mark
        for name, value in cells.items():
            data.append({"range": f"{_quoted(ws.title)}!{rowcol_to_a1(d.row, col[name] + 1)}",
                         "values": [[value]]})
        print(f"  row {d.row} ({d.item}): "
              + ", ".join(f"{c}={d.answers[c][0]} ({d.answers[c][1]})" for c in tab.criteria))
    if not apply:
        print(f"\nWould write {len(drafts)} row(s), Source '{mark}'. Nothing written; "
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
                        f"drafted by {model} for {by}")
    print(f"\nWrote {len(drafts)} row(s) to {tab.class_name} / {tab.construction}, Source "
          f"'{mark}', and logged them in {file_door.drafts(tab.lang_id).relpath}.")
    return len(drafts)


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Claude drafts blank answers in one tab; the annotator checks them (#338).")
    ap.add_argument("--lang", required=True, metavar="LANG_ID")
    ap.add_argument("--class", required=True, dest="class_name", metavar="CLASS")
    ap.add_argument("--construction", required=True)
    step = ap.add_mutually_exclusive_group(required=True)
    step.add_argument("--out", type=Path, metavar="DIR",
                      help=f"step 1: write {QUESTIONS_FILE} and {ANSWERS_FILE} here "
                           f"(outside both repositories)")
    step.add_argument("--answers", type=Path, metavar="FILE",
                      help=f"step 2: the filled-in {ANSWERS_FILE}")
    ap.add_argument("--model", help="step 2: the model ID of the Claude that answered")
    ap.add_argument("--by", help="step 2: who asked for the drafts (a name in people.yaml)")
    ap.add_argument("--apply", action="store_true",
                    help="step 2: write to the sheet and the drafts log")
    return ap


def main(args: argparse.Namespace | None = None) -> None:
    if args is None:
        args = build_parser().parse_args()
    try:
        tab = load_tab(args.lang, args.class_name, args.construction)
        if args.out:
            n, fp = write_questions(tab, args.out)
            print(f"{n} row(s) to draft in {args.class_name} / {args.construction} "
                  f"(questions {fp}).\nAnswer {args.out / ANSWERS_FILE} from "
                  f"{args.out / QUESTIONS_FILE}, then run:\n"
                  f"  python -m coding draft-answers --lang {args.lang} --class "
                  f"{args.class_name} --construction {args.construction} --answers "
                  f"{args.out / ANSWERS_FILE} --model MODEL_ID --by NAME")
            return
        if not args.model or not args.by:
            raise Refused("step 2 needs --model (the answering Claude's model ID) and --by "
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

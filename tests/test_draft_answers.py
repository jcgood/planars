"""draft-answers (coding/draft_answers.py, #338) against the offline Drive
and the frozen data: questions, answers checked, rows written, the log."""
from __future__ import annotations

import csv
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from coding import draft_answers as da
from coding import drive_doorway, drive_ids, file_door
from command_runner import run_command
from fake_drive import FakeDriveDoorway, use_frozen_coded_data
from planars.schema_values import CLAUDE_DRAFT_SOURCE_PREFIX, is_claude_draft

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "coded_data").exists(),
                                reason="coded_data/ (planars-data) is not checked out")

LANG, CLS, TAB = "stan1293", "proform", "vp_ellipsis"
ARGS = ["--lang", LANG, "--class", CLS, "--construction", TAB]
BY, MODEL = "Adam Tallman", "claude-test-model"


@pytest.fixture()
def env(monkeypatch, tmp_path):
    doorway = FakeDriveDoorway.from_fixtures()
    use_frozen_coded_data(monkeypatch, tmp_path)
    monkeypatch.setattr(sys.modules["coding.drive"], "_load_drive_config",
                        FakeDriveDoorway.drive_config)
    drive_doorway.set_doorway(doorway)

    def run(*argv: str) -> str:
        monkeypatch.setattr(sys, "argv", ["draft-answers", *argv])
        buf = io.StringIO()
        with redirect_stdout(buf):
            run_command(da, "draft-answers")
        return buf.getvalue()

    try:
        yield doorway, run, tmp_path / "questions"
    finally:
        drive_doorway.set_doorway(None)


def _live(doorway):
    sid = drive_ids.class_sheet_id(FakeDriveDoorway.drive_config(), LANG, CLS)
    return doorway.spreadsheet(sid).worksheet(TAB)


def _fill(out: Path, rows: int, answer: str = "y", mode: str = da.ANSWERS,
          test: str = "They did. | They did so.") -> Path:
    """Draft the first ``rows`` rows of answers.tsv; leave the rest blank."""
    path = out / da.ANSWERS_FILE
    lines = list(csv.DictReader(io.StringIO(path.read_text()), delimiter="\t"))
    wanted = sorted({int(ln["row"]) for ln in lines})[:rows]
    for ln in lines:
        if int(ln["row"]) in wanted:
            if mode == da.ANSWERS:
                ln.update(answer=answer, confidence="medium", reasons="a test reason",
                          sources="constructed examples")
            else:
                ln.update(test=test, expected=answer, confidence="medium",
                          reasons="a test reason")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=da.COLUMNS[mode], delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(lines)
    path.write_text(buf.getvalue())
    return path


def test_the_frozen_tab_has_rows_to_draft():
    tab = da.load_tab(LANG, CLS, TAB)
    assert tab.to_draft(), "the test needs a tab with wholly blank rows"


def test_questions_then_dry_run_writes_nothing(env):
    doorway, run, out = env
    before = _live(doorway).get_all_values()
    assert "row(s) to draft" in run(*ARGS, "--out", str(out))
    text = (out / da.QUESTIONS_FILE).read_text()
    assert "## Criteria" in text and "shareable_proform_replace" in text
    answers = _fill(out, 2)
    said = run(*ARGS, "--answers", str(answers), "--model", MODEL, "--by", BY)
    assert "Would write 2 row(s)" in said
    assert _live(doorway).get_all_values() == before
    assert file_door.read(file_door.drafts(LANG)) is None


def test_apply_writes_answers_mark_and_log(env):
    doorway, run, out = env
    run(*ARGS, "--out", str(out))
    tab = da.load_tab(LANG, CLS, TAB)
    first = tab.to_draft()[0][0]
    answers = _fill(out, 1, answer="n")
    run(*ARGS, "--answers", str(answers), "--model", MODEL, "--by", BY, "--apply")
    live = _live(doorway).get_all_values()
    header, row = live[0], live[first - 1]
    for c in tab.criteria:
        assert row[header.index(c)] == "n"
    source = row[header.index(da.SOURCE_COLUMN)]
    assert source.startswith(f"{CLAUDE_DRAFT_SOURCE_PREFIX} ({BY}, ") and is_claude_draft(source)
    log = list(csv.DictReader(io.StringIO(file_door.read(file_door.drafts(LANG))), delimiter="\t"))
    assert [(l["row"], l["answer"], l["model"], l["asked by"]) for l in log] == \
        [(str(first), "n", MODEL, BY)] * len(tab.criteria)
    # A repeat finds the row filled, and writes and logs nothing more.
    said = run(*ARGS, "--answers", str(answers), "--model", MODEL, "--by", BY, "--apply")
    assert "someone has filled it since" in said
    assert len(list(csv.DictReader(io.StringIO(file_door.read(file_door.drafts(LANG))),
                                   delimiter="\t"))) == len(tab.criteria)


def test_a_row_filled_in_the_sheet_meanwhile_is_left_alone(env):
    doorway, run, out = env
    run(*ARGS, "--out", str(out))
    tab = da.load_tab(LANG, CLS, TAB)
    first = tab.to_draft()[0][0]
    ws = _live(doorway)
    col = ws.get_all_values()[0].index(tab.criteria[0]) + 1
    ws.update_cell(first, col, "both")
    said = run(*ARGS, "--answers", str(_fill(out, 1)), "--model", MODEL, "--by", BY, "--apply")
    assert "someone has filled it since" in said
    assert ws.get_all_values()[first - 1][col - 1] == "both"
    assert file_door.read(file_door.drafts(LANG)) is None


def test_bad_answers_stop_everything(env):
    _, run, out = env
    run(*ARGS, "--out", str(out))
    with pytest.raises(SystemExit):
        run(*ARGS, "--answers", str(_fill(out, 1, answer="maybe")),
            "--model", MODEL, "--by", BY, "--apply")
    assert file_door.read(file_door.drafts(LANG)) is None


def test_an_unknown_name_is_refused(env):
    _, run, out = env
    run(*ARGS, "--out", str(out))
    with pytest.raises(SystemExit):
        run(*ARGS, "--answers", str(_fill(out, 1)), "--model", MODEL, "--by", "Nobody")


def test_out_inside_a_repository_is_refused(env):
    _, run, _ = env
    with pytest.raises(SystemExit):
        run(*ARGS, "--out", str(ROOT / "nope"))
    assert not (ROOT / "nope").exists()


def test_keyed_row_tabs_are_refused():
    with pytest.raises(da.Refused, match="tabs only"):
        da.load_tab(LANG, "biuniqueness_deviations", "morphemes")


PAIR_CLS, PAIR_TAB = "coreference", "np_coreference"
PAIR_ARGS = ["--lang", LANG, "--class", PAIR_CLS, "--construction", PAIR_TAB]


def test_a_pair_tab_is_drafted_by_its_pair(env):
    doorway, run, out = env
    tab = da.load_tab(LANG, PAIR_CLS, PAIR_TAB)
    assert tab.to_draft(), "the test needs a pair tab with wholly blank rows"
    first, row = tab.to_draft()[0]
    run(*PAIR_ARGS, "--out", str(out))
    lines = (out / da.ANSWERS_FILE).read_text().splitlines()
    assert tab.item(row) in lines[1]          # the pair's own cells name the row
    run(*PAIR_ARGS, "--answers", str(_fill(out, 1, answer="n")),
        "--model", MODEL, "--by", BY, "--apply")
    sid = drive_ids.class_sheet_id(FakeDriveDoorway.drive_config(), LANG, PAIR_CLS)
    live = doorway.spreadsheet(sid).worksheet(PAIR_TAB).get_all_values()
    header = live[0]
    assert all(live[first - 1][header.index(c)] == "n" for c in tab.criteria)
    assert is_claude_draft(live[first - 1][header.index(da.SOURCE_COLUMN)])
    log = list(csv.DictReader(io.StringIO(file_door.read(file_door.drafts(LANG))), delimiter="\t"))
    assert {l["item"] for l in log} == {tab.item(row)}


def test_claude_drafts_are_not_shown_as_the_annotators_examples():
    tab = da.load_tab(LANG, PAIR_CLS, PAIR_TAB)
    tab.rows = [list(r) for r in tab.rows]
    r = tab.examples()[0]
    r[tab.header.index(da.SOURCE_COLUMN)] = "Claude draft (Adam, 2026-10-27)"
    assert r not in tab.examples()


# --- tests mode: Claude writes the test sentences, the annotator answers ---

TEST_ARGS = ARGS + ["--mode", da.TESTS]


def test_tests_mode_writes_only_the_example(env):
    doorway, run, out = env
    run(*TEST_ARGS, "--out", str(out))
    assert "Test sentences" in (out / da.QUESTIONS_FILE).read_text()
    tab = da.load_tab(LANG, CLS, TAB, da.TESTS)
    first = tab.to_draft()[0][0]
    run(*TEST_ARGS, "--answers", str(_fill(out, 1, answer="n", mode=da.TESTS)),
        "--model", MODEL, "--by", BY, "--apply")
    live = _live(doorway).get_all_values()
    header, row = live[0], live[first - 1]
    assert row[header.index(da.EXAMPLE_COLUMN)] == "They did. | They did so."
    # The judgement and its source are the annotator's: left blank, no mark.
    assert all(row[header.index(c)] == "" for c in tab.criteria)
    assert row[header.index(da.SOURCE_COLUMN)] == ""
    log = list(csv.DictReader(io.StringIO(file_door.read(file_door.drafts(LANG))), delimiter="\t"))
    assert [(l["mode"], l["test"], l["answer"]) for l in log] == \
        [(da.TESTS, "They did. | They did so.", "n")] * len(tab.criteria)


def test_tests_mode_refuses_the_example_separator(env):
    _, run, out = env
    run(*TEST_ARGS, "--out", str(out))
    with pytest.raises(SystemExit):
        run(*TEST_ARGS, "--answers", str(_fill(out, 1, mode=da.TESTS, test="One; two.")),
            "--model", MODEL, "--by", BY, "--apply")
    assert file_door.read(file_door.drafts(LANG)) is None


def test_an_answers_file_given_to_tests_mode_is_refused(env):
    _, run, out = env
    run(*ARGS, "--out", str(out))
    with pytest.raises(SystemExit):
        run(*TEST_ARGS, "--answers", str(_fill(out, 1)), "--model", MODEL, "--by", BY)


def test_tests_mode_refuses_a_glossed_language(monkeypatch):
    monkeypatch.setattr(da, "example_style", lambda lang: "glossed")
    with pytest.raises(da.Refused, match="few-shot"):
        da.load_tab(LANG, CLS, TAB, da.TESTS)


# --- the keystone's row: drafted only where the keystone is active ---

def _blank_keystone(tab):
    tab.rows = [list(r) for r in tab.rows]
    rows = [r for r in tab.rows[1:] if tab.is_keystone_row(r)]
    assert rows, "the test needs an element-row tab with a keystone row"
    for c in tab.must_be_blank:
        rows[0][tab.header.index(c)] = ""
    return rows[0]


def test_an_inactive_keystones_row_is_not_drafted(env):
    tab = da.load_tab(LANG, CLS, TAB)
    tab.keystone_active = False
    row = _blank_keystone(tab)
    assert row not in [r for _, r in tab.to_draft()]
    assert "is not drafted" in da.questions_text(tab)


def test_an_active_keystones_row_is_drafted_and_its_na_criteria_checked(env):
    tab = da.load_tab(LANG, CLS, TAB)
    tab.keystone_active, tab.keystone_na = True, (tab.criteria[0],)
    row = _blank_keystone(tab)
    n = next(n for n, r in tab.to_draft() if r is row)
    assert "answered in this tab like any other row" in da.questions_text(tab)
    fp = file_door.fingerprint(da.questions_text(tab))

    def answers(first: str) -> str:
        lines = ["\t".join(da.COLUMNS[da.ANSWERS])]
        for c in tab.criteria:
            a = first if c == tab.criteria[0] else "y"
            lines.append("\t".join([fp, str(n), tab.item(row), c, a, "high", "a reason", "ms."]))
        return "\n".join(lines) + "\n"

    drafts, _, problems = da.read_answers(tab, answers("y"))
    assert not drafts and any("must be 'na' on the keystone" in p for p in problems)
    drafts, _, problems = da.read_answers(tab, answers("na"))
    assert not problems and [d.row for d in drafts] == [n]


# --- what the annotator sees: Claude's confidence as a note and a colour ---

def _apply_one(env, confidence: str = "low"):
    """Draft the first row at ``confidence``; return (tab, its sheet row, the live tab)."""
    doorway, run, out = env
    run(*ARGS, "--out", str(out))
    tab = da.load_tab(LANG, CLS, TAB)
    first = tab.to_draft()[0][0]
    path = _fill(out, 1, answer="n")
    path.write_text(path.read_text().replace("\tmedium\t", f"\t{confidence}\t"))
    said = run(*ARGS, "--answers", str(path), "--model", MODEL, "--by", BY, "--apply")
    assert f"Marked {len(tab.criteria)} drafted cell(s)" in said
    return tab, first, _live(doorway)


def test_a_drafted_cell_shows_its_confidence(env):
    tab, first, ws = _apply_one(env, "low")
    header = ws.get_all_values()[0]
    for c in tab.criteria:
        cell = ws._cell(first - 1, header.index(c))
        assert cell.background == da.DRAFT_COLOURS["low"]
        assert cell.note == f"{CLAUDE_DRAFT_SOURCE_PREFIX}, low confidence: a test reason " \
                            "(Sources: constructed examples)"
    # Source and the identifying cells get neither.
    assert ws._cell(first - 1, header.index(da.SOURCE_COLUMN)).note is None


def test_tests_mode_shows_no_confidence(env):
    doorway, run, out = env
    run(*TEST_ARGS, "--out", str(out))
    tab = da.load_tab(LANG, CLS, TAB, da.TESTS)
    first = tab.to_draft()[0][0]
    run(*TEST_ARGS, "--answers", str(_fill(out, 1, answer="n", mode=da.TESTS)),
        "--model", MODEL, "--by", BY, "--apply")
    ws = _live(doorway)
    header = ws.get_all_values()[0]
    assert all(ws._cell(first - 1, header.index(c)).note is None for c in tab.criteria)
    assert da.logged_drafts(LANG) == {}


def test_the_check_takes_the_marks_away_once_the_annotator_replaces_the_draft(env):
    from coding import validate_coding as vc
    tab, first, ws = _apply_one(env, "high")
    header = ws.get_all_values()[0]
    c = header.index(tab.criteria[0])
    cell = ws._cell(first - 1, c)
    cell.note = "the annotator's own\n\n" + cell.note

    def repaint():
        notes, grid = vc.read_cells(ws.spreadsheet).get(TAB)
        vc._paint(ws, [], notes, da.draft_marks(CLS, TAB, grid, da.logged_drafts(LANG)))

    def marked() -> bool:
        if cell.background == da.DRAFT_COLOURS["high"]:
            assert cell.note.startswith("the annotator's own\n\n" + da.DRAFT_NOTE_MARKERS[0])
            return True
        assert cell.background == vc._WHITE and cell.note == "the annotator's own"
        return False

    repaint()
    assert marked(), "still Claude's draft: the daily repaint keeps both"
    ws.update_cell(first, c + 1, "y")
    repaint()
    assert not marked(), "the annotator changed the answer: the cell is theirs"
    ws.update_cell(first, c + 1, "n")
    repaint()
    assert marked(), "back to Claude's answer, Source still the draft mark"
    ws.update_cell(first, header.index(da.SOURCE_COLUMN) + 1, "my fieldwork")
    repaint()
    assert not marked(), "the Source mark replaced: checked by the annotator"


def test_pink_and_the_checks_note_go_over_a_draft():
    from coding import validate_coding as vc

    class _Ws:
        id = 7
    invalid = vc._invalid("w", 3, "x", "c", "q", "should be 'na'", (2, 3), "unexpected 'q'")
    draft = f"{CLAUDE_DRAFT_SOURCE_PREFIX}, low confidence: why"
    (req,) = vc.note_requests(_Ws, {(2, 3): "mine"}, [invalid], {(2, 3): draft})
    assert req["updateCells"]["rows"][0]["values"][0]["note"] == \
        f"mine\n\n{draft}\n\n{vc.CHECK_NOTE_MARKER}unexpected 'q'"
    # Each part is read back as it was written; None leaves a part alone.
    whole = f"mine\n\n{draft}\n\n{vc.CHECK_NOTE_MARKER}unexpected 'q'"
    assert vc._split_note(whole) == ("mine", draft, f"{vc.CHECK_NOTE_MARKER}unexpected 'q'")
    assert vc.note_requests(_Ws, {(2, 3): whole}, None, {(2, 3): draft}) == []
    (req,) = vc.note_requests(_Ws, {(2, 3): whole}, None, {})
    assert req["updateCells"]["rows"][0]["values"][0]["note"] == \
        f"mine\n\n{vc.CHECK_NOTE_MARKER}unexpected 'q'"


def test_a_tab_with_claude_drafts_is_not_marked_finished(monkeypatch):
    """However full, a tab with a row still Claude's draft is not finished:
    the check must not mark it ready-for-review for the annotator."""
    from coding import validate_coding as vc
    rows = [["Element", "Source"], ["x", f"{CLAUDE_DRAFT_SOURCE_PREFIX} (Jeff Good, 2026-12-31)"]]
    monkeypatch.setattr(vc, "_read_tsv_rows", lambda *a: rows)
    assert not vc.looks_finished([], vc.STATUS_IN_PROGRESS, LANG, CLS, TAB)
    rows[1][1] = "my fieldwork"
    assert vc.looks_finished([], vc.STATUS_IN_PROGRESS, LANG, CLS, TAB)

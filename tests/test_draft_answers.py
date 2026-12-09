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


def _fill(out: Path, rows: int, answer: str = "y") -> Path:
    """Answer the first ``rows`` rows of answers.tsv; leave the rest blank."""
    path = out / da.ANSWERS_FILE
    lines = list(csv.DictReader(io.StringIO(path.read_text()), delimiter="\t"))
    wanted = sorted({int(ln["row"]) for ln in lines})[:rows]
    for ln in lines:
        if int(ln["row"]) in wanted:
            ln.update(answer=answer, confidence="medium", reasons="a test reason",
                      sources="constructed examples")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=da.ANSWER_COLUMNS, delimiter="\t", lineterminator="\n")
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


def test_pair_row_tabs_are_refused():
    with pytest.raises(da.Refused, match="element-row tabs only"):
        da.load_tab(LANG, "coreference", "np_coreference")

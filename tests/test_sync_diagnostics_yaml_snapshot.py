"""Snapshot tests for `python -m coding sync-diagnostics-yaml` (the
diagnostics Sheet push; `--to-sheet` until the TSV copy went, 2026-10-27).

File 8 of 18 migrated to the Drive doorway (#271), and the first that writes to
a *reference* sheet — one nobody annotates, holding the list of classes,
constructions and criteria a language is being coded for.

The YAML is the source of truth and the Sheet is a copy of it, so what has to
hold is that the copy only ever moves toward the YAML:

- the dry run touches nothing;
- a sheet that already agrees is left alone rather than rewritten;
- an apply makes the sheet match the YAML exactly, with no rows left over from
  a longer previous version;
- a YAML with errors in it never reaches the sheet, so a broken edit cannot
  wipe the live copy;
- one unreachable sheet does not stop the other languages;
- the Sheet's tab is protected (a read-only copy since unit 11b), once.

Before migrating, the old code was driven from this same stand-in Drive through
shims, across fifteen scenarios covering both directions of the command.
Output, the sheets' contents and the recorded Drive changes came back
byte-identical afterwards.

Regenerate: `PLANARS_UPDATE_SNAPSHOTS=1 pytest tests/test_sync_diagnostics_yaml_snapshot.py`
"""
from __future__ import annotations

import io
import json
import os
import sys
import textwrap
from contextlib import redirect_stdout
from pathlib import Path
from typing import List

import pytest
import yaml

from coding import drive as drive_module
from coding import drive_doorway
from coding import sync_diagnostics_yaml as sdy
from coding.locked_tabs import PROTECTION_DESCRIPTION, protect
from coding.make_forms import _yaml_to_grid_df
from command_runner import run_command
from fake_drive import FakeDriveDoorway, use_frozen_coded_data

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = ROOT / "tests" / "snapshots" / "coordinator" / "sync_diagnostics_yaml"
UPDATING = os.environ.get("PLANARS_UPDATE_SNAPSHOTS") == "1"

LANG = "stan1293"
DIAG_ID = {
    "arao1248": "1A0r232Wdi3bpBj7ZcIPVcrSi9uQ9z0mc-7TYQfluO-s",
    "stan1293": "1lFgsWrMO5mS4meixITG51T3JcmfW3UcIvfxK_ohyg3Q",
    "synth0001": "1L-J3EWgZRMnqIaaXmlpBAVZt98wgmbdlyI2DhJOHhjQ",
}


@pytest.fixture()
def env(monkeypatch, tmp_path):
    """A stand-in Drive holding the three recorded diagnostics sheets.

    Yields (doorway, run). `run(argv)` plays one command and returns its output.
    """
    doorway = FakeDriveDoorway.from_fixtures()
    use_frozen_coded_data(monkeypatch, tmp_path)
    config = FakeDriveDoorway.drive_config()
    monkeypatch.setattr(drive_module, "_load_drive_config",
                        lambda: json.loads(json.dumps(config)))
    # The recorded Sheets predate their protection (unit 11b); protected here,
    # straight on the stand-in Drive, so each test sees only its content
    # writes. test_an_unprotected_sheet_is_protected_once checks the rest.
    for lang in DIAG_ID:
        protect(doorway.spreadsheet(DIAG_ID[lang]), sheet(doorway, lang))
    # The recorded state also predates the file's Drive copy (2026-12-29):
    # each language's file is put there as an earlier run would have left it,
    # so the tests below see a copy already up to date.
    # test_the_file_is_copied_to_drive_once checks the first upload.
    for lang in DIAG_ID:
        record_file_copy(doorway, config, lang)
    doorway.clear_mutations()
    drive_doorway.set_doorway(doorway)

    def run(argv: List[str]) -> str:
        monkeypatch.setattr(sys, "argv", argv)
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                run_command(sdy, "sync-diagnostics-yaml")
        except SystemExit as exc:
            buf.write(f"[SystemExit: {exc.code}]\n")
        return buf.getvalue()

    try:
        yield doorway, run
    finally:
        drive_doorway.reset_doorway()


def check_snapshot(name: str, actual: str) -> None:
    path = SNAPSHOT_DIR / name
    if UPDATING:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(actual, encoding="utf-8")
        pytest.skip(f"updated snapshot {path.relative_to(ROOT)}")
    assert path.exists(), (
        f"Snapshot missing: {path.relative_to(ROOT)}\n"
        f"Run: PLANARS_UPDATE_SNAPSHOTS=1 pytest {Path(__file__).relative_to(ROOT)}")
    assert actual == path.read_text(encoding="utf-8"), (
        f"Output differs from {path.name}. If intended, regenerate with "
        f"PLANARS_UPDATE_SNAPSHOTS=1 and review the diff.")


def sheet(doorway, lang=LANG):
    return doorway.spreadsheet(DIAG_ID[lang]).sheet1


def yaml_rows(lang=LANG) -> List[List[str]]:
    """What the sheet should say, straight from the language's YAML."""
    path = sdy.CODED_DATA / lang / "lang_setup" / f"diagnostics_{lang}.yaml"
    df = _yaml_to_grid_df(yaml.safe_load(path.read_text(encoding="utf-8")), lang)
    return [list(df.columns)] + [[str(v) for v in row] for _, row in df.iterrows()]


def record_file_copy(doorway, config, lang) -> None:
    """Put the language's file on the stand-in Drive and record it in the ID
    file, as a run of the command would have."""
    import hashlib
    from coding import drive_door, drive_ids
    content = (sdy.CODED_DATA / lang / "lang_setup" / f"diagnostics_{lang}.yaml").read_bytes()
    file_id = doorway.create_file(f"diagnostics_{lang}.yaml", parents=[config[lang]["folder_id"]],
                                  content=content, mimetype="text/plain",
                                  properties=drive_door.lang_file(
                                      drive_door.DIAGNOSTICS_FILE, lang).labels())
    drive_ids.set_diagnostics_file(config, lang, file_id, hashlib.sha256(content).hexdigest())


def make_stale(doorway, lang=LANG) -> None:
    """Make the sheet disagree with the YAML three ways at once."""
    ws = sheet(doorway, lang)
    rows = ws.get_all_values()
    rows[1][0] = "a_class_the_yaml_never_heard_of"    # one class removed, one added
    rows[2][-1] = "not, the, real, criteria"          # one class changed
    ws.clear()
    ws.update(rows[:-1], "A1")                        # and one class missing
    doorway.clear_mutations()


# ---------------------------------------------------------------------------
# What the coordinator sees
# ---------------------------------------------------------------------------

def test_dry_run_transcript(env):
    """Every language, sheets as recorded — the ordinary "nothing to do" run."""
    _, run = env
    check_snapshot("dry_run.txt", run(["sdy"]))


def test_dry_run_against_a_stale_sheet_transcript(env):
    """Names the classes that would be removed, added and changed."""
    doorway, run = env
    make_stale(doorway)
    check_snapshot("dry_run_stale.txt", run(["sdy", "--lang", LANG]))


def test_apply_transcript(env):
    doorway, run = env
    make_stale(doorway)
    check_snapshot("apply_stale.txt",
                   run(["sdy", "--lang", LANG, "--apply"]))


# coded_data_clean_tree is enforced centrally at the python -m coding
# dispatch chokepoint, not inside sdy.main() itself -- see
# coding/preconditions.py and tests/test_preconditions.py, which cover this
# command's precise gating (including its extensions exception) directly
# against the real operations.yaml record.

# ---------------------------------------------------------------------------
# The dry run is a dry run
# ---------------------------------------------------------------------------

def test_dry_run_touches_nothing(env):
    doorway, run = env
    make_stale(doorway)
    before = sheet(doorway).get_all_values()
    out = run(["sdy", "--lang", LANG])

    assert doorway.mutations == []
    assert sheet(doorway).get_all_values() == before
    # And it ends with the exact line to copy — flags included, so nobody has
    # to reassemble the invocation they just made.
    assert ("  → run: python -m coding sync-diagnostics-yaml "
            f"--lang {LANG} --apply") in out


@pytest.mark.parametrize("argv, expected", [
    (["sdy"],
     "python -m coding sync-diagnostics-yaml --apply"),
    (["sdy", "--lang", LANG],
     f"python -m coding sync-diagnostics-yaml --lang {LANG} --apply"),
])
def test_the_next_step_is_the_same_run_with_apply(env, argv, expected):
    doorway, run = env
    make_stale(doorway)
    assert f"  → run: {expected}\n" in run(argv)


def test_a_dry_run_with_nothing_to_do_offers_no_next_step(env):
    """A `→ run:` line that changes nothing would be an instruction to churn."""
    _, run = env
    out = run(["sdy", "--lang", LANG])
    assert "→ run:" not in out


# ---------------------------------------------------------------------------
# What the sheet ends up saying
# ---------------------------------------------------------------------------

def test_apply_makes_the_sheet_match_the_yaml(env):
    doorway, run = env
    make_stale(doorway)
    run(["sdy", "--lang", LANG, "--apply"])
    assert sheet(doorway).get_all_values() == yaml_rows()


def test_a_shrunk_yaml_leaves_no_rows_behind(env):
    """It clears before writing. Otherwise a retired class would live on."""
    doorway, run = env
    ws = sheet(doorway)
    ws.update([["a_retired_class", LANG, "general", "V-combines"]],
              f"A{len(ws.get_all_values()) + 1}")

    run(["sdy", "--lang", LANG, "--apply"])
    assert sheet(doorway).get_all_values() == yaml_rows()


def test_a_sheet_that_already_agrees_is_not_rewritten(env):
    """No churn, and no revision in the Sheet's history saying nothing changed."""
    doorway, run = env
    out = run(["sdy", "--lang", LANG, "--apply"])
    assert "already up to date" in out
    assert doorway.mutations == []


def test_a_second_apply_is_a_no_op(env):
    doorway, run = env
    make_stale(doorway)
    run(["sdy", "--lang", LANG, "--apply"])
    doorway.clear_mutations()

    out = run(["sdy", "--lang", LANG, "--apply"])
    assert "already up to date" in out
    assert doorway.mutations == []


def _row_index(rows, class_name, construction):
    """Where a (class, construction) row sits, found by content: rows are in
    the YAML's order, which changes as classes are added."""
    return next(i for i, r in enumerate(rows)
                if r[:3] == [class_name, LANG, construction])


def test_a_change_to_a_second_row_of_a_class_names_the_construction(env):
    """`segmental` and `phrasal_accent` have one row per construction here.

    Until 2026-08-02 the report compared each class's *first* row only, so an
    edit to the second row was uploaded with nothing named at all. See the
    progress doc, finding 5.
    """
    doorway, run = env
    ws = sheet(doorway)
    rows = ws.get_all_values()
    general = _row_index(rows, "phrasal_accent", "general")
    assert rows[general - 1][:3] == ["phrasal_accent", LANG, "prescreening"]
    rows[general][-1] = "joint_accent{never}"
    ws.clear()
    ws.update(rows, "A1")

    out = run(["sdy", "--lang", LANG, "--apply"])
    assert "~ changed: phrasal_accent / general" in out
    assert "prescreening" not in out                  # the untouched row stays quiet
    assert sheet(doorway).get_all_values() == yaml_rows()


def test_a_whole_row_removed_from_a_two_row_class_is_named(env):
    """The class name survives in the other row, so this used to print nothing."""
    doorway, run = env
    ws = sheet(doorway)
    rows = ws.get_all_values()
    general = _row_index(rows, "phrasal_accent", "general")
    ws.clear()
    ws.update(rows[:general] + rows[general + 1:], "A1")   # drop phrasal_accent / general

    out = run(["sdy", "--lang", LANG])
    assert "+ added:   phrasal_accent / general" in out


def test_a_one_row_class_is_still_reported_by_class_alone(env):
    """Naming its construction list would be noise, not information."""
    doorway, run = env
    ws = sheet(doorway)
    rows = ws.get_all_values()
    assert rows[1][:3] == ["ciscategorial", LANG, "general"]
    rows[1][-1] = "V-combines"
    ws.clear()
    ws.update(rows, "A1")

    out = run(["sdy", "--lang", LANG])
    assert "~ changed: ciscategorial\n" in out


def test_a_sheet_missing_the_constructions_column_still_gets_a_report(env):
    """A mangled header must not turn the preview into an exception."""
    doorway, run = env
    ws = sheet(doorway)
    rows = [row[:2] + row[3:] for row in ws.get_all_values()]
    ws.clear()
    ws.update(rows, "A1")

    out = run(["sdy", "--lang", LANG])
    assert "~ changed: ciscategorial" in out
    assert "Would update → diagnostics Sheet" in out


# ---------------------------------------------------------------------------
# Refusals — a live sheet is never overwritten from a YAML that is not sound
# ---------------------------------------------------------------------------

def test_a_yaml_with_errors_never_reaches_the_sheet(env, monkeypatch, tmp_path):
    doorway, run = env
    lang_setup = tmp_path / LANG / "lang_setup"
    lang_setup.mkdir(parents=True)
    (lang_setup / f"diagnostics_{LANG}.yaml").write_text(textwrap.dedent("""\
        language: some_other_language
        classes:
          ciscategorial:
            constructions: [general]
            criteria:
              V-combines: [y, n]
        """), encoding="utf-8")
    monkeypatch.setattr(sdy, "CODED_DATA", tmp_path)
    before = sheet(doorway).get_all_values()

    out = run(["sdy", "--lang", LANG, "--apply"])
    assert "ERROR" in out
    assert "fix errors above before uploading" in out
    assert doorway.mutations == []
    assert sheet(doorway).get_all_values() == before
    # issue #283: a blocking validation error used to leave the command
    # exiting 0 -- silent in the daily automation. Now it exits non-zero so
    # a workflow step can turn it into a diagnostics-yaml-error issue.
    assert "[SystemExit: 1]" in out


def test_a_language_with_no_yaml_is_skipped(env, monkeypatch, tmp_path):
    doorway, run = env
    monkeypatch.setattr(sdy, "CODED_DATA", tmp_path)
    out = run(["sdy", "--lang", LANG, "--apply"])
    assert "No YAML found" in out
    assert doorway.mutations == []


def test_a_language_with_no_sheet_recorded_is_skipped_not_created(env):
    """It only updates; making the sheet is generate-sheets' job. The
    language has a sound YAML, so the skip is the ID file's."""
    doorway, run = env
    lang_setup = sdy.CODED_DATA / "nyan1308" / "lang_setup"
    lang_setup.mkdir(parents=True)
    (lang_setup / "diagnostics_nyan1308.yaml").write_text(textwrap.dedent("""\
        language: nyan1308
        classes:
          ciscategorial:
            constructions: [general]
            criteria:
              V-combines: [y, n]
        """), encoding="utf-8")
    out = run(["sdy", "--lang", "nyan1308", "--apply"])
    assert "No diagnostics_spreadsheet_id in the ID file" in out
    assert doorway.mutations == []


def test_one_unreachable_sheet_does_not_stop_the_others(env):
    doorway, run = env
    make_stale(doorway, "synth0001")
    make_stale(doorway, "arao1248")
    del doorway._spreadsheets[DIAG_ID[LANG]]

    out = run(["sdy", "--apply"])
    assert f"[{LANG}] Could not read Sheet" in out
    assert sheet(doorway, "synth0001").get_all_values() == yaml_rows("synth0001")
    # arao1248 also updates: its own non-blocking error (missing proform
    # class, issue #279) must not withhold the update (the _sync_to_sheet
    # blocking-filter fix, issue #283), on top of the intended skip for
    # LANG's unreachable sheet.
    assert "Done: 2 language(s) updated" in out


# ---------------------------------------------------------------------------
# The file's Drive copy, for the notebooks (2026-12-29)
# ---------------------------------------------------------------------------

def _copies(doorway, lang=LANG):
    from coding import drive_door
    return [f for f in doorway._files.values()
            if f.properties.get("planars_kind") == drive_door.DIAGNOSTICS_FILE
            and f.properties.get("planars_lang") == lang]


def test_the_file_is_copied_to_drive_once(env, monkeypatch):
    """The first run puts the file, byte for byte, in the language's folder
    through the doorway and records it; the next run changes nothing."""
    doorway, run = env
    for f in _copies(doorway):
        del doorway._files[f.id]
    saved = {}
    blank = FakeDriveDoorway.drive_config()
    for lang in DIAG_ID:
        if lang != LANG:
            record_file_copy(doorway, blank, lang)
    monkeypatch.setattr(drive_module, "_load_drive_config",
                        lambda: json.loads(json.dumps(saved.get("config", blank))))
    monkeypatch.setattr(drive_module, "_save_drive_config",
                        lambda c: saved.__setitem__("config", json.loads(json.dumps(c))))
    doorway.clear_mutations()

    dry = run(["sdy", "--lang", LANG])
    assert f"[{LANG}] Would create → diagnostics file on Drive" in dry
    assert doorway.mutations == [] and not _copies(doorway)

    out = run(["sdy", "--lang", LANG, "--apply"])
    assert f"[{LANG}] Created → diagnostics file on Drive" in out
    (copy,) = _copies(doorway)
    path = sdy.CODED_DATA / LANG / "lang_setup" / f"diagnostics_{LANG}.yaml"
    assert copy.content == path.read_bytes()
    assert copy.name == f"diagnostics_{LANG}.yaml"
    assert saved["config"][LANG]["diagnostics_file"]["id"] == copy.id

    doorway.clear_mutations()
    again = run(["sdy", "--lang", LANG, "--apply"])
    assert "Drive copy of the file already up to date" in again
    assert doorway.mutations == []


def test_a_changed_file_updates_its_copy(env):
    """An edit to the YAML replaces the copy's content in place (same file)."""
    doorway, run = env
    (before,) = _copies(doorway)
    path = sdy.CODED_DATA / LANG / "lang_setup" / f"diagnostics_{LANG}.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
    out = run(["sdy", "--lang", LANG, "--apply"])
    assert f"[{LANG}] Updated → diagnostics file on Drive" in out
    (after,) = _copies(doorway)
    assert after.id == before.id
    assert after.content.endswith(b"# edited\n")


def test_an_unprotected_sheet_is_protected_once(env):
    """A Sheet made before unit 11b is protected by the next push, even when
    its content is already current, and only once."""
    doorway, run = env
    ss = doorway.spreadsheet(DIAG_ID[LANG])
    ws = ss.sheet1
    ss._protected_ranges.clear()      # as recorded, before unit 11b

    out = run(["sdy", "--lang", LANG, "--apply"])
    assert f"[{LANG}] Protected the diagnostics Sheet" in out
    assert any(p.get("description") == PROTECTION_DESCRIPTION
               for p in ss.list_protected_ranges(ws.id))
    doorway.clear_mutations()
    run(["sdy", "--lang", LANG, "--apply"])
    assert doorway.mutations == []

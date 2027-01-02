"""The real import-sheets, through the local-file door, for tests that change
a class sheet's rows on the offline Drive stand-in.

Why it exists: every command that changes a tab's rows on Drive must leave
the local copy (``coded_data/{lang}/{class}/{construction}.tsv``) so that
the next import goes through the door. The door refuses an import that
loses an answered row without a reason (``file_door`` rule 4), so a command
that renames or drops rows on Drive and not locally leaves the daily import
refused. Tests that stood in for the import by writing the local file
directly, past the door, missed two such bugs (restructure-sheets' renames
and ``--confirm-drop``, fixed 2027-01-02). A test that changes rows ends
with ``import_through_the_door``.

It runs against whatever Drive stand-in and local folder the test has set
up (``drive_doorway.set_doorway``, ``point_coded_data_at``), with the test's
ID file (``config``); its error reports go under ``tmp_root``.
"""
from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest

from command_runner import run_command

REFUSED = "The local-file door refused a write."


def import_through_the_door(lang: str, *, config: dict, tmp_root: Path) -> str:
    """Run ``import-sheets --lang LANG --apply --ignore-status`` (as the daily
    refresh does) and return its output.

    Fails the test when the door refuses any write. Other problems (a tab
    with invalid values) are the annotation's, not the door's, and are left
    to the caller to look at in the output."""
    from coding import drive as drive_module
    from coding import import_sheets as is_

    tmp = tmp_root
    buf = io.StringIO()
    # Undone when the import ends, so the test can run those commands next.
    with pytest.MonkeyPatch.context() as mp:
        # import-sheets runs these first; each has its own tests.
        for name in ("coding.sync_params", "coding.update_sheets", "coding.restructure_sheets"):
            mp.setitem(sys.modules, name, SimpleNamespace(main=lambda: None))
        mp.setattr(is_, "ROOT", tmp)
        mp.setattr(is_, "ERROR_DIR", tmp / "import_errors")
        mp.setattr(is_, "_notify_collaborator_check", lambda *a: None)
        mp.setattr(is_, "_load_drive_config", lambda: config)
        mp.setattr(drive_module, "_load_drive_config", lambda: config)
        mp.setattr(sys, "argv", ["import-sheets", "--lang", lang, "--apply", "--ignore-status"])
        try:
            with redirect_stdout(buf):
                run_command(is_, "import-sheets")
        except SystemExit as exc:
            buf.write(f"[SystemExit: {exc.code}]\n")
        except Exception as exc:                   # the door's refusal, among others
            raise AssertionError(f"import-sheets failed: {exc}\n{buf.getvalue()}") from exc
    out = buf.getvalue()
    assert REFUSED not in out, out
    return out

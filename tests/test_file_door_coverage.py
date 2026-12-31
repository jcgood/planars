"""Every file write in coding/ and chapters/ goes through the local-file
door, or is listed.

The local twin of tests/test_doorway_coverage.py (Phase 10 unit 6a; design
docs/ownership-design.md § 4.1). It reads every module under coding/ and
chapters/ (which builds the manuscripts in planars-data) except the door
itself and finds each call that writes, moves or deletes a file
(write_text, to_csv to a path, open for writing, json/yaml dump to a file,
shutil copy/move/rmtree, unlink, rename, rmdir). Each one must be in
``NOT_THROUGH_THE_DOOR`` with the reason it is not the door's: a file outside
planars-data, or test data (since unit 6b the state files and the ID file go
through the door too). A new write anywhere else fails here, so it goes
through the door instead; a listed write that no longer exists fails too,
so the list can't go stale.

A site is (module, enclosing function, what is called), not a line number,
so an unrelated edit doesn't break this test.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
CODING = ROOT / "coding"
CHAPTERS = ROOT / "chapters"

Site = Tuple[str, str, str]   # (module, enclosing function, call)

_METHODS = {"write_text", "write_bytes", "unlink", "rename", "replace", "rmdir", "touch"}
_SHUTIL = {"copy", "copy2", "copyfile", "copytree", "move", "rmtree"}
_OS = {"remove", "rename", "replace", "unlink", "rmdir"}

# The writes that are not planars-data's at all, and its test data.
NOT_THROUGH_THE_DOOR: Dict[Site, str] = {
    # Test data: capture-drive-state is its one writer (ownership-design § 4.4).
    ("capture_drive_state.py", "main", "shutil.copytree"): "test data under .test_fixtures/",
    ("capture_drive_state.py", "main", "shutil.rmtree"): "test data under .test_fixtures/",
    ("capture_drive_state.py", "main", "unlink"): "test data under .test_fixtures/",
    ("capture_drive_state.py", "main", "write_text"): "test data under .test_fixtures/",
    # Not planars-data at all.
    ("sync_planar.py", "sync_planars", "write_text"):
        "not in planars-data: PLANAR_CHANGES_PATH in /tmp, for the daily refresh's issue",
    ("daily_refresh.py", "sync_planar", "unlink"): "not in planars-data: PLANAR_CHANGES_PATH",
    ("import_sheets.py", "_write_error_report", "write_text"):
        "not in planars-data: import_errors/ at the repo root",
    ("daily_refresh.py", "summary", "open"): "not in planars-data: the Actions run's summary page",
    ("laminar_analysis.py", "plan", "open"):
        "not in planars-data: the Actions run's GITHUB_OUTPUT (the list of datasets to run)",
    ("glottolog.py", "_save_cache", "open"): "not in planars-data: glottolog_cache.json",
    ("glottolog.py", "_save_cache", "json.dump"): "not in planars-data: glottolog_cache.json",
    ("glottolog.py", "_update_languages_yaml", "open"):
        "not in planars-data: schemas/languages.yaml (logged in schemas/changes.tsv by "
        "source_log.log_tool_edit)",
    ("source_log.py", "append_project_lines", "open"):
        "not in planars-data: schemas/changes.tsv, the schemas' change log (git keeps its "
        "history; staged with the edit it logs)",
    ("source_log.py", "archive_schema", "open"):
        "not in planars-data: schemas/archive/, the schema files' previous versions (staged "
        "with the line that names them)",
    ("source_log.py", "files_at", "open"):
        "not in planars-data: a rebuilt past state, written where the caller asks",
    ("source_log.py", "files_at", "write_bytes"):
        "not in planars-data: a rebuilt past state, written where the caller asks",
    ("change_effects.py", "_copy", "open"): "not in planars-data: a temporary copy of the project",
    ("change_effects.py", "_copy", "shutil.copy2"):
        "not in planars-data: a temporary copy of the project",
    ("change_effects.py", "_copy", "shutil.copytree"):
        "not in planars-data: a temporary copy of the project",
    ("change_effects.py", "_copy", "unlink"):
        "not in planars-data: a temporary copy of the project",
    ("change_effects.py", "_code_at", "shutil.rmtree"):
        "not in planars-data: a temporary copy of the project",
    ("sync_span_rule_hashes.py", "_apply_hashes", "write_text"):
        "not in planars-data: schemas/diagnostic_classes_status.yaml",
    ("type_lattice.py", "main", "write_text"):
        "not in planars-data: docs/type-lattice.md and docs/diagnostics-type-hierarchy.tex, "
        "regenerated from the schema and code",
    ("type_lattice.py", "build_pdf", "write_text"):
        "not in planars-data: the hierarchy's source, in a temporary build folder",
    ("type_lattice.py", "build_pdf", "shutil.copyfile"):
        "not in planars-data: docs/diagnostics-type-hierarchy.pdf, built from its source",
    ("issues.py", "_run", "unlink"): "not in planars-data: a temporary issue-body file",
    ("decisions.py", "record", "open"):
        "not in planars-data: schemas/decisions.tsv, the framework's decision log (git keeps "
        "its history; record-decision commits and pushes it)",
    ("issues.py", "main", "write_text"): "not in planars-data: CLAUDE.md's Labels table",
    ("sync_overleaf.py", "_push", "unlink"):
        "not in planars-data: sync-overleaf's temporary clone of the Overleaf project",
    ("sync_overleaf.py", "_push", "write_bytes"):
        "not in planars-data: sync-overleaf's temporary clone of the Overleaf project",
    ("draft_answers.py", "write_questions", "write_text"):
        "not in planars-data: the questions and answers files for Claude (--out, refused "
        "inside either repository)",
    ("validation_report.py", "main", "write_text"):
        "not in planars-data: the issue body file the workflow asked for (--out)",
    # export-release stages the release in a temporary folder and copies it
    # to --out, which out_problems refuses inside planars-data or this repo.
    ("export_release.py", "build", "write_text"):
        "not in planars-data: the release, staged in a temporary folder",
    ("export_release.py", "build", "unlink"):
        "not in planars-data: files left out of the staged release",
    ("export_release.py", "build", "rmdir"):
        "not in planars-data: empty folders in the staged release",
    ("export_release.py", "build", "shutil.copytree"):
        "not in planars-data: the staged release copied to --out (refused inside planars-data)",
    # stage-zenodo likewise, its records staged in a temporary folder.
    ("stage_zenodo.py", "build", "write_text"):
        "not in planars-data: a record's metadata or the README, staged in a temporary folder",
    ("stage_zenodo.py", "build", "shutil.copy2"):
        "not in planars-data: the report's committed files, copied into a temporary folder",
    ("stage_zenodo.py", "build", "shutil.copytree"):
        "not in planars-data: the staged records copied to --out (refused inside planars-data)",
}


def _call_name(node: ast.Call) -> str:
    """What a call writes with, or "" if it is not a write."""
    f = node.func
    if isinstance(f, ast.Name) and f.id == "open":
        mode = node.args[1] if len(node.args) > 1 else next(
            (k.value for k in node.keywords if k.arg == "mode"), None)
        if isinstance(mode, ast.Constant) and any(c in str(mode.value) for c in "wax"):
            return "open"
        return ""
    if not isinstance(f, ast.Attribute):
        return ""
    if f.attr == "open":      # path.open("w")
        mode = node.args[0] if node.args else next(
            (k.value for k in node.keywords if k.arg == "mode"), None)
        if isinstance(mode, ast.Constant) and any(c in str(mode.value) for c in "wax"):
            return "open"
        return ""
    base = f.value.id if isinstance(f.value, ast.Name) else ""
    if base == "shutil" and f.attr in _SHUTIL:
        return f"shutil.{f.attr}"
    if base == "os" and f.attr in _OS:
        return f"os.{f.attr}"
    if f.attr in ("dump",) and base in ("json", "yaml", "_yaml") and len(node.args) > 1:
        return f"{base}.dump"
    if f.attr == "to_csv" and (node.args or any(k.arg == "path_or_buf" for k in node.keywords)):
        return "to_csv"
    if f.attr in _METHODS:
        # str.replace takes two arguments, dataclasses.replace and a table's
        # rename keywords; a path's replace or rename takes exactly one, the
        # target.
        if f.attr in ("replace", "rename") and (len(node.args) != 1 or base == "dataclasses"):
            return ""
        return f.attr
    return ""


def _write_sites() -> Set[Site]:
    sites: Set[Site] = set()
    # chapters/ builds the manuscripts in planars-data's .papers/; its
    # modules are named with their folder ("chapters/build.py").
    modules = [(p, p.name) for p in sorted(CODING.glob("*.py"))]
    modules += [(p, f"chapters/{p.name}") for p in sorted(CHAPTERS.glob("*.py"))]
    for path, module in modules:
        if path.name == "file_door.py" and path.parent == CODING:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))

        def visit(node, func: str) -> None:
            for child in ast.iter_child_nodes(node):
                name = func
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    name = child.name
                if isinstance(child, ast.Call):
                    call = _call_name(child)
                    if call:
                        sites.add((module, func, call))
                visit(child, name)

        visit(tree, "<module>")
    return sites


def test_every_write_goes_through_the_door_or_is_listed():
    found = _write_sites()
    unlisted = sorted(found - set(NOT_THROUGH_THE_DOOR))
    assert not unlisted, (
        "These write files without going through the local-file door "
        "(coding/file_door.py). Write through the door, or, for a file outside "
        "planars-data, list it in NOT_THROUGH_THE_DOOR with the reason:\n  "
        + "\n  ".join(map(str, unlisted)))


def test_the_list_has_no_write_that_is_gone():
    stale = sorted(set(NOT_THROUGH_THE_DOOR) - _write_sites())
    assert not stale, ("NOT_THROUGH_THE_DOOR lists writes that no longer exist; "
                       "delete them:\n  " + "\n  ".join(map(str, stale)))

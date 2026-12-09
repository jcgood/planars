"""The local-file door: every write to a language's files is checked, the
previous version kept, and the change logged.

Phase 10 unit 6a (issue #271); design: docs/ownership-design.md § 4-5. The
twin of the Drive door (coding/drive_door.py), for the files in planars-data
(``coded_data/``). Commands name a file by what it is, never by its path:
``write(annotation(lang, class, construction), text, why=...)``. The door
builds the path, from one function per kind (``KINDS``); a kind not in the
table can't be named.

**What it does for every write, so no command has to remember:**

- writes only if the content differs (``write`` returns False otherwise);
- copies the previous version first to
  ``{lang}/archive/{folder}/{name}_{stamp}{ext}`` (``folder`` is the class,
  or ``lang_setup``; ``stamp`` is UTC, ``ARCHIVE_STAMP_FORMAT``, the one
  archive date format), never over an earlier copy;
- appends one line to the language's change log, ``{lang}/changes.tsv``
  (``CHANGE_LOG_COLUMNS``): when, which file, what changed (worked out by the
  door), which command, why (the caller's reason), where the previous
  version went, and, for a file read from a Drive file people type in, who
  edited that Drive file since the file's previous line (*edited by*, from
  the caller's ``revisions``; unit 16c, plain-record-design § 3.3; empty on
  lines written before 2026-10-31), and the file's fingerprint as the line
  leaves it (unit 18: ``source_log.files_at`` checks a rebuilt past state
  against it; empty on lines written before 2026-11-01). A log whose header is not
  ``CHANGE_LOG_COLUMNS`` is refused rather than given lines of another shape;
- when the command ends, however it ends, commits and pushes exactly the
  files it wrote (with their archive copies and change-log lines), with a
  message made from the change-log lines (``finish``, called by
  ``drive_door.running``). Nothing else in planars-data is staged. Skipped
  when the folder the door writes to is a test's temporary one with no git;
  refused when it is the real ``coded_data/`` and that is not a clone (a
  workflow that copied planars-data in would otherwise lose every write,
  as generate-reports.yml and sheet-validation.yml did until 2026-11-04,
  their Drive writes never in the provenance log). This is the only
  place the tooling commits to planars-data (the daily refresh's own commit
  steps went in unit 6b).

Besides ``write``, a command can ``remove`` a file (its last version is
archived and the removal logged) or ``move_class`` a class's annotation TSVs
to a new class name (a class rename: written under the new name, removed from
the old, both logged). In tests, ``tests/conftest.py`` points the door at the
test's own temporary folder.

**Checks, before anything is written** (a write that breaks one is refused:
``DoorViolation``, and nothing is written):

1. a command is running (``drive_door.running`` tells both doors), and its
   ``operations.yaml`` record says this invocation writes local files
   (``writes_locally``, gated like ``writes_to_drive``): a dry run writes
   nothing;
2. a source (``SOURCES``: the planar, the diagnostics YAML) is written only
   by a command whose record lists it under ``edits_sources``, or by code
   with no record (a migration, which passes ``may_write`` to ``running``),
   and only with what kind of change it is (``changes=``: each change class
   and layer, ``CHANGE_CLASSES``, ``LAYERS``); a source is never removed;
3. an annotation TSV has the columns its tab should have
   (``sheet_spec.construction_columns``; parked ``_split_``/``_merged_``
   columns allowed). Only mismatches the previous version did not already
   have are reported: older drift has its own issues (the Drive door's
   rule 6 works the same way). A class or construction the diagnostics file
   doesn't list is not checked here (that is the ``stale-class-sheets`` issue);
4. an annotation TSV loses no answered row (a row with any criterion,
   Source or Comments cell filled, matched by the schema's row key) unless
   the caller says why with ``drops=`` (the Drive door's ``replacing``).
   ``remove`` drops a whole file on purpose: it needs only its reason.

**Source lines** (unit 17; docs/change-log-design.md): a write to a source
logs one line per change class, with ``change``, ``layer`` and, on the
last, the file's ``fingerprint`` (``SOURCE_COLUMNS``). When the command
ends, ``finish`` measures what the run did to every language's answers and
spans (``change_effects.measure``, comparing the files as the run found
them with how it leaves them) and writes ``answers broken`` and ``spans
moved`` on those lines; a measurement that fails is written ``unknown``. A
source edited by hand is logged with ``log_hand_edit`` (``log-change``):
the version it replaced is archived and its lines written with effects
already measured. Which files are sources, and the rule that each matches
its last line, are ``coding/source_log.py``'s.

**Records** (unit 16; docs/plain-record-design.md): copies, in
``{lang}/records/``, of what people write in Google that no other file
holds: each tab's status (``tab_status``, by import-sheets), an
unreviewed proposal sheet (``proposal_sheet_copy``, by proposal-sheets),
the notes Doc's text (``notes_text``, by check-notes) and the Drive comment
threads on the language's files (``drive_comments``, by check-comments).
Archived and logged like the data files. Only the command that writes a
record reads it (check-notes and check-comments, to tell what is new).
Beside them, the log of answers Claude drafted into the sheets
(``drafts``, by draft-answers; #338), which no Google file holds either.

**Decisions** (unit 16e; plain-record-design § 4): the language's decision
log, ``{lang}/decisions.tsv`` (``decisions``), beside its change log; its
lines are written by ``coding/decisions.py`` (record-decision,
accept-proposal) and read by the rule that a closed ``diagnostics`` or
``linguistics`` issue has one. The framework's log is in the planars
repository, not here.

**The tooling's own files** (unit 6b; ``STATE_KINDS``): the state files in
``.state/`` (the provenance log, regen snapshots, the restructure journal,
check-notes' and check-comments' state, sync-planar's renumbering record,
laminar-charts' record of what it drew, sync-overleaf's last sync) and the ID file,
``drive_config.json``. Where each lives is ``coding/state_files.py``'s. They
are written with ``write_state``, ``append_state`` (the provenance log) and
``remove_state``, which check rule 1 (a dry run writes none, except the
Drive door's own records, ``DRIVE_RECORDS``, which log the Drive writes it
let through), write only what differs and commit with the rest. They are
not research data, so they get no archive copy or change-log line: git
keeps their history.

**The chapters** (``PAPER_KINDS``; docs/chapter-generation-plan.md
Phase 3): files under ``.papers/`` (``state_files.PAPERS_DIR``, one
folder per volume, so a path is ``<volume>/<path in it>``), written
by build-chapters with ``write_paper`` and ``remove_paper``. Two kinds: a
*built* file (fragments, values, outlines), rewritten by every build, and
a *stub* (a prose slot, ``volume.yaml``, or any file a writer adds), made
once for a person to write in. The door refuses to write over or remove an
existing stub unless the caller names exactly the content it replaces
(``replaces=``: sync-overleaf carrying an edit made in Overleaf on top of
it), so what someone wrote is never lost. Like the state files: rule 1 checked,
only what differs written, committed with the rest, no archive copy or
change-log line.

**The analysis bundles** (``BundleFile``; docs/laminar-analysis-plan.md
Phase 4d): each dataset's bundle from the weekly analysis, under
``.bundles/{lang}/{dataset}/`` (``state_files.BUNDLES_DIR``), written by
laminar-analysis with ``write_bundle`` and ``remove_bundle``. Derived and
recomputable, so like the state files: rule 1 checked, only what differs
written, committed with the rest (the commit message names the bundle, not
each file), no archive copy or change-log line.

**Enforced** (unit 6c, 2026-10-22): the door watched live writes first
(design § 4.1, the Drive door's § 4 rule), letting a broken rule through and
filing a ``door-violation`` issue, until its first real data-file write went
through cleanly (the 2026-10-22 refresh); every kind is now refused in live
runs as in tests. ``tests/test_file_door_coverage.py`` fails if code under
``coding/`` writes a file any other way, apart from the listed writes outside
planars-data.

**Overwrites** (design § 5.3): a change-log line written inside the daily
refresh says so in its ``by`` column (``import-sheets (daily refresh)``), so
``overwrites(since)`` can answer from the log alone whether the refresh
replaced a file whose last change was made by someone running a different
command (a migration, restructure-sheets): the daily refresh's
``data-overwrite`` issue, which also names who edited the sheet the refresh
read. The same issue lists files ``unlisted_edits`` finds edited by
someone not in people.yaml. A hand edit to an annotation file leaves no
line; a hand edit to a source is caught by the check that it is logged
(``source_log.unlogged``).

Not here: test data under ``.test_fixtures/`` (``capture-drive-state`` is
its one writer).
"""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import io
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, FrozenSet, Iterator, List, Optional, Sequence, Tuple, Union

from planars.layout import ARCHIVE_FOLDER, RECORDS_FOLDER, SETUP_FOLDER

from . import state_files

ROOT = Path(__file__).resolve().parent.parent
CODED_DATA = ROOT / "coded_data"

# The command whose runs hold the others in the daily refresh, and how a
# change-log line written inside one says so.
REFRESH_COMMAND = "daily-refresh"
IN_REFRESH = " (daily refresh)"

# The datestamp in an archived file's name (planar_stan1293_20260209_101500.tsv),
# always UTC. One statement for every archive (hidden-facts M-misc).
ARCHIVE_STAMP_FORMAT = "%Y%m%d_%H%M%S"

# ---------------------------------------------------------------------------
# Kinds: what a file is, and where it lives
# ---------------------------------------------------------------------------

ANNOTATION = "annotation"
PLANAR = "planar"
DIAGNOSTICS_YAML = "diagnostics_yaml"
PROPOSAL_BASE = "proposal_base"
TAB_STATUS = "tab_status"
PROPOSAL_SHEET_COPY = "proposal_sheet_copy"
NOTES_TEXT = "notes_text"
DRIVE_COMMENTS = "drive_comments"
DECISIONS = "decisions"
DRAFTS = "drafts"

# A language folder's layout is planars.layout's (SETUP_FOLDER,
# ARCHIVE_FOLDER, RECORDS_FOLDER): the records folder holds copies of what
# people write in Google that the record needs and no other file holds
# (Phase 10 unit 16, docs/plain-record-design.md § 3). Google stays where
# they are typed; these are never edited, and read back only by the command
# that writes each, to tell what is new.

# Every kind a command can write, the parts that name one, its file name
# within its folder, and the folder (the class for an annotation TSV;
# otherwise ``folder``, by default ``lang_setup``). Archive copies and the
# change log are written by the door itself and are not kinds a command names.
KINDS: Dict[str, Dict[str, object]] = {
    ANNOTATION:       {"parts": ("class_name", "construction"),
                       "name": lambda f: f"{f.construction}.tsv",
                       "what": "a construction's annotations, imported from its sheet"},
    PLANAR:           {"parts": (), "name": lambda f: f"planar_{f.lang_id}.tsv",
                       "what": "the planar file"},
    DIAGNOSTICS_YAML: {"parts": (), "name": lambda f: f"diagnostics_{f.lang_id}.yaml",
                       "what": "the diagnostics file"},
    # (A diagnostics_tsv kind, the TSV copy of the YAML, was here until it
    # was deleted 2026-10-27, unit 11b: migrations/delete_diagnostics_tsv.py.)
    # What the proposal sheet was last filled with (unit 11a; ownership-design
    # § 3.4): an annotator's proposal is the sheet's difference from it.
    PROPOSAL_BASE:    {"parts": (), "name": lambda f: f"proposal_base_{f.lang_id}.json",
                       "what": "what the proposal sheet was last filled with"},
    # Each class sheet's Status tab, as the annotator and tooling left it:
    # every tab's status and who marked it ready (import-sheets).
    TAB_STATUS:       {"parts": (), "name": lambda f: "tab_status.tsv",
                       "folder": RECORDS_FOLDER,
                       "what": "each tab's status, from the class sheets' Status tabs"},
    # The proposal sheet as the annotator left it, while it holds a
    # proposal nobody has reviewed yet (proposal-sheets).
    PROPOSAL_SHEET_COPY: {"parts": (), "name": lambda f: "proposal_sheet.json",
                          "folder": RECORDS_FOLDER,
                          "what": "the proposal sheet while it holds an unreviewed proposal"},
    # The annotator's words in the language's notes Doc, acknowledgment
    # lines left out (check-notes).
    NOTES_TEXT:       {"parts": (), "name": lambda f: "notes.txt",
                       "folder": RECORDS_FOLDER,
                       "what": "the annotator's notes Doc, as text"},
    # Every comment and reply on the language's class sheets, proposal sheet
    # and notes Doc (check-comments).
    DRIVE_COMMENTS:   {"parts": (), "name": lambda f: "drive_comments.tsv",
                       "folder": RECORDS_FOLDER,
                       "what": "the comment threads on the language's Drive files"},
    # The language's decision log (unit 16e, plain-record-design § 4): at
    # the language's top level, beside its change log (folder ""), written
    # by record-decision and accept-proposal (coding/decisions.py).
    DECISIONS:        {"parts": (), "name": lambda f: "decisions.tsv", "folder": "",
                       "what": "the language's decision log"},
    # Every answer Claude drafted into a class sheet, with who asked, the
    # model, its reasons and confidence (draft-answers, #338).
    DRAFTS:           {"parts": (), "name": lambda f: "drafts.tsv",
                       "folder": RECORDS_FOLDER,
                       "what": "the log of answers Claude drafted"},
}
# The files a person edits; every other kind is built from something else.
SOURCES: FrozenSet[str] = frozenset({PLANAR, DIAGNOSTICS_YAML})
# Built from another file in planars-data, so rebuilding one loses nothing:
# not an overwrite (``overwrites``).
BUILT: FrozenSet[str] = frozenset({PROPOSAL_BASE})
CHANGE_LOG_NAME = "changes.tsv"
# The last five (unit 17, docs/change-log-design.md § 3.2) are filled only on
# lines about a source (``SOURCES``, and the schemas in the project's log,
# ``coding/source_log.py``), except the fingerprint, which every line has
# since unit 18 (empty on a removal, and on a source edit's lines but its
# last); lines about any other file leave the other four empty.
SOURCE_COLUMNS = ("change", "layer", "answers broken", "spans moved", "fingerprint")
CHANGE_LOG_COLUMNS = ("when (UTC)", "file", "what changed", "by", "why", "previous version",
                      "edited by") + SOURCE_COLUMNS
# The kinds of change a source line names (the schema-evolution literature's
# operators, plus ``change``: a value or rule altered; ``reword``: text only;
# ``baseline``: where a file's record starts) and the layer it touches
# (docs/data-layer-design.md's three). Nothing outside these is accepted.
CHANGE_CLASSES = ("add", "remove", "rename", "split", "merge", "change", "reword", "baseline")
BASELINE = "baseline"   # a stream's start: no layer, no effects (design § 6.2)
LAYERS = ("shape", "taxonomy", "convention")
# How many characters of a file's sha256 the fingerprint keeps.
FINGERPRINT_LENGTH = 12
# Who edited the Drive file a write was read from (unit 16c): the names in
# the "edited by" cell are joined with this.
EDITORS_SEPARATOR = "; "
# Sorts as text in time order, which overwrites() relies on.
CHANGE_LOG_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class LocalFile:
    """One file in a language's folder, named by what it is."""
    kind: str
    lang_id: str
    class_name: Optional[str] = None
    construction: Optional[str] = None

    def __post_init__(self) -> None:
        rule = KINDS.get(self.kind)
        if rule is None:
            raise ValueError(f"unknown kind of local file {self.kind!r}; known: {sorted(KINDS)}")
        if not self.lang_id:
            raise ValueError(f"a {self.kind} file needs a language")
        for part in ("class_name", "construction"):
            needed = part in rule["parts"]
            if bool(getattr(self, part)) != needed:
                raise ValueError(f"a {self.kind} file {'needs' if needed else 'has no'} {part}")

    @property
    def folder(self) -> str:
        if self.kind == ANNOTATION:
            return self.class_name
        return KINDS[self.kind].get("folder", SETUP_FOLDER)

    @property
    def name(self) -> str:
        return KINDS[self.kind]["name"](self)

    @property
    def relpath(self) -> str:
        """Within the language's folder: ``metrical/stress_domain.tsv``
        (``decisions.tsv`` for a file at its top level)."""
        return f"{self.folder}/{self.name}" if self.folder else self.name

    @property
    def path(self) -> Path:
        return CODED_DATA / self.lang_id / self.folder / self.name


def annotation(lang_id: str, class_name: str, construction: str) -> LocalFile:
    return LocalFile(ANNOTATION, lang_id, class_name, construction)


def planar(lang_id: str) -> LocalFile:
    return LocalFile(PLANAR, lang_id)


def diagnostics_yaml(lang_id: str) -> LocalFile:
    return LocalFile(DIAGNOSTICS_YAML, lang_id)


def proposal_base(lang_id: str) -> LocalFile:
    return LocalFile(PROPOSAL_BASE, lang_id)


def tab_status(lang_id: str) -> LocalFile:
    return LocalFile(TAB_STATUS, lang_id)


def proposal_sheet_copy(lang_id: str) -> LocalFile:
    return LocalFile(PROPOSAL_SHEET_COPY, lang_id)


def notes_text(lang_id: str) -> LocalFile:
    return LocalFile(NOTES_TEXT, lang_id)


def drive_comments(lang_id: str) -> LocalFile:
    return LocalFile(DRIVE_COMMENTS, lang_id)


def decisions(lang_id: str) -> LocalFile:
    return LocalFile(DECISIONS, lang_id)


def drafts(lang_id: str) -> LocalFile:
    return LocalFile(DRAFTS, lang_id)


def language_ids() -> List[str]:
    """Every language folder in planars-data, in name order (hidden ones,
    such as .state and .papers, left out)."""
    if not CODED_DATA.is_dir():
        return []
    return sorted(d.name for d in CODED_DATA.iterdir()
                  if d.is_dir() and not d.name.startswith("."))


def class_folder(lang_id: str, class_name: str) -> Path:
    return CODED_DATA / lang_id / class_name


def annotation_files(lang_id: str, class_name: str) -> List[LocalFile]:
    """The class's annotation TSVs on disk, in name order."""
    folder = class_folder(lang_id, class_name)
    if not folder.is_dir():
        return []
    return [annotation(lang_id, class_name, p.stem) for p in sorted(folder.glob("*.tsv"))]


def change_log(lang_id: str) -> Path:
    return CODED_DATA / lang_id / CHANGE_LOG_NAME


# ---------------------------------------------------------------------------
# The tooling's own files (unit 6b): state files and the ID file
# ---------------------------------------------------------------------------

PROVENANCE_LOG = "provenance_log"
REGEN_SNAPSHOT = "regen_snapshot"
RESTRUCTURE_JOURNAL = "restructure_journal"
NOTES_STATE = "notes_state"
COMMENTS_STATE = "comments_state"
RENUMBERING = "renumbering"
LAMINAR_CHARTS_STATE = "laminar_charts_state"
OVERLEAF_STATE = "overleaf_state"
ID_FILE = "id_file"

# Where each lives is coding/state_files.py's (read at call time: tests move
# them). A regen snapshot is one file per tab, named by ``name``.
STATE_KINDS: Dict[str, Dict[str, object]] = {
    PROVENANCE_LOG:     {"path": lambda f: state_files.PROVENANCE_LOG,
                          "what": "the log of what each command wrote to Drive"},
    REGEN_SNAPSHOT:      {"path": lambda f: state_files.SNAPSHOT_DIR / f"{f.name}.json",
                          "what": "a tab as it was before its answers were replaced"},
    RESTRUCTURE_JOURNAL: {"path": lambda f: state_files.JOURNAL_PATH,
                          "what": "restructure-sheets' record of an interrupted run"},
    NOTES_STATE:         {"path": lambda f: state_files.NOTES_STATE_PATH,
                          "what": "what check-notes last saw in each notes Doc"},
    COMMENTS_STATE:      {"path": lambda f: state_files.COMMENTS_STATE_PATH,
                          "what": "what check-comments last saw in each Comments cell"},
    RENUMBERING:         {"path": lambda f: state_files.RENUMBERING_PATH,
                          "what": "sync-planar's record of class sheets renumbered "
                                  "ahead of a new planar"},
    LAMINAR_CHARTS_STATE: {"path": lambda f: state_files.LAMINAR_CHARTS_STATE_PATH,
                          "what": "what each language's contributor charts were last "
                                  "drawn from"},
    OVERLEAF_STATE:      {"path": lambda f: state_files.OVERLEAF_STATE_PATH,
                          "what": "the Overleaf project and version the chapters were "
                                  "last synced with"},
    ID_FILE:           {"path": lambda f: state_files.ID_FILE,
                          "what": "the Drive IDs of the files the tooling made"},
}
# The Drive door's records of writes it let through. They are written
# whenever a command is running, a dry run included: a dry run's one Drive
# write (import-sheets' highlighting, ``always_on_writes``) is still logged.
DRIVE_RECORDS: FrozenSet[str] = frozenset({PROVENANCE_LOG, REGEN_SNAPSHOT})


@dataclass(frozen=True)
class StateFile:
    """One of the tooling's own files, named by what it is. Not a language's
    research data, so the door keeps no archive copy or change-log line for
    it (git keeps its history); it checks, writes only what differs, and
    commits."""
    kind: str
    name: Optional[str] = None

    def __post_init__(self) -> None:
        if self.kind not in STATE_KINDS:
            raise ValueError(f"unknown kind of state file {self.kind!r}; "
                             f"known: {sorted(STATE_KINDS)}")
        needed = self.kind == REGEN_SNAPSHOT
        if bool(self.name) != needed:
            raise ValueError(f"a {self.kind} file {'needs' if needed else 'has no'} name")

    @property
    def path(self) -> Path:
        return STATE_KINDS[self.kind]["path"](self)

    @property
    def relpath(self) -> str:
        """Within planars-data: ``.state/notes_state.json``."""
        try:
            return str(self.path.relative_to(state_files.CODED_DATA))
        except ValueError:
            return self.path.name


def provenance_log() -> StateFile:
    return StateFile(PROVENANCE_LOG)


def regen_snapshot(name: str) -> StateFile:
    return StateFile(REGEN_SNAPSHOT, name)


def restructure_journal() -> StateFile:
    return StateFile(RESTRUCTURE_JOURNAL)


def notes_state() -> StateFile:
    return StateFile(NOTES_STATE)


def comments_state() -> StateFile:
    return StateFile(COMMENTS_STATE)


def renumbering() -> StateFile:
    return StateFile(RENUMBERING)


def laminar_charts_state() -> StateFile:
    return StateFile(LAMINAR_CHARTS_STATE)


def overleaf_state() -> StateFile:
    return StateFile(OVERLEAF_STATE)


def id_file() -> StateFile:
    return StateFile(ID_FILE)


# ---------------------------------------------------------------------------
# The chapters (docs/chapter-generation-plan.md, Phase 3): files in .papers/
# ---------------------------------------------------------------------------

# A file build-chapters makes and rewrites each time (fragments, values,
# outlines, main.tex), and a stub it makes once for a person to write in (a
# prose slot, volume.yaml; or a file a writer adds in Overleaf) and never
# touches again: the door refuses to write over a stub kind unless the
# caller names the exact text it replaces, so no bug can overwrite what
# someone wrote.
PAPER_BUILT = "paper_built"
PAPER_STUB = "paper_stub"
PAPER_KINDS: Dict[str, str] = {
    PAPER_BUILT: "a file the chapter build makes, rewritten by every build",
    PAPER_STUB: "a person's file (a stub to write in, or one they added), never written over "
                "blind",
}


@dataclass(frozen=True)
class PaperFile:
    """One file under ``.papers/``, by kind and its path there
    (``book/stan1293/prose/background.tex``). Manuscripts, not a language's
    research data: no archive copy or change-log line (git keeps their
    history); the door checks, writes only what differs, and commits."""
    kind: str
    relpath: str

    def __post_init__(self) -> None:
        if self.kind not in PAPER_KINDS:
            raise ValueError(f"unknown kind of paper file {self.kind!r}; known: {sorted(PAPER_KINDS)}")
        parts = Path(self.relpath).parts
        if not parts or Path(self.relpath).is_absolute() or ".." in parts:
            raise ValueError(f"a paper file's path must lie inside .papers/: {self.relpath!r}")

    @property
    def path(self) -> Path:
        return state_files.PAPERS_DIR / self.relpath


def paper_built(relpath: str) -> PaperFile:
    return PaperFile(PAPER_BUILT, relpath)


def paper_stub(relpath: str) -> PaperFile:
    return PaperFile(PAPER_STUB, relpath)


def read_paper(target: PaperFile) -> Optional[str]:
    """The file's text exactly as stored, or None."""
    return _read(target.path)


def paper_files(folder: str, pattern: str) -> List[Path]:
    """The files under ``.papers/<folder>`` matching ``pattern``, in name order."""
    base = state_files.PAPERS_DIR / folder
    return sorted(base.glob(pattern)) if base.is_dir() else []


# ---------------------------------------------------------------------------
# The weekly analysis's bundles (docs/laminar-analysis-plan.md Phase 4d)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BundleFile:
    """One file of a dataset's analysis bundle under ``.bundles/``
    (``stan1293/stan1293_types_all/data/spans.tsv``). Derived and
    recomputable (the permutation draws from their seed), so like the state
    files: no archive copy or change-log line (git keeps the history); the
    door checks rule 1, writes only what differs, and commits."""
    lang_id: str
    dataset: str
    relpath: str

    def __post_init__(self) -> None:
        for part in (self.lang_id, self.dataset):
            if not part or "/" in part or part.startswith("."):
                raise ValueError(f"a bundle's language and dataset are plain names: {part!r}")
        parts = Path(self.relpath).parts
        if not parts or Path(self.relpath).is_absolute() or ".." in parts:
            raise ValueError(f"a bundle file's path must lie inside its bundle: {self.relpath!r}")

    @property
    def path(self) -> Path:
        return bundle_dir(self.lang_id, self.dataset) / self.relpath


def bundle_dir(lang_id: str, dataset: str) -> Path:
    """Where a dataset's committed bundle lives: ``.bundles/{lang}/{dataset}/``."""
    return state_files.BUNDLES_DIR / lang_id / dataset


def bundle_files(lang_id: str, dataset: str) -> List[str]:
    """Every file of a committed bundle, as paths within it, in name order."""
    base = bundle_dir(lang_id, dataset)
    return sorted(str(p.relative_to(base)) for p in base.rglob("*") if p.is_file()) \
        if base.is_dir() else []


def bundle_languages() -> List[str]:
    """The languages with at least one committed bundle."""
    base = state_files.BUNDLES_DIR
    return sorted(d.name for d in base.iterdir() if d.is_dir() and any(d.iterdir())) \
        if base.is_dir() else []


def write_bundle(target: BundleFile, content: Union[str, bytes]) -> bool:
    """Write one bundle file if it differs from what is there. True if written."""
    path = target.path
    new = _bytes(content)
    if path.exists() and path.read_bytes() == new:
        return False
    run = _runs[-1] if _runs else None
    _act(run, target, _bundle_problems(run, "write"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(new)
    _note_bundle(run, target, path)
    return True


def remove_bundle(target: BundleFile) -> bool:
    """Delete one bundle file (one the latest export no longer makes). True
    if there was one."""
    path = target.path
    if not path.exists():
        return False
    run = _runs[-1] if _runs else None
    _act(run, target, _bundle_problems(run, "remove"))
    path.unlink()
    _note_bundle(run, target, path)
    return True


def _note_bundle(run: Optional[_Run], target: BundleFile, path: Path) -> None:
    """Commit the file; the commit message names the bundle once, not each of
    its hundred-odd files."""
    if run is not None:
        run.written.append(path)
        name = f"{state_files.BUNDLES_DIR.name}/{target.lang_id}/{target.dataset}/"
        run.state[name] = "updated"


def _bundle_problems(run: Optional[_Run], action: str) -> List[str]:
    """Rule 1 for .bundles/: a command is running, and this invocation writes."""
    if run is None:
        return ["no command is running, so the door cannot tell whether it may write "
                "(run it through `python -m coding`)"]
    if run.may_write:
        return []
    return [f"`{run.command}` was run without the flag that lets it write files (a dry "
            f"run), but tried to {action} an analysis bundle file"]


def stamp() -> str:
    """Now, in the archive date format (UTC)."""
    return datetime.now(timezone.utc).strftime(ARCHIVE_STAMP_FORMAT)


def fingerprint(content: Union[str, bytes, None]) -> str:
    """A short hash of a file's exact content (``""`` for no file): the
    change log's *fingerprint*, which the check compares with the file."""
    if content is None:
        return ""
    data = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(data).hexdigest()[:FINGERPRINT_LENGTH]


def check_changes(changes: Sequence[Tuple[str, str]]) -> List[str]:
    """What is wrong with a source line's (change, layer) pairs; [] if nothing."""
    if not changes:
        return ["a source is written only with what kind of change it is (changes=[(CLASS, "
                f"LAYER)]; classes {', '.join(CHANGE_CLASSES)}; layers {', '.join(LAYERS)})"]
    out = []
    for change, layer in changes:
        if change not in CHANGE_CLASSES:
            out.append(f"change class {change!r} is not one of {', '.join(CHANGE_CLASSES)}")
        elif change == BASELINE:
            if layer:
                out.append("a baseline line names no layer")
        elif layer not in LAYERS:
            out.append(f"layer {layer!r} is not one of {', '.join(LAYERS)}")
    return out


# ---------------------------------------------------------------------------
# Text: the door writes exactly what it is given
# ---------------------------------------------------------------------------

def tsv_text(header: Sequence[str], records: Sequence[Dict]) -> str:
    """An annotation TSV as import-sheets writes it (csv module, minimal
    quoting); keys not in ``header`` are ignored. LF line ends, as every
    other writer of these files uses (``frame_text``): until 2026-10-22 this
    wrote CRLF, so a file alternated between the two with whichever command
    wrote it last and its history showed every line changed. A file still
    in CRLF takes LF at its next change of content."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(header), delimiter="\t",
                            extrasaction="ignore", quoting=csv.QUOTE_MINIMAL,
                            lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue()


def frame_text(df) -> str:
    """A table as pandas writes it (``to_csv``, tab-separated, LF line ends)."""
    return df.to_csv(sep="\t", index=False)


def read(target: LocalFile) -> Optional[str]:
    """The file's text exactly as stored (line ends kept), or None."""
    return _read(target.path)


def _read(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def _rows(text: Optional[str]) -> List[List[str]]:
    if not text:
        return []
    return [r for r in csv.reader(io.StringIO(text, newline=""), delimiter="\t")]


# ---------------------------------------------------------------------------
# The running command
# ---------------------------------------------------------------------------

class DoorViolation(RuntimeError):
    """A local write broke one of the door's rules (enforce mode)."""


@dataclass
class _Run:
    command: str
    may_write: bool
    sources: FrozenSet[str]
    may_write_drive: bool = False
    written: List[Path] = field(default_factory=list)   # to commit, in order
    lines: List[str] = field(default_factory=list)      # for the commit message
    state: Dict[str, str] = field(default_factory=dict)  # state file -> what was done
    specs: Dict[Tuple[str, str, str], object] = field(default_factory=dict)
    # Each language file's content before the run first changed it (None:
    # it did not exist), and the change-log rows about sources whose effects
    # are measured when the run ends (log path, row number counting the header).
    originals: Dict[Path, Optional[str]] = field(default_factory=dict)
    source_rows: List[Tuple[Path, int]] = field(default_factory=list)


# A stack: daily-refresh runs commands inside its own run.
_runs: List[_Run] = []


def _declared(op_id: str, args: argparse.Namespace) -> Tuple[Optional[dict], bool, FrozenSet[str]]:
    """The command's record, whether this invocation writes local files, and
    which sources it may edit (union over the active parts of its record)."""
    from .gating import active_parts
    from .registry import _load_operations
    record = _load_operations().get(op_id)
    if record is None:
        return None, False, frozenset()
    named = {s for part in [record, *record.get("modes", [])]
             for s in part.get("edits_sources", [])}
    if named - SOURCES:
        raise ValueError(f"operations.yaml record {op_id!r}: edits_sources names "
                         f"{sorted(named - SOURCES)}, which are not sources "
                         f"(file_door.SOURCES: {sorted(SOURCES)})")
    parts = active_parts(record, args)
    return (record, any(p["writes_locally"] for p in parts),
            frozenset(s for p in parts for s in p.get("edits_sources", [])))


def begin(command: str, args: Optional[argparse.Namespace] = None, *,
          may_write: Optional[bool] = None) -> None:
    """Start a command's run (called by ``drive_door.running``). With
    ``may_write`` (code with no operations.yaml record: a migration) the
    answer is given, and every source may be written."""
    args = args if args is not None else argparse.Namespace()
    op_id = command.replace("-", "_")
    record, writes, sources = _declared(op_id, args)
    if may_write is not None:
        writes, sources = may_write, (sources if record is not None else SOURCES)
        drive = may_write
    elif record is None:
        raise ValueError(f"{command!r} has no operations.yaml record; "
                         "pass may_write to say whether it writes")
    else:
        from .provenance import writes_to_drive
        drive = writes_to_drive(op_id, args)
    _runs.append(_Run(command, writes, sources, may_write_drive=drive))


def finish(succeeded: bool) -> None:
    """End the current run: commit and push what it wrote. After a failed
    command a commit failure is printed rather than raised, so it can't hide
    the command's own error."""
    run = _runs.pop()
    if run.source_rows:
        _fill_effects(run)
    if run.lines:
        print(f"Local-file door: changed {len(run.lines)} file(s), previous versions "
              f"archived and logged.")
    if run.written:
        try:
            _commit(run)
        except RuntimeError as exc:
            if succeeded:
                raise
            print(f"ERROR: {exc}")


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

def write(target: LocalFile, text: str, *, why: str, drops: Optional[str] = None,
          what: Optional[str] = None,
          revisions: Optional[Callable[[], List[dict]]] = None,
          changes: Sequence[Tuple[str, str]] = ()) -> bool:
    """Write ``text`` to ``target`` if it differs from what is there. True if
    written. ``why`` goes in the change log; ``what`` replaces the door's own
    description of the change.

    ``changes``, required for a source (``SOURCES``) and refused otherwise:
    each (change class, layer) the write makes (``CHANGE_CLASSES``,
    ``LAYERS``), one change-log line each. Its effects on answers and spans
    are measured when the command ends (``_fill_effects``).

    ``revisions``, for a file read from something a person types in on Drive
    (a class sheet, a notes Doc, a proposal sheet), returns that Drive file's
    revisions (the doorway's ``list_revisions``; several files' together for
    a record built from several). It is called only when the file changes.
    The change log's *edited by* then names everyone with a revision since
    this file's previous change-log line (``people.editors``;
    plain-record-design § 3.3).

    ``drops`` says why answered rows may go (rule 4): for a command that
    matches rows its own way and accounts for them itself (restructure-sheets
    carries answers over by element and position name, so after a
    renumbering no row keeps its old key). The change log then notes that
    answered rows were not matched, and why."""
    if not why.strip():
        raise ValueError("write() needs a reason (why=)")
    path = target.path
    old = _read(path)
    if old == text:
        return False
    run = _runs[-1] if _runs else None
    problems = _permission_problems(run, target, "write")
    if target.kind in SOURCES:
        problems += check_changes(changes)
    elif changes:
        problems.append("a change class and layer are given only for a source "
                        f"({', '.join(sorted(SOURCES))})")
    lost: List[str] = []
    if target.kind == ANNOTATION:
        problems += _column_problems(run, target, old, text)
        lost = _loss_problems(target, old, text)
        if drops is None:
            problems += lost
    _act(run, target, problems)
    if run is not None:
        run.originals.setdefault(path, old)
    previous = _archive(path, target) if old is not None else None
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    description = what or _describe(target, old, text)
    if lost and drops:
        description += f"; answered rows not matched in the new version ({drops})"
    edited_by = _editors(target, revisions) if revisions is not None else ""
    _log(run, target, description, why, previous, path, edited_by,
         changes=changes, new_text=text)
    return True


def log_hand_edit(target: LocalFile, previous_text: Optional[str], *, why: str, what: str,
                  changes: Sequence[Tuple[str, str]], effects) -> None:
    """Log a source someone edited by hand (``log-change``): the version it
    replaced (``previous_text``, the last one logged) goes into the archive,
    and one change-log line per (change class, layer), with ``effects``
    (``change_effects.Effects``, already measured) and the file's fingerprint.
    The file itself is committed with the log; it is not written."""
    run = _runs[-1] if _runs else None
    # Rule 1 only: the command writes no source, so edits_sources is not asked.
    problems = [p for p in _permission_problems(run, target, "log")
                if "edits_sources" not in p]
    if target.kind not in SOURCES:
        problems.append(f"only a source is logged by hand ({', '.join(sorted(SOURCES))})")
    problems += check_changes(changes)
    _act(run, target, problems)
    path = target.path
    previous = None
    if previous_text is not None:
        folder = CODED_DATA / target.lang_id / ARCHIVE_FOLDER / target.folder
        folder.mkdir(parents=True, exist_ok=True)
        base = f"{path.stem}_{stamp()}"
        previous, n = folder / f"{base}{path.suffix}", 2
        while previous.exists():
            previous, n = folder / f"{base}_{n}{path.suffix}", n + 1
        with open(previous, "w", encoding="utf-8", newline="") as f:
            f.write(previous_text)
    _log(run, target, what, why, previous, path, changes=changes,
         new_text=_read(path), effects=effects)


def _editors(target: LocalFile, revisions: Callable[[], List[dict]]) -> str:
    """Who edited the Drive file ``target`` is read from since ``target``'s
    previous change-log line (all its history if it has none)."""
    from .people import editors
    since = None
    log = change_log(target.lang_id)
    if log.exists():
        with open(log, encoding="utf-8", newline="") as f:
            for line in csv.DictReader(f, delimiter="\t"):
                if line["file"] == target.relpath:
                    since = line["when (UTC)"]
    return EDITORS_SEPARATOR.join(editors(revisions(), since))


def remove(target: LocalFile, *, why: str) -> bool:
    """Delete ``target``, keeping its last version in the archive. Its folder
    goes too once empty. True if there was a file to remove."""
    if not why.strip():
        raise ValueError("remove() needs a reason (why=)")
    path = target.path
    old = _read(path)
    if old is None:
        return False
    run = _runs[-1] if _runs else None
    problems = _permission_problems(run, target, "remove")
    if target.kind in SOURCES:
        problems.append("a source is never removed by a command; remove it by hand and "
                        "log it with log-change")
    _act(run, target, problems)
    run.originals.setdefault(path, old)
    previous = _archive(path, target)
    path.unlink()
    if path.parent.is_dir() and not any(path.parent.iterdir()):
        path.parent.rmdir()
    rows = max(len(_rows(old)) - 1, 0)
    _log(run, target, f"removed ({rows} row{'s' if rows != 1 else ''})", why, previous, path)
    return True


def move_class(lang_id: str, old_class: str, new_class: str, *, why: str) -> int:
    """Move a class's annotation TSVs to the folder of its new name (a class
    rename). Each file is written under the new name and removed from the
    old, so the change log records both and the old folder's last versions
    stay in the archive. Returns how many files moved."""
    moved = 0
    for f in annotation_files(lang_id, old_class):
        write(annotation(lang_id, new_class, f.construction), read(f), why=why,
              what=f"moved from {f.relpath}")
        remove(f, why=f"moved to {new_class}/{f.name}: {why}")
        moved += 1
    return moved


def write_state(target: StateFile, text: str) -> bool:
    """Write one of the tooling's own files if ``text`` differs from what is
    there. True if written."""
    path = target.path
    if _read(path) == text:
        return False
    run = _runs[-1] if _runs else None
    _act(run, target, _state_problems(run, target, "write"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    _note_state(run, target, path, "written")
    return True


def append_state(target: StateFile, text: str) -> None:
    """Add ``text`` to the end of one of the tooling's own files (the
    provenance log, which only grows)."""
    if not text:
        return
    run = _runs[-1] if _runs else None
    _act(run, target, _state_problems(run, target, "append to"))
    path = target.path
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="") as f:
        f.write(text)
    _note_state(run, target, path, "appended to")


def remove_state(target: StateFile) -> bool:
    """Delete one of the tooling's own files (a restructure journal with
    nothing left in it). True if there was one."""
    path = target.path
    if not path.exists():
        return False
    run = _runs[-1] if _runs else None
    _act(run, target, _state_problems(run, target, "remove"))
    path.unlink()
    _note_state(run, target, path, "removed")
    return True


def _note_state(run: Optional[_Run], target: Union[StateFile, "PaperFile"], path: Path,
                action: str) -> None:
    if run is not None:
        run.written.append(path)
        run.state[_where(target)] = action


def _bytes(content: Union[str, bytes, None]) -> Optional[bytes]:
    return content.encode("utf-8") if isinstance(content, str) else content


def _stub_problems(target: PaperFile, old: Optional[bytes],
                   replaces: Union[str, bytes, None], action: str) -> List[str]:
    """A stub that exists is written over or removed only by a caller that
    names exactly what it replaces (sync-overleaf, carrying a person's edit
    made on top of that text); anything else is refused."""
    if target.kind != PAPER_STUB or old is None:
        return []
    if replaces is not None and _bytes(replaces) == old:
        return []
    if replaces is not None:
        return [f"the caller would {action} this file in place of a version that is no longer "
                f"there (it changed in the meantime), so it would lose an edit"]
    verb = {"write over": "writes over", "remove": "removes"}[action]
    return [f"this is a stub someone may have written in; the tooling never {verb} "
            f"one unless it names the text it replaces"]


def write_paper(target: PaperFile, text: Union[str, bytes],
                replaces: Union[str, bytes, None] = None) -> bool:
    """Write a file under .papers/ if ``text`` (or bytes: a figure) differs
    from what is there. True if written. A stub that already exists is
    refused unless ``replaces`` is exactly its content: it belongs to the
    person writing in it."""
    path = target.path
    old = path.read_bytes() if path.exists() else None
    new = _bytes(text)
    if old == new:
        return False
    run = _runs[-1] if _runs else None
    problems = _paper_problems(run, target, "write")
    problems += _stub_problems(target, old, replaces, "write over")
    _act(run, target, problems)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(new)
    _note_state(run, target, path, "created" if old is None else "rebuilt")
    return True


def remove_paper(target: PaperFile, replaces: Union[str, bytes, None] = None) -> bool:
    """Delete a file under .papers/: a built one (a fragment no longer
    made), or a stub whose content is exactly ``replaces`` (a file deleted
    in Overleaf). True if there was one."""
    path = target.path
    if not path.exists():
        return False
    run = _runs[-1] if _runs else None
    problems = _paper_problems(run, target, "remove")
    problems += _stub_problems(target, path.read_bytes(), replaces, "remove")
    _act(run, target, problems)
    path.unlink()
    _note_state(run, target, path, "removed")
    return True


def _paper_problems(run: Optional[_Run], target: PaperFile, action: str) -> List[str]:
    """Rule 1 for .papers/: a command is running, and this invocation writes."""
    if run is None:
        return ["no command is running, so the door cannot tell whether it may write "
                "(run it through `python -m coding`)"]
    if run.may_write:
        return []
    return [f"`{run.command}` was run without the flag that lets it write files (a dry "
            f"run), but tried to {action} {PAPER_KINDS[target.kind]}"]


def _where(target) -> str:
    """How a message or commit names a file: its path within planars-data."""
    if isinstance(target, PaperFile):
        return f"{state_files.PAPERS_DIR.name}/{target.relpath}"
    if isinstance(target, BundleFile):
        return f"{state_files.BUNDLES_DIR.name}/{target.lang_id}/{target.dataset}/{target.relpath}"
    if isinstance(target, StateFile):
        return target.relpath
    return f"{target.lang_id}/{target.relpath}"


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def _act(run: Optional[_Run], target: Union[LocalFile, StateFile, PaperFile],
         problems: List[str]) -> None:
    """Refuse the write if anything is wrong with it."""
    if not problems:
        return
    command = run.command if run else "(no command)"
    messages = [f"{command}: {_where(target)}: {p}" for p in problems]
    raise DoorViolation("The local-file door refused a write.\n  " + "\n  ".join(messages))


def _permission_problems(run: Optional[_Run], target: LocalFile, action: str) -> List[str]:
    if run is None:
        return ["no command is running, so the door cannot tell whether it may write "
                "(run it through `python -m coding`)"]
    out = []
    if not run.may_write:
        out.append(f"`{run.command}` was run without the flag that lets it write files "
                   f"(a dry run), but tried to {action} one")
    if target.kind in SOURCES and target.kind not in run.sources:
        out.append(f"this is {KINDS[target.kind]['what']}, a source a person edits; "
                   f"`{run.command}`'s operations.yaml record does not list it under "
                   f"edits_sources")
    return out


def _state_problems(run: Optional[_Run], target: StateFile, action: str) -> List[str]:
    """Rule 1 for the tooling's own files: a command is running, and this
    invocation writes somewhere (they record its Drive or local work), unless
    the file is one of the Drive door's records (``DRIVE_RECORDS``)."""
    if run is None:
        return ["no command is running, so the door cannot tell whether it may write "
                "(run it through `python -m coding`)"]
    if target.kind in DRIVE_RECORDS or run.may_write or run.may_write_drive:
        return []
    return [f"`{run.command}` was run without the flag that lets it write (a dry run), "
            f"but tried to {action} {STATE_KINDS[target.kind]['what']}"]


def _tab_spec(run: Optional[_Run], target: LocalFile):
    """The tab's columns from the spec, or None when the language has no
    diagnostics file or it doesn't list the class or construction."""
    key = (target.lang_id, target.class_name, target.construction)
    cache = run.specs if run else {}
    if key not in cache:
        from .sheet_spec import construction_columns
        try:
            cache[key] = construction_columns(*key, CODED_DATA)
        except (KeyError, FileNotFoundError):
            cache[key] = None
    return cache[key]


def _column_problems(run: Optional[_Run], target: LocalFile, old: Optional[str],
                     new: str) -> List[str]:
    """Rule 3: columns the spec doesn't expect, missing or out of order,
    that the previous version did not already have."""
    tab = _tab_spec(run, target)
    if tab is None:
        return []
    from .drive_door import _column_mismatches, _describe_mismatches
    from .sheet_spec import parked_operation

    def mismatches(text: Optional[str]) -> set:
        rows = _rows(text)
        return _column_mismatches(tab, rows[0] if rows else [], allowed_extra=parked_operation)

    found = mismatches(new) - (mismatches(old) if old is not None else set())
    # _describe_mismatches names the place as where/tab; the message already
    # starts with the file, so only the mismatch is kept.
    return [line.split(": ", 1)[1] for line in _describe_mismatches("", found)]


def _answers(target: LocalFile, text: Optional[str]) -> Optional[Dict[Tuple[str, ...], List[Tuple[str, str]]]]:
    """Each row's key and its filled annotator cells; None if the rows can't
    be matched (the key columns are missing)."""
    from planars.schema_values import row_columns, row_key
    rows = _rows(text)
    if not rows:
        return {}
    header = rows[0]
    keys = row_key(target.class_name, target.construction)
    tooling = set(row_columns(target.class_name, target.construction))
    if any(k not in header for k in keys):
        return None
    out: Dict[Tuple[str, ...], List[Tuple[str, str]]] = {}
    for raw in rows[1:]:
        rec = dict(zip(header, raw))
        key = tuple(rec.get(k, "").strip() for k in keys)
        filled = [(n, v) for n, v in rec.items() if n not in tooling and str(v).strip()]
        out.setdefault(key, []).extend(filled)
    return out


def _loss_problems(target: LocalFile, old: Optional[str], new: str) -> List[str]:
    """Rule 4: an answered row in the previous version is missing from the new."""
    if old is None:
        return []
    before, after = _answers(target, old), _answers(target, new)
    if before is None or after is None:
        return []
    from planars.schema_values import row_key
    keys = row_key(target.class_name, target.construction)
    lost = [(k, a) for k, a in before.items() if a and k not in after]
    if not lost:
        return []
    shown = "; ".join(", ".join(f"{c} {v!r}" for c, v in zip(keys, k)) for k, _ in lost[:3])
    more = f"; and {len(lost) - 3} more" if len(lost) > 3 else ""
    return [f"{len(lost)} answered row(s) would be lost, with no reason given: {shown}{more}"]


# ---------------------------------------------------------------------------
# What changed
# ---------------------------------------------------------------------------

def _describe(target: LocalFile, old: Optional[str], new: str) -> str:
    """The change in a few words, for the change log."""
    if target.kind in (DIAGNOSTICS_YAML, PROPOSAL_BASE, PROPOSAL_SHEET_COPY, NOTES_TEXT):
        if old is None:
            return "created"
        diff = [l for l in difflib.ndiff(old.splitlines(), new.splitlines())
                if l.startswith(("+ ", "- "))]
        return f"{len(diff)} line(s) changed"
    if target.kind == TAB_STATUS and old is not None:
        return _describe_statuses(_rows(old), _rows(new))
    new_rows = _rows(new)
    if old is None:
        n = max(len(new_rows) - 1, 0)
        return f"created ({n} row{'s' if n != 1 else ''})"
    old_rows = _rows(old)
    old_header = old_rows[0] if old_rows else []
    new_header = new_rows[0] if new_rows else []
    parts = []
    added = [c for c in new_header if c not in old_header]
    gone = [c for c in old_header if c not in new_header]
    if added:
        parts.append(f"column(s) added: {', '.join(added)}")
    if gone:
        parts.append(f"column(s) removed: {', '.join(gone)}")
    common = [c for c in new_header if c in old_header]
    olds = [dict(zip(old_header, r)) for r in old_rows[1:]]
    news = [dict(zip(new_header, r)) for r in new_rows[1:]]
    key = _row_key_columns(target, old_header, new_header)
    if key:
        by_old = {tuple(r.get(k, "") for k in key): r for r in olds}
        by_new = {tuple(r.get(k, "") for k in key): r for r in news}
        pairs = [(by_old[k], by_new[k]) for k in by_new if k in by_old]
        rows_added = sum(1 for k in by_new if k not in by_old)
        rows_gone = sum(1 for k in by_old if k not in by_new)
    else:
        pairs = list(zip(olds, news))
        rows_added = max(len(news) - len(olds), 0)
        rows_gone = max(len(olds) - len(news), 0)
    cells = sum(1 for a, b in pairs for c in common if a.get(c, "") != b.get(c, ""))
    if cells:
        parts.append(f"{cells} cell(s) changed")
    if rows_added:
        parts.append(f"{rows_added} row(s) added")
    if rows_gone:
        parts.append(f"{rows_gone} row(s) removed")
    return "; ".join(parts) or "rewritten, same cells"


def _describe_statuses(old_rows: List[List[str]], new_rows: List[List[str]]) -> str:
    """A tab-status record's change, tab by tab: "metrical/stress_domain:
    in-progress → ready-for-review (check: …, 2026-10-29)". Rows are keyed by
    their first two columns (class, construction); the rest are the tab's
    own Status-tab cells."""
    def keyed(rows):
        header = rows[0] if rows else []
        return header, {tuple(r[:2]): r[2:] for r in rows[1:] if len(r) >= 2}
    _, olds = keyed(old_rows)
    header, news = keyed(new_rows)

    def shown(cells):
        status = cells[0] if cells else ""
        rest = ", ".join(c for c in cells[1:] if c)
        return f"{status or '(blank)'}" + (f" ({rest})" if rest else "")

    parts = []
    for key, cells in news.items():
        if key not in olds:
            parts.append(f"{'/'.join(key)}: {shown(cells)}")
        elif olds[key] != cells:
            parts.append(f"{'/'.join(key)}: {shown(olds[key])} → {shown(cells)}")
    parts += [f"{'/'.join(key)}: no longer listed" for key in olds if key not in news]
    return "; ".join(parts) or "rewritten, same cells"


def _row_key_columns(target: LocalFile, *headers: Sequence[str]) -> List[str]:
    """The columns rows are matched by, when every header has them: the
    schema's row key for an annotation TSV, Position for the planar, file
    and comment for the Drive comments record."""
    if target.kind == ANNOTATION:
        from planars.schema_values import row_key
        keys = row_key(target.class_name, target.construction)
    elif target.kind == PLANAR:
        keys = ["Position"]
    elif target.kind == DRIVE_COMMENTS:
        from .check_comments import DRIVE_KEY
        keys = list(DRIVE_KEY)
    else:
        return []
    return keys if all(all(k in h for k in keys) for h in headers) else []


# ---------------------------------------------------------------------------
# Archive, change log, commit
# ---------------------------------------------------------------------------

def _archive(path: Path, target: LocalFile) -> Path:
    """Copy the current file into the language's archive; never over an
    earlier copy. Returns the copy's path."""
    folder = CODED_DATA / target.lang_id / ARCHIVE_FOLDER / target.folder
    folder.mkdir(parents=True, exist_ok=True)
    base = f"{path.stem}_{stamp()}"
    dest, n = folder / f"{base}{path.suffix}", 2
    while dest.exists():
        dest, n = folder / f"{base}_{n}{path.suffix}", n + 1
    shutil.copy2(path, dest)
    return dest


def _log(run: Optional[_Run], target: LocalFile, what: str, why: str,
         previous: Optional[Path], path: Path, edited_by: str = "", *,
         changes: Sequence[Tuple[str, str]] = (), new_text: Optional[str] = None,
         effects=None) -> None:
    """Append the file's change-log line (a source: one per change class,
    the fingerprint on the last). A source line written with no ``effects``
    has them filled in when the command ends."""
    lang_dir = CODED_DATA / target.lang_id
    log = change_log(target.lang_id)
    by = run.command if run else "(no command)"
    if run is not None and _runs and _runs[0] is not run and _runs[0].command == REFRESH_COMMAND:
        by += IN_REFRESH
    when = datetime.now(timezone.utc).strftime(CHANGE_LOG_TIME_FORMAT)
    prev = str(previous.relative_to(lang_dir)) if previous else ""
    new_log = not log.exists()
    if not new_log:
        with open(log, encoding="utf-8", newline="") as f:
            header = tuple(next(csv.reader(f, delimiter="\t"), []))
        if header != CHANGE_LOG_COLUMNS:
            raise RuntimeError(
                f"{log.relative_to(CODED_DATA.parent)} has the columns {list(header)}, "
                f"not {list(CHANGE_LOG_COLUMNS)}; nothing was logged. Pull coded_data/; "
                f"if it is still so, bring the log's header up to date (the last change "
                f"was migrations/start_source_logs.py).")
    log.parent.mkdir(parents=True, exist_ok=True)
    base = [when, target.relpath, what, by, why, prev, edited_by]
    if target.kind in SOURCES:
        answers, spans = (effects.answers_cell(), effects.spans_cell()) if effects else ("", "")
        mark = fingerprint(new_text)
        rows = [base + [change, layer, answers, spans, mark if i == len(changes) - 1 else ""]
                for i, (change, layer) in enumerate(changes)]
    else:
        # Every line records what it left (unit 18), so a rebuilt past
        # state can be checked (source_log.files_at); "" for a removal.
        rows = [base + [""] * (len(SOURCE_COLUMNS) - 1) + [fingerprint(new_text)]]
    first = 1 if new_log else _count_rows(log)
    with open(log, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        if new_log:
            writer.writerow(CHANGE_LOG_COLUMNS)
        writer.writerows(rows)
    if run is not None and target.kind in SOURCES and effects is None:
        run.source_rows += [(log, first + i) for i in range(len(rows))]
    if run is not None:
        run.written += [path, log] + ([previous] if previous else [])
        edits = f"; edited by {edited_by}" if edited_by else ""
        run.lines.append(f"{target.lang_id}/{target.relpath}: {what} ({why}{edits})")


def _count_rows(log: Path) -> int:
    """How many rows the log has, its header included."""
    with open(log, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f, delimiter="\t"))


def _fill_effects(run: _Run) -> None:
    """Measure what the run's writes did to answers and spans (every file it
    changed, compared with how it found them: ``change_effects.measure``) and
    write that on its source lines. A measurement that fails is written as
    unknown, which counts as breaking (``versions.level``), and printed."""
    from .change_effects import Effects, measure
    try:
        effects = measure(run.originals)
    except Exception as exc:  # the line must still say something
        print(f"WARNING: could not measure the effects of {run.command}'s source change: {exc}")
        effects = Effects.unknown(str(exc))
    by_log: Dict[Path, List[int]] = {}
    for log, row in run.source_rows:
        by_log.setdefault(log, []).append(row)
    columns = list(CHANGE_LOG_COLUMNS)
    i_answers, i_spans = columns.index("answers broken"), columns.index("spans moved")
    for log, numbers in by_log.items():
        with open(log, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f, delimiter="\t"))
        for n in numbers:
            rows[n][i_answers], rows[n][i_spans] = effects.answers_cell(), effects.spans_cell()
        with open(log, "w", encoding="utf-8", newline="") as f:
            csv.writer(f, delimiter="\t", lineterminator="\n").writerows(rows)
    print(f"Effects of the source change: answers broken {effects.answers_cell()}; "
          f"spans moved {effects.spans_cell() or 'none'}.")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def push(repo: Path) -> subprocess.CompletedProcess:
    """Push; if GitHub refuses because someone else pushed meanwhile (a
    person during a daily refresh, 2026-10-22; the weekly analysis's jobs,
    which push side by side), replay this repository's commits on top of
    theirs and push again, up to ``PUSH_TRIES`` times. A replay that
    conflicts is undone, and the refused push's result returned, so the
    local commit stays as it was."""
    first = _git(repo, "push")
    if first.returncode == 0:
        return first
    done = first
    for _ in range(PUSH_TRIES - 1):
        if _git(repo, "pull", "--rebase").returncode != 0:
            _git(repo, "rebase", "--abort")
            return first
        done = _git(repo, "push")
        if done.returncode == 0:
            return done
    return done


PUSH_TRIES = 5


def _commit(run: _Run) -> None:
    """Commit and push the run's files. Raises if ``git add`` or ``git
    commit`` fails (a write that reached disk but not git leaves planars-data
    dirty, #248); a failed push is printed: the commit is safe locally."""
    repo = CODED_DATA
    if not (repo / ".git").exists():
        # The real coded_data/ that is not a clone (a workflow that copied
        # planars-data in) would lose everything the run wrote, the Drive
        # door's provenance log and drive_config.json included, without a
        # word: refuse. Tests point the door at temporary folders instead.
        if repo.resolve() == (ROOT / "coded_data").resolve():
            raise RuntimeError(
                f"{run.command} wrote files in coded_data/, but coded_data/ is not a git "
                f"clone of planars-data, so they can't be committed and would be lost. "
                f"Check planars-data out into coded_data/ (a workflow: actions/checkout "
                f"with path: coded_data), then run the command again.")
        return
    rel = []
    for p in dict.fromkeys(run.written):
        try:
            r = str(p.resolve().relative_to(repo.resolve()))
        except ValueError:
            continue
        # A file made and removed in the same run (a restructure journal
        # cleared once the run finished) is nothing to git.
        if p.exists() or _git(repo, "ls-files", "--", r).stdout.strip():
            rel.append(r)
    if not rel:
        return
    lines = run.lines + [f"{path}: {action}" for path, action in run.state.items()]
    message = f"data: {run.command} changed {len(lines)} file(s)\n\n" + "\n".join(lines)
    for step in (["add", "-A", "--", *rel], ["commit", "-m", message, "--", *rel]):
        done = _git(repo, *step)
        if done.returncode != 0:
            if step[0] == "commit" and "nothing to commit" in done.stdout:
                return
            raise RuntimeError(
                f"Could not commit what {run.command} wrote in planars-data "
                f"(git {step[0]}): {done.stderr.strip() or done.stdout.strip()}. "
                f"The files are written but not committed; commit them in coded_data/ "
                f"by hand and push.")
    pushed = push(repo)
    if pushed.returncode != 0:
        print(f"WARNING: committed {run.command}'s files in planars-data but could not "
              f"push: {pushed.stderr.strip()}. Run: git -C coded_data push")


# ---------------------------------------------------------------------------
# Reading the log: overwrites
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Overwrite:
    """A daily-refresh write that replaced someone's change to a file."""
    lang_id: str
    file: str            # within the language's folder
    when: str            # the refresh's write
    by: str
    replaced_when: str   # the change it replaced
    replaced_by: str
    replaced_why: str
    replaced_version: str  # the archive copy holding it, within the language's folder
    edited_by: str = ""    # who edited the Drive file the refresh read it from


def _command_of(by: str) -> str:
    return by[:-len(IN_REFRESH)] if by.endswith(IN_REFRESH) else by


def _change_logs() -> Iterator[Tuple[str, List[Dict[str, str]]]]:
    """Each language's change-log lines, oldest first."""
    for log in sorted(CODED_DATA.glob(f"*/{CHANGE_LOG_NAME}")):
        lang_id = log.parent.name
        if lang_id.startswith("."):
            continue
        with open(log, encoding="utf-8", newline="") as f:
            yield lang_id, list(csv.DictReader(f, delimiter="\t"))


def refresh_writes(since: str) -> int:
    """How many change-log lines a daily refresh wrote at or after ``since``:
    what ``overwrites`` looked at, so a clean result can say it read them."""
    return sum(1 for _, lines in _change_logs() for line in lines
               if line["when (UTC)"] >= since and line["by"].endswith(IN_REFRESH))


def overwrites(since: str) -> List[Overwrite]:
    """Every write made inside a daily refresh at or after ``since`` (the
    log's UTC format) that replaced a file whose previous change-log line was
    written outside a refresh by a different command. The same command (an
    import someone ran by hand, then the refresh's) is the same source, not
    an overwrite; nor is rebuilding a file built from another (``BUILT``)."""
    found: List[Overwrite] = []
    for lang_id, lines in _change_logs():
        built = {LocalFile(kind, lang_id).relpath for kind in BUILT}
        last: Dict[str, Dict[str, str]] = {}
        for line in lines:
            before = last.get(line["file"])
            last[line["file"]] = line
            if (before is None or line["when (UTC)"] < since or line["file"] in built
                    or not line["by"].endswith(IN_REFRESH)
                    or before["by"].endswith(IN_REFRESH)
                    or _command_of(before["by"]) == _command_of(line["by"])):
                continue
            found.append(Overwrite(lang_id, line["file"], line["when (UTC)"],
                                   line["by"], before["when (UTC)"], before["by"],
                                   before["why"], line["previous version"],
                                   line.get("edited by") or ""))
    return found


def unlisted_edits(since: str) -> List[Tuple[str, str]]:
    """``(lang_id, file)`` for every change-log line at or after ``since``
    whose Drive file was edited by someone not in people.yaml
    (``people.UNLISTED_EDITOR``): the files are shared only with people in
    it, so the file is open wider than it should be (plain-record-design
    § 3.3)."""
    from .people import UNLISTED_EDITOR
    return [(lang_id, line["file"]) for lang_id, lines in _change_logs() for line in lines
            if line["when (UTC)"] >= since
            and UNLISTED_EDITOR in (line.get("edited by") or "").split(EDITORS_SEPARATOR)]

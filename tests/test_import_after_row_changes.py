"""After every command that changes a class sheet's rows, the next import
goes through the local-file door.

Each test starts where the daily refresh leaves a language, with the local
copies as the last import wrote them (the frozen data: English's sheets on
the offline Drive stand-in and its local TSVs, captured together), runs one
command that changes rows on Drive, then the real import-sheets
(``real_import.import_through_the_door``), which fails the test if the door
refuses a write. A command that renames or drops answered rows on Drive and
not in the local copy leaves the next daily import refused. Three did until
2027-01-02 (restructure-sheets' renames in keyed tabs and its element splits
in pair tabs, and ``--confirm-drop``), unseen because their tests started
with no local copies or wrote them past the door.

One test per command (and mode) that changes rows; a new such command gets
one here.
"""
from __future__ import annotations

import copy
import importlib
import io
import pkgutil
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import List

import pandas as pd
import pytest

import coding
from coding import drive_doorway
from command_runner import run_command
from fake_drive import FROZEN_CODED_DATA, FakeDriveDoorway, point_coded_data_at
from real_import import import_through_the_door

ROOT = Path(__file__).resolve().parent.parent
LANG = "stan1293"

pytestmark = pytest.mark.skipif(
    not (ROOT / "coded_data").exists(),
    reason="coded_data/ (planars-data) is not checked out",
)


class Env:
    def __init__(self, doorway, coded: Path, tmp_root: Path, monkeypatch) -> None:
        self.doorway = doorway
        self.coded = coded
        self.tmp_root = tmp_root
        self.monkeypatch = monkeypatch
        self.id_file = FakeDriveDoorway.drive_config()
        # What any command reads is what it reads "from disk": a copy; what
        # it saves replaces that, as with the real ID file.
        self.config = self.id_file

    def load(self) -> dict:
        return copy.deepcopy(self.id_file)

    def save(self, config: dict) -> None:
        self.id_file.clear()
        self.id_file.update(copy.deepcopy(config))

    # -- Drive ------------------------------------------------------------
    def tab(self, class_name: str, construction: str):
        from coding import drive_ids
        sid = drive_ids.class_sheet_id(self.id_file, LANG, class_name)
        return self.doorway.spreadsheet(sid).worksheet(construction)

    def set_cell(self, class_name: str, construction: str, match: dict,
                 col: str, value: str) -> None:
        ws = self.tab(class_name, construction)
        values = ws.get_all_values()
        header = values[0]
        for i, row in enumerate(values[1:], start=2):
            rec = dict(zip(header, row))
            if all(rec.get(k) == v for k, v in match.items()):
                ws.update_cell(i, header.index(col) + 1, value)
                return
        raise AssertionError(f"no row matching {match} in {class_name}/{construction}")

    def remove_rows(self, class_name: str, construction: str, match: dict) -> None:
        ws = self.tab(class_name, construction)
        values = ws.get_all_values()
        header = values[0]
        kept = [r for r in values[1:]
                if not all(dict(zip(header, r)).get(k) == v for k, v in match.items())]
        assert len(kept) < len(values) - 1, f"no row matching {match}"
        ws.clear()
        ws.update([header] + kept)

    # -- the sources ------------------------------------------------------
    def planar_path(self) -> Path:
        return self.coded / LANG / "lang_setup" / f"planar_{LANG}.tsv"

    def edit_planar(self, fn) -> None:
        df = pd.read_csv(self.planar_path(), sep="\t", dtype=str, keep_default_na=False)
        fn(df)
        df.to_csv(self.planar_path(), sep="\t", index=False)

    def replace_element(self, old: str, news: List[str]) -> None:
        def fn(df):
            for i, cell in df["Elements"].items():
                tokens = [t.strip() for t in cell.split(",")]
                if old in tokens:
                    k = tokens.index(old)
                    tokens[k:k + 1] = news
                    df.at[i, "Elements"] = ", ".join(tokens)
        self.edit_planar(fn)

    def local(self, class_name: str, construction: str) -> pd.DataFrame:
        return pd.read_csv(self.coded / LANG / class_name / f"{construction}.tsv",
                           sep="\t", dtype=str, keep_default_na=False)

    # -- commands ---------------------------------------------------------
    def run(self, module_name: str, command: str, argv: List[str]) -> str:
        module = importlib.import_module(f"coding.{module_name}")
        self.monkeypatch.setattr(sys, "argv", [command] + argv)
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                run_command(module, command)
        except SystemExit as exc:
            if exc.code:
                buf.write(f"[SystemExit: {exc.code}]\n")
        return buf.getvalue()

    def import_(self) -> str:
        return import_through_the_door(LANG, config=self.id_file, tmp_root=self.tmp_root)


@pytest.fixture()
def env(monkeypatch, tmp_path):
    from coding import generate_notebooks as gn
    from coding import validate_coding as vc

    # Every language, as the ID file lists them all (retire-classes reads each).
    doorway = FakeDriveDoorway.from_fixtures()
    coded = tmp_path / "coded_data"
    for lang_dir in FROZEN_CODED_DATA.iterdir():
        if lang_dir.is_dir():
            shutil.copytree(lang_dir, coded / lang_dir.name)
    (tmp_path / "schemas").symlink_to(ROOT / "schemas")
    point_coded_data_at(monkeypatch, coded)
    e = Env(doorway, coded, tmp_path, monkeypatch)

    # Every command reads and saves the one ID file of the test.
    for info in pkgutil.iter_modules(coding.__path__):
        if info.name.startswith("__"):
            continue
        module = importlib.import_module(f"coding.{info.name}")
        if hasattr(module, "_load_drive_config"):
            monkeypatch.setattr(module, "_load_drive_config", e.load)
        if hasattr(module, "_save_drive_config"):
            monkeypatch.setattr(module, "_save_drive_config", e.save)
        if hasattr(module, "ROOT") and info.name in (
                "generate_sheets", "restructure_sheets", "retire_classes"):
            # They print paths relative to the project; here that is tmp_path.
            monkeypatch.setattr(module, "ROOT", tmp_path)
        # GitHub notices have their own tests.
        for name in ("ensure_notification_issue",):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, lambda *a, **kw: (999, False))
        if hasattr(module, "post_notification_comment"):
            monkeypatch.setattr(module, "post_notification_comment", lambda *a, **kw: None)
    monkeypatch.setattr(gn, "regenerate_notebooks", lambda *a, **kw: None)
    monkeypatch.setattr(vc, "revalidate_sheets", lambda lang_ids=None: 0)
    monkeypatch.setattr("coding.drive_door.time.sleep", lambda *a, **kw: None)
    drive_doorway.set_doorway(doorway)
    try:
        yield e
    finally:
        drive_doorway.reset_doorway()


def test_the_frozen_data_imports_through_the_door(env):
    """The starting point: the local copies match the sheets they came from."""
    env.import_()


def test_restructure_rename_element(env):
    # English's rows for her are answered, in the sheets and the local copies.
    env.replace_element("her", ["herself"])
    out = env.run("restructure_sheets", "restructure-sheets",
                  ["--apply", "--lang", LANG, "--rename-element", "her:herself"])
    assert "[SystemExit" not in out, out
    env.import_()
    # Pair tabs name the element too, and follow the rename with their answers.
    for construction in ("reflexive_coreference", "pronoun_coreference"):
        local = env.local("coreference", construction)
        assert "her" not in set(local["Element_A"]), construction
    rows = env.local("coreference", "reflexive_coreference").query("Element_A == 'herself'")
    assert len(rows) and (rows["reflexive_allowed"] != "").any()


BIU = "biuniqueness_deviations"
DO_DAZ = {"Morpheme": "do", "Position_Name": "v:frontedauxiliary", "Form": "daz"}


def _answer_do_daz(env):
    """An answered keyed row, in the sheet and, after an import, locally."""
    env.set_cell(BIU, "morphs", DO_DAZ, "occurs_here", "y")
    env.import_()
    assert "y" in set(env.local(BIU, "morphs").query("Form == 'daz'")["occurs_here"])


def test_restructure_rename_element_in_a_keyed_tab(env):
    _answer_do_daz(env)
    env.replace_element("do", ["doo"])
    out = env.run("restructure_sheets", "restructure-sheets",
                  ["--apply", "--lang", LANG, "--rename-element", "do:doo"])
    assert "[SystemExit" not in out, out
    env.import_()
    local = env.local(BIU, "morphs")
    assert local.query("Morpheme == 'doo' and Form == 'daz'")["occurs_here"].tolist() == ["y"]


def test_regen_construction_confirm_drop(env):
    """The live case (2027-01-02): an element's co-exponents answer changes,
    and the morphemes and morphs built from it are rebuilt, dropping the
    set's rows, whose pre-filled answers count as answers."""
    be = {"Element": "be", "Position_Name": "v:progressive"}
    env.set_cell(BIU, "elements", be, "co_exponents", "")
    env.import_()
    for construction in ("morphemes", "morphs"):
        out = env.run("generate_sheets", "generate-sheets",
                      ["--lang", LANG, "--regen-construction", f"{BIU}:{construction}",
                       "--confirm-drop"])
        assert "[SystemExit" not in out, out
        env.import_()
    morphemes = set(env.local(BIU, "morphemes")["Morpheme"])
    assert not any("be@v:progressive" in m for m in morphemes), morphemes


def test_restructure_rename_map(env):
    env.edit_planar(lambda df: df.__setitem__(
        "Position_Name", df["Position_Name"].replace("v:npsubj1", "v:npsubj1new")))
    out = env.run("restructure_sheets", "restructure-sheets",
                  ["--apply", "--lang", LANG, "--rename-map", "v:npsubj1:v:npsubj1new"])
    assert "[SystemExit" not in out, out
    env.import_()
    local = env.local("ciscategorial", "general")
    assert "v:npsubj1new" in set(local["Position_Name"])
    assert "v:npsubj1" not in set(local["Position_Name"])


def test_restructure_split_element(env):
    """Split rows start blank; her's answered rows go, with the reason given."""
    env.replace_element("her", ["heracc", "herdat"])
    out = env.run("restructure_sheets", "restructure-sheets",
                  ["--apply", "--lang", LANG, "--split-element", "her:heracc,herdat"])
    assert "[SystemExit" not in out, out
    env.import_()
    local = env.local("coreference", "reflexive_coreference")
    assert "her" not in set(local["Element_A"])
    assert {"heracc", "herdat"} <= set(local["Element_A"])


def test_restructure_rename_class(env):
    import coding.schemas as schemas
    import planars.schema_values as sv

    old, new = "proform", "proform_renamed"
    path = env.coded / LANG / "lang_setup" / f"diagnostics_{LANG}.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace(f"{old}:", f"{new}:"),
                    encoding="utf-8")
    # The schema renames the class too; here it gains a copy under the new name.
    classes = copy.deepcopy(schemas.load_diagnostic_classes())
    entry = copy.deepcopy(next(c for c in classes["classes"] if c["name"] == old))
    entry["name"] = new
    classes["classes"].append(entry)
    env.monkeypatch.setattr(schemas, "_diagnostic_classes_cache", classes)
    original = sv._construction_entry
    env.monkeypatch.setattr(sv, "_construction_entry",
                            lambda cls, con: original(old if cls == new else cls, con))
    out = env.run("restructure_sheets", "restructure-sheets",
                  ["--apply", "--lang", LANG, "--rename-class", f"{old}:{new}"])
    assert "[SystemExit" not in out, out
    env.import_()
    assert (env.coded / LANG / new / "vp_ellipsis.tsv").exists()


def test_update_sheets_adds_rows(env):
    def add(df):
        i = df.index[df["Position_Name"] == "v:modal1"][0]
        df.loc[i, "Elements"] += ", dare"
    env.edit_planar(add)
    out = env.run("update_sheets", "update-sheets", ["--apply"])
    assert "[SystemExit" not in out, out
    env.import_()
    assert "dare" in set(env.local("ciscategorial", "general")["Element"])


def test_regen_dependents(env):
    (env.coded / LANG / "nonpermutability" / "general.tsv").unlink()
    out = env.run("generate_sheets", "generate-sheets", ["--regen-dependents"])
    assert "[SystemExit" not in out, out
    env.import_()


def test_sync_params_rename(env):
    out = env.run("sync_params", "sync-params",
                  ["--apply", "--rename", "noninterruption:free:free_form"])
    assert "[SystemExit" not in out, out
    env.import_()
    assert "free_form" in env.local("noninterruption", "general").columns


def test_a_position_added_then_sync_planar_and_restructure(env):
    """A position inserted shifts every later number: sync-planar renumbers
    the numbers typed in answers, and restructure-sheets rebuilds the sheets."""
    def insert(df):
        df["Position"] = df["Position"].astype(int)
        df.loc[df["Position"] >= 2, "Position"] += 1
        row = df.iloc[0].copy()
        row["Position"], row["Position_Name"], row["Elements"] = 2, "v:newslot", "zz"
        df.loc[len(df)] = row
        df.sort_values("Position", inplace=True, kind="stable")
        df.reset_index(drop=True, inplace=True)
        df["Position"] = df["Position"].astype(str)
    env.edit_planar(insert)
    out = env.run("sync_planar", "sync-planar", ["--lang", LANG, "--apply"])
    assert "[SystemExit" not in out, out
    env.import_()
    out = env.run("restructure_sheets", "restructure-sheets", ["--apply", "--lang", LANG])
    assert "[SystemExit" not in out, out
    env.import_()
    assert "v:newslot" in set(env.local("ciscategorial", "general")["Position_Name"])


def test_draft_answers(env):
    from test_draft_answers import ARGS, BY, MODEL, _fill

    out_dir = env.tmp_root / "questions"
    env.run("draft_answers", "draft-answers", [*ARGS, "--out", str(out_dir)])
    answers = _fill(out_dir, 2)
    out = env.run("draft_answers", "draft-answers",
                  [*ARGS, "--answers", str(answers), "--model", MODEL, "--by", BY, "--apply"])
    assert "[SystemExit" not in out, out
    env.import_()


def test_retire_classes(env):
    path = env.coded / LANG / "lang_setup" / f"diagnostics_{LANG}.yaml"
    env_yaml = path.read_text(encoding="utf-8")
    import yaml
    data = yaml.safe_load(env_yaml)
    data["classes"].pop("phrasal_accent")
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    out = env.run("retire_classes", "retire-classes", ["--apply", "--all"])
    assert "[SystemExit" not in out, out
    env.import_()

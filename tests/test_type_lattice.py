"""The type lattice (coding/type_lattice.py): the committed document is the
one the command draws today, and every class is placed."""
from __future__ import annotations

import pytest

from coding import type_lattice as tl


def test_the_document_is_up_to_date():
    assert tl.OUTPUT.read_text(encoding="utf-8") == tl.render(), (
        "docs/type-lattice.md is out of date: run `python -m coding type-lattice --apply`")


def test_every_class_is_a_leaf_with_a_known_value_in_each_dimension():
    import yaml
    classes = yaml.safe_load((tl.ROOT / "schemas" / "diagnostic_classes.yaml").read_text())["classes"]
    leaves = tl.leaves()
    assert {c["name"] for c in classes} == {leaf["Class"] for leaf in leaves}
    for leaf in leaves:
        assert leaf["PROCEDURE"] in tl.PROCEDURES
        assert leaf["EXTENT FROM"] in tl.EXTENTS


def test_metrical_has_one_leaf_per_path():
    paths = {leaf["Path"] for leaf in tl.leaves() if leaf["Class"] == "metrical"}
    assert paths == {"positive-evidence", "blocked-span"}


def test_a_module_that_calls_no_known_procedure_is_an_error(tmp_path):
    src = tmp_path / "mystery.py"
    src.write_text("def derive(x):\n    return x\n")
    import importlib.util
    spec = importlib.util.spec_from_file_location("mystery", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with pytest.raises(ValueError, match="calls none of"):
        tl.module_procedures(mod.derive)


def test_the_hierarchy_source_and_pdf_are_up_to_date():
    tex = tl.hierarchy_tex()
    assert tl.HIERARCHY_TEX.read_text(encoding="utf-8") == tex, (
        "docs/diagnostics-type-hierarchy.tex is out of date: run "
        "`python -m coding type-lattice --apply`")
    # The PDF carries the fingerprint of the source it was built from (its
    # keywords), so a stale PDF shows here without TeX.
    assert tl.pdf_stamp(tl.HIERARCHY_PDF) == tl.hierarchy_stamp(tex), (
        "docs/diagnostics-type-hierarchy.pdf was built from another source: run "
        "`python -m coding type-lattice --apply` on a machine with TeX")


def test_leaves_with_the_same_types_are_one_leaf_type():
    kinds = tl.species(tl.leaves())
    keys = [tuple(s["types"][d] for d in tl.DIMENSIONS) for s in kinds]
    assert len(keys) == len(set(keys))
    assert sum(len(s["names"]) for s in kinds) == len(tl.leaves())


def test_the_layout_is_the_same_every_time():
    assert tl.hierarchy_layout(tl.leaves()) == tl.hierarchy_layout(tl.leaves())


def test_gaps_are_markers_never_types():
    """A leaf with no type in a dimension gets a bracketed marker, never a
    value like "none" (Jeff, 2026-12-31), and every procedure has an
    explicit extent rule."""
    assert set(tl.EXTENT_RULE) == set(tl.PROCEDURES)
    for leaf in tl.leaves():
        for dim in tl.DIMENSIONS:
            assert leaf[dim] != "none"
            assert not leaf[dim].startswith("[") or tl.is_marker(leaf[dim])


def test_an_unknown_keystone_relation_is_an_error(tmp_path):
    import shutil
    import yaml
    (tmp_path / "schemas").mkdir()
    for name in ("diagnostic_classes.yaml", "terms.yaml"):
        shutil.copy(tl.ROOT / "schemas" / name, tmp_path / "schemas" / name)
    path = tmp_path / "schemas" / "diagnostic_classes.yaml"
    data = yaml.safe_load(path.read_text())
    data["classes"][0]["keystone_relation"] = "sometimes"
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="keystone_relation"):
        tl.leaves(tmp_path)

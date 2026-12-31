"""planars/classifications.py: author classifications, a language's
assignments, and the span table column each gives."""
from __future__ import annotations

import pytest

from planars import classifications as cl

CODED = {"free_occurrence": ["general"],
         "metrical": ["penultimate_lengthening", "disyllabic_minimality"]}


def test_the_definitions_parse_and_are_not_normative():
    defs = cl.definitions()
    assert "jcgood_length" in defs
    assert all(d["normative"] is False for d in defs.values())
    assert "length" in cl.categories("jcgood_length")
    for group in cl.groups("jcgood_length"):
        assert set(group["categories"]) <= set(cl.categories("jcgood_length"))


def test_a_class_or_each_construction_is_assigned():
    got = cl.parse_assignments({"jcgood_length": {
        "free_occurrence": "length",
        "metrical": {"penultimate_lengthening": "phonological",
                     "disyllabic_minimality": "length"}}}, CODED)
    assert got["jcgood_length"] == {("free_occurrence", "general"): "length",
                                    ("metrical", "penultimate_lengthening"): "phonological",
                                    ("metrical", "disyllabic_minimality"): "length"}
    assert cl.parse_assignments(None, CODED) == {}


@pytest.mark.parametrize("raw, message", [
    ({"nobody_x": {}}, "no such classification"),
    ({"jcgood_length": {"free_occurrence": "length"}}, "every tab must be assigned"),
    ({"jcgood_length": {"free_occurrence": "lenght", "metrical": "phonological"}},
     "not a category"),
    ({"jcgood_length": {"tonal": "phonological"}}, "codes no class"),
    ({"jcgood_length": {"free_occurrence": "length",
                        "metrical": {"stress_domain": "phonological"}}}, "no construction"),
    (["jcgood_length"], "must map"),
])
def test_what_it_cannot_place_is_an_error(raw, message):
    with pytest.raises(ValueError, match=message):
        cl.parse_assignments(raw, CODED)


def test_a_feeder_tab_takes_no_category():
    tabs = cl.coded_tabs({"classes": {"nonpermutability": {
        "constructions": ["element_prescreening", "general"]}}})
    assert tabs == {"nonpermutability": ["general"]}


def test_the_laminar_groupings_read_the_classification():
    from laminar import planars_groupings as pg
    assert pg.CLASS_ORDER == cl.categories("jcgood_length")
    assert {b[0]: b[1] for b in pg.BUNDLES} == {g["name"]: g["categories"]
                                                for g in cl.groups("jcgood_length")}


def test_unknown_top_level_keys_are_an_error():
    from coding.validate_diagnostics import validate_diagnostics_yaml
    issues = validate_diagnostics_yaml({"language": "stan1293", "classes": {"ciscategorial": {
        "constructions": ["general"], "criteria": {"V-combines": ["y", "n"]}}},
        "clasifications": {}}, "stan1293")
    assert any("unknown top-level key" in str(i) for i in issues)

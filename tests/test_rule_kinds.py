"""A construction's rule kind (``rule_kinds`` in a language's diagnostics
file) gives its tab's columns: planars.schema_values.construction_criteria_of
expands it, in one place, and refuses anything it cannot place (Jeff,
2026-12-31: the two kinds of phonological rule)."""
from __future__ import annotations

import pytest

from planars.positive_evidence import RULE_KIND_READINGS
from planars.schema_values import (ENVIRONMENT_TARGET, RULE_KINDS, TRIGGER_TARGET, class_paths,
                                   construction_criteria_of)
from coding.make_forms import _yaml_to_grid_df


def _segmental(**extra):
    return {"constructions": ["vowel_harmony", "hiatus_glide", "flapping"], **extra}


def test_a_rule_kind_gives_its_path_criteria_with_schema_values():
    out = construction_criteria_of("segmental", _segmental(
        rule_kinds={"vowel_harmony": TRIGGER_TARGET, "hiatus_glide": ENVIRONMENT_TARGET},
        construction_criteria={"flapping": {"flapping_left": ["y", "n"]}}))
    assert list(out["vowel_harmony"]) == ["trigger", "applies"]
    assert list(out["hiatus_glide"]) == ["environment", "applies"]
    assert out["vowel_harmony"]["applies"] == ["y", "n", "both", "na"]
    assert out["hiatus_glide"]["environment"] == ["y", "n", "both"]
    assert out["flapping"] == {"flapping_left": ["y", "n"]}


@pytest.mark.parametrize("data, message", [
    (_segmental(rule_kinds={"vowel_harmony": "applies"}), "a rule kind is one of"),
    (_segmental(rule_kinds={"vowel_harmony": TRIGGER_TARGET},
                construction_criteria={"vowel_harmony": {"applies": ["y", "n"]}}), "in both"),
    (_segmental(rule_kinds={"assimilation": TRIGGER_TARGET}), "not in constructions"),
])
def test_what_cannot_be_placed_is_refused(data, message):
    with pytest.raises(ValueError, match=message):
        construction_criteria_of("segmental", data)


def test_a_class_without_the_kind_as_a_path_is_refused():
    data = {"constructions": ["tp2"], "rule_kinds": {"tp2": TRIGGER_TARGET}}
    with pytest.raises(ValueError, match="has no trigger-target path"):
        construction_criteria_of("tonosegmental", data)


def test_every_rule_kind_has_a_reading_and_a_path_in_each_class_that_uses_them():
    assert set(RULE_KIND_READINGS) == set(RULE_KINDS)
    for cls in ("segmental", "tonal"):
        assert set(RULE_KINDS) <= set(class_paths(cls))


def test_the_diagnostics_sheet_shows_a_rule_kinds_columns():
    yaml_data = {"classes": {"segmental": _segmental(
        rule_kinds={"vowel_harmony": TRIGGER_TARGET},
        construction_criteria={"hiatus_glide": {"applies": ["y", "n", "both", "na"]},
                               "flapping": {"flapping_left": ["y", "n"]}})}}
    rows = _yaml_to_grid_df(yaml_data, "synth0001").set_index("Constructions")["Criteria"]
    assert rows["vowel_harmony"] == "trigger{y/n/both}, applies{y/n/both/na}"

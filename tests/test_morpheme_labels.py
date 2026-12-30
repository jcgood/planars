"""Morpheme labels (schemas/planar.yaml morpheme_labels): the same form is two
elements when each carries its morpheme's gloss (ku-[2ndOBJ/15/17],
ku-[PROG])."""
from __future__ import annotations

import pandas as pd
import pytest

from coding.make_forms import classify_element
from coding.validate_planar import validate_planar_df
from planars.elements import element_form, morpheme_label, wrap_element


@pytest.mark.parametrize("element, form, label, shown", [
    ("ku-[SM]", "ku-", "SM", "[ku-][SM]"),
    ("ku-[2ndOBJ/15/17]", "ku-", "2ndOBJ/15/17", "[ku-][2ndOBJ/15/17]"),
    ("a-[1SBJ/2SBJ/6SBJ]", "a-", "1SBJ/2SBJ/6SBJ", "[a-][1SBJ/2SBJ/6SBJ]"),
    ("-a[FV]", "-a", "FV", "[-a][FV]"),
    ("kodi[QM]", "kodi", "QM", "kodi[QM]"),
    ("ku-", "ku-", None, "[ku-]"),
    ("-s", "-s", None, "[-s]"),
    ("NP{S,A}", "NP{S,A}", None, "NP{S,A}"),
])
def test_form_label_and_sheet_spelling(element, form, label, shown):
    assert element_form(element) == form
    assert morpheme_label(element) == label
    assert wrap_element(element) == shown


@pytest.mark.parametrize("element", ["ku-[SM]", "-a[FV]", "-s", "[-s]", "and"])
def test_wrapping_twice_changes_nothing(element):
    assert wrap_element(wrap_element(element)) == wrap_element(element)


def test_a_bracketed_form_alone_has_no_label():
    assert morpheme_label("[-s]") is None


def test_a_label_does_not_make_a_formative_a_category_label():
    assert classify_element("ku-[SM]") == "formative"
    assert classify_element("a-[TAM]") == "formative"


def _planar(rows):
    return pd.DataFrame([
        {"Language_ID": "synth0002", "Planar_Type": "verbal", "Position": str(n),
         "Position_Type": "Slot", "Position_Name": name, "Elements": elements,
         "Class_Type": "list"}
        for n, (name, elements) in enumerate(rows, start=1)
    ])


def _label_errors(rows):
    return [i for i in validate_planar_df(_planar(rows))
            if i.level == "error" and ("label" in i.message or "bracket" in i.message)]


def test_labelled_in_every_position_is_fine():
    assert _label_errors([("v:sm", "ku-[SM], a-"), ("v:om", "ku-[OM]"),
                          ("v:verbstem", "KEYSTONE")]) == []


def test_one_label_in_two_positions_is_one_variably_ordered_element_and_fine():
    assert _label_errors([("v:recp1", "-an[RECP]"), ("v:verbstem", "KEYSTONE"),
                          ("v:recp", "-an[RECP]")]) == []


def test_unlabelled_in_every_position_is_one_element_and_fine():
    assert _label_errors([("v:neg1", "not"), ("v:verbstem", "KEYSTONE"),
                          ("v:neg2", "not")]) == []


def test_labelled_in_one_position_and_not_another_is_an_error():
    errors = _label_errors([("v:sm", "ku-[SM]"), ("v:verbstem", "KEYSTONE"),
                            ("v:tamp", "ku-")])
    assert len(errors) == 1
    assert "v:tamp" in errors[0].message


def test_stray_brackets_are_an_error():
    assert len(_label_errors([("v:sm", "k[u]-[SM]"), ("v:verbstem", "KEYSTONE")])) == 1

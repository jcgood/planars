"""planars/contexts.py: a language's contexts and the spans each gives.

Positions follow the Chichewa draft planar: subject marker 6, OM 9, root 10,
extensions 11-18, final vowel 19, 2pl -ni 20.
"""
from __future__ import annotations

import pytest

from planars.contexts import ContextEvidence, context_spans, parse_contexts, smallest_forms
from planars.schema_values import KEYSTONE_AGNOSTIC, KEYSTONE_INHERENT

NAMES = {"v:subj": 3, "v:sm": 6, "v:tamp": 8, "v:om": 9, "v:verbstem": 10,
         "v:unprodext": 11, "v:fv": 19, "v:2pl": 20}
IMPERATIVE = {"possible": ["v:om", "v:verbstem", "v:unprodext", "v:fv", "v:2pl"],
              "obligatory": ["v:verbstem", "v:fv"]}


def test_parse_names_and_all():
    got = parse_contexts({"imperative": IMPERATIVE,
                          "declarative": {"possible": "all",
                                          "obligatory": ["v:sm", "v:verbstem", "v:fv"]}}, NAMES)
    assert got["imperative"]["obligatory"] == {10, 19}
    assert got["declarative"]["possible"] == set(NAMES.values())
    assert parse_contexts(None, NAMES) == {}


@pytest.mark.parametrize("raw, message", [
    ({"imp": {"possible": ["v:nowhere"], "obligatory": ["v:nowhere"]}}, "not in the planar"),
    ({"imp": {"possible": ["v:verbstem"], "obligatory": ["v:fv"]}}, "must also be possible"),
    ({"imp": {"possible": ["v:fv"], "obligatory": ["v:fv"]}}, "keystone"),
    ({"imp": {"possible": "all"}}, "exactly"),
    (["imp"], "must map"),
])
def test_parse_refuses_what_it_cannot_place(raw, message):
    with pytest.raises(ValueError, match=message):
        parse_contexts(raw, NAMES)


def _evidence(counting, requires=None, relation=KEYSTONE_INHERENT):
    counting = frozenset(counting)
    return ContextEvidence(counting=counting,
                           requires=(tuple((frozenset(r), n) for r, n in requires) if requires
                                     else ((counting, 1),)),
                           relation=relation, keystone=10)


def test_imperative_minimum_skips_absent_positions():
    # Penultimate lengthening: everything counts. The imperative's smallest
    # form is root + final vowel, 10-19, though 11-18 are empty there.
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    spans = context_spans(ctx, _evidence(NAMES.values()))["imperative"]
    assert [span for _forms, span in spans["minimal"]] == [(10, 19)]
    assert spans["maximal"] == (9, 20)


def test_maximum_stops_at_the_first_possible_position_that_does_not_count():
    # Tone doubling in the imperative: the 2pl -ni does not count, so 9-19.
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    spans = context_spans(ctx, _evidence({9, 10, 11, 19}))["imperative"]
    assert spans["maximal"] == (9, 19)


def test_a_required_trigger_enlarges_the_smallest_form():
    # Tone doubling: the trigger (the OM's high tone) is at 9, outside the
    # obligatory root + final vowel, so the smallest form adds it.
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    ev = _evidence({9, 10, 11, 19}, requires=[({9}, 1), ({10, 11, 19}, 1)],
                   relation=KEYSTONE_AGNOSTIC)
    assert smallest_forms(ctx["imperative"], ev) == [frozenset({9, 10, 19})]
    assert [span for _f, span in context_spans(ctx, ev)["imperative"]["minimal"]] == [(9, 19)]


def test_a_context_where_the_process_cannot_apply_gives_no_span():
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    ev = _evidence({6, 10}, requires=[({6}, 1)], relation=KEYSTONE_AGNOSTIC)
    assert context_spans(ctx, ev)["imperative"] == {"minimal": [], "maximal": None}


def test_a_mutual_environment_needs_two_of_its_positions():
    # Glide insertion: nothing undergoes it, so the smallest form holds two
    # environment positions. Only the root is obligatory among them here, so
    # the form adds the nearest other one: 10-11, not 10-10.
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    ev = _evidence({10, 11}, requires=[({10, 11}, 2)], relation=KEYSTONE_AGNOSTIC)
    assert smallest_forms(ctx["imperative"], ev) == [frozenset({10, 11, 19})]
    assert [span for _f, span in context_spans(ctx, ev)["imperative"]["minimal"]] == [(10, 11)]


def test_a_count_no_form_can_meet_gives_no_span():
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    ev = _evidence({6, 10}, requires=[({6, 10}, 2)], relation=KEYSTONE_AGNOSTIC)
    assert context_spans(ctx, ev)["imperative"] == {"minimal": [], "maximal": None}

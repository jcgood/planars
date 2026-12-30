"""planars/contexts.py: a language's contexts and the spans each gives.

Positions follow the Chichewa draft planar: subject marker 6, OM 9, root 10,
extensions 11-18, final vowel 19, 2pl -ni 20.
"""
from __future__ import annotations

import pytest

from planars.contexts import context_spans, parse_contexts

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


def test_imperative_minimum_skips_absent_positions():
    # Penultimate lengthening: everything counts. The imperative's minimum is
    # root + final vowel, 10-19, though 11-18 are empty there.
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    spans = context_spans(ctx, set(NAMES.values()), 10)["imperative"]
    assert spans["context_minimal_span"] == (10, 19)
    assert spans["context_maximal_span"] == (9, 20)


def test_maximum_stops_at_the_first_possible_position_that_does_not_count():
    # Tone doubling in the imperative: the 2pl -ni does not count, so 9-19.
    ctx = parse_contexts({"imperative": IMPERATIVE}, NAMES)
    counting = {9, 10, 11, 19}
    spans = context_spans(ctx, counting, 10)["imperative"]
    assert spans["context_maximal_span"] == (9, 19)

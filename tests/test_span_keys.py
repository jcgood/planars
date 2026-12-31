"""planars/span_keys.py: every span key the modules emit parses under the
strict grammar, and anything it cannot place is an error."""
from __future__ import annotations

import pytest

from planars import reports
from planars.span_keys import parse_span_key


def _every_key():
    """Every span key the span rows can carry: the label map's, the piece
    keys and the context keys (planars/reports.py builds rows from these)."""
    keys = set()
    for spans in (reports._CISC_SPANS, reports._NONINT_SPANS, reports._METRICAL_BLOCKED_SPANS,
                  reports._METRICAL_POSITIVE_SPANS, reports._SIMPLE_SPANS, reports._NONPERM_SPANS,
                  reports._FREEOC_SPANS, reports._CONTEXT_SPANS):
        keys |= {k for k, _label in spans}
    keys |= {f"{variant}_{cat}_span" for cat in reports._SUBSPAN_CATS
             for variant, _ in reports._SUBSPAN_VARIANTS}
    keys |= {k for k, _ in reports._BIUNIQ_VARIANTS}
    keys |= {k for k in reports._section("coreference")}
    keys |= {f"{k}_piece2" for k, _ in reports._SIMPLE_SPANS if k.startswith("strict")}
    return sorted(keys)


@pytest.mark.parametrize("key", _every_key())
def test_every_key_parses(key):
    parse_span_key(key)


@pytest.mark.parametrize("key, want", [
    ("strict_partial_span", ("", "strict", "partial")),
    ("strict_complete_span_piece3", ("", "strict", "complete")),
    ("minimal_complete_span", ("minimal", "", "complete")),
    ("context_maximal_span", ("maximal", "", "")),
    ("minimal_flexible_span", ("minimal", "", "")),
    ("no_free_partial_span", ("", "", "partial")),
    ("loose_complete_maximum_fillable_span", ("", "loose", "complete")),
    ("bindee_strict_span", ("", "strict", "")),
    ("deviation_span", ("", "", "")),
])
def test_what_a_key_says(key, want):
    got = parse_span_key(key)
    assert (got["Extent"], got["Gaps"], got["Positions"]) == want


@pytest.mark.parametrize("key, message", [
    ("strict_partial", "does not end in _span"),
    ("strict_extended_span", "unknown word"),
    ("strict_loose_span", "Gaps twice"),
    ("loose_partial_span_piece1", "only a strict span"),
])
def test_what_the_grammar_cannot_place_is_an_error(key, message):
    with pytest.raises(ValueError, match=message):
        parse_span_key(key)


def test_span_rows_carry_the_type_columns(tmp_path):
    from planars.reports import TYPE_COLUMNS, _with_type_columns
    row = _with_type_columns({"Span_Key": "strict_partial_span_piece1"}, "segmental")
    assert set(TYPE_COLUMNS) <= set(row)
    assert (row["Gaps"], row["Positions"], row["Context"], row["Keystone_Relation"]) == \
        ("strict", "partial", "", "agnostic")
    assert row["Span_Rule_Hash"]

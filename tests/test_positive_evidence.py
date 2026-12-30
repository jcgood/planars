"""The shared reading of classes read by positive evidence
(planars/positive_evidence.py): local spans, `both`, the keystone's own
answers, and tonosegmental's target + trigger union.

Positions follow the Chichewa draft planar: subject 3, post-subject adverb 4,
neg 5, subject marker 6, tense-aspect 8, root (keystone) 10, final vowel 19.
"""
from __future__ import annotations

import pandas as pd

from planars import segmental, tonal, tonosegmental
from planars.spans import gained_position_counts, local_span

K = 10


def _data(rows, criteria, keystone_answers):
    df = pd.DataFrame([{"Position_Number": p, "Element": e, **dict(zip(criteria, a))}
                       for p, e, a in rows])
    ks = pd.DataFrame([{"Position_Number": K, "Element": "KEYSTONE",
                        **dict(zip(criteria, keystone_answers))}])
    names = {p: f"v:p{p}" for p, _, _ in rows} | {K: "v:verbstem"}
    return df, K, names, list(criteria), ks


def test_local_span_none_when_nothing_counts():
    assert local_span(set()) is None
    assert local_span({6, 8}) == (6, 8)


def test_hiatus_resolution_excludes_the_root():
    # Applies at the subject marker and tense-aspect only, the root answered
    # n: local 6-8, and no strict or loose span (they would contain the
    # keystone, which the answers put outside).
    rows = [(6, "a-", ("y",)), (8, "na-", ("y",)), (19, "-a", ("n",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    assert r["local_partial_span"] == (6, 8)
    assert r["local_complete_span"] == (6, 8)
    assert r["keystone_outside"]
    for key in ("strict_complete_span", "loose_complete_span",
                "strict_partial_span", "loose_partial_span"):
        assert r[key] is None


def test_a_keystone_not_answered_stays_inside():
    # na (class not active at the keystone), blank or ?: not known to be
    # outside, so the spans contain it as before.
    rows = [(9, "mu-", ("y",)), (11, "-ul", ("y",))]
    for answer in ("na", "", "?"):
        r = segmental.derive(_data=_data(rows, ["applies"], (answer,)), strict=False)
        assert not r["keystone_outside"]
        assert r["strict_partial_span"] == (9, 11)


def test_no_context_rows_for_a_domain_without_the_root():
    from planars import reports
    from planars.contexts import parse_contexts
    rows = [(6, "a-", ("y",)), (8, "na-", ("y",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    contexts = parse_contexts({"bare": {"possible": "all", "obligatory": ["v:verbstem"]}},
                              {"v:p6": 6, "v:p8": 8, "v:verbstem": K})
    assert reports._context_rows("segmental", "hiatus", r, "nyan1308", contexts) == []
    labels = [row["Test_Labels"] for row in reports._span_rows("segmental", "hiatus", r, "nyan1308")]
    assert labels == ["seg local complete", "seg local partial"]


def test_both_subject_across_a_gap():
    # Tone doubling: subject both, adverb at 4 n. Strict stops at 5, loose
    # takes the subject in: the 5-19 vs 3-19 fracture without extra tabs.
    rows = [(3, "NP", ("both",)), (4, "AD-S", ("n",)), (5, "si-", ("y",)),
            (6, "a-", ("y",)), (7, "sa-", ("y",)), (8, "na-", ("y",)), (9, "mu-", ("y",)),
            (11, "-ul", ("y",)), (12, "-ik", ("y",)), (13, "-an", ("y",)), (14, "-its", ("y",)),
            (15, "-idw", ("y",)), (16, "-il", ("y",)), (17, "-an", ("y",)), (18, "-idw", ("y",)),
            (19, "-a", ("y",))]
    r = tonal.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["strict_partial_span"] == (5, 19)
    assert r["loose_partial_span"] == (3, 19)
    assert r["local_partial_span"] == (3, 19)


def test_keystone_answer_counts():
    # Root + extension high tone, the root answered y: local span 10-11.
    rows = [(9, "mu-", ("n",)), (11, "-ul", ("y",))]
    r = tonal.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["local_partial_span"] == (10, 11)
    assert 10 in r["partial_positions"]


def test_tonosegmental_union_of_target_and_trigger():
    # Trigger at tense-aspect 8, targets from the root to the final vowel:
    # the domain covers both, though the OM at 9 is neither.
    rows = [(8, "na-", ("n", "y")), (9, "mu-", ("n", "n")), (19, "-a", ("y", "n"))]
    r = tonosegmental.derive(_data=_data(rows, ["target", "trigger"], ("y", "n")), strict=False)
    assert r["local_partial_span"] == (8, 19)
    assert r["strict_partial_span"] == (K, K)
    assert r["loose_partial_span"] == (8, 19)


def test_metrical_counting_path():
    # Penultimate lengthening: subject both across the adverb at 4.
    from planars import metrical
    rows = [(3, "NP", ("both",)), (4, "AD-S", ("n",)), (5, "si-", ("y",)),
            (6, "a-", ("y",)), (7, "sa-", ("y",)), (8, "na-", ("y",)), (9, "mu-", ("y",))]
    r = metrical.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["path"] == "counting"
    assert r["strict_partial_span"] == (5, K)
    assert r["loose_partial_span"] == (3, K)
    assert "Local" not in metrical.format_result(r)


def test_metrical_needs_all_three_blocked_criteria():
    import pytest
    from planars import metrical
    rows = [(9, "mu-", ("y", "n"))]
    with pytest.raises(ValueError, match="needs all three"):
        metrical.derive(_data=_data(rows, ["accented", "obligatory"], ("y", "y")), strict=False)


def test_local_partial_with_no_complete_counterpart():
    # Every position of a local partial span is gained when nothing is complete.
    counts = {6: (1, 2), 8: (1, 3)}
    assert gained_position_counts((6, 8), None, counts) == [(6, 1, 2), (8, 1, 3)]

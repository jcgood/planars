"""The shared reading of classes read by positive evidence
(planars/positive_evidence.py): keystone-agnostic spans (loose, and strict
in pieces around a gap), `both`, the keystone's own answers, tonosegmental's
associates + sponsors union, segmental's and tonal's rule kinds, and metrical's keystone-inherent positive-evidence
path (and the class's paths: a tab that fits none is an error).

Positions follow the Chichewa draft planar: subject 3, post-subject adverb 4,
neg 5, subject marker 6, tense-aspect 8, root (keystone) 10, final vowel 19.
"""
from __future__ import annotations

import pandas as pd
import pytest

from planars import segmental, tonal, tonosegmental
from planars.spans import (agnostic_loose_span, agnostic_strict_pieces,
                           extend_to_keystone, gained_position_counts)

K = 10


def _data(rows, criteria, keystone_answers):
    df = pd.DataFrame([{"Position_Number": p, "Element": e, **dict(zip(criteria, a))}
                       for p, e, a in rows])
    ks = pd.DataFrame([{"Position_Number": K, "Element": "KEYSTONE",
                        **dict(zip(criteria, keystone_answers))}])
    names = {p: f"v:p{p}" for p, _, _ in rows} | {K: "v:verbstem"}
    return df, K, names, list(criteria), ks


def test_agnostic_span_arithmetic():
    assert agnostic_loose_span(set()) is None
    assert agnostic_loose_span({6, 8}) == (6, 8)
    assert agnostic_strict_pieces(set()) == []
    assert agnostic_strict_pieces({6, 7, 8}) == [(6, 8)]
    assert agnostic_strict_pieces({3, 5, 6, 19}) == [(3, 3), (5, 6), (19, 19)]


def test_strict_pieces_pass_over_positions_with_no_evidence():
    assert agnostic_strict_pieces({5, 7, 8}, {6}) == [(5, 8)]
    assert agnostic_strict_pieces({5, 8}, {6}) == [(5, 5), (8, 8)]  # 7 is a gap
    assert agnostic_strict_pieces({5, 8}, {6, 7}) == [(5, 8)]


def test_na_is_passed_over_and_n_is_a_gap():
    # decisions.tsv, #347: na (transparent) is no evidence; n (opaque) a gap.
    rows = [(6, "a-", ("y",)), (7, "sa-", ("na",)), (8, "na-", ("y",)), (9, "mu-", ("n",)),
            (11, "-ul", ("y",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["passed_over_positions"] == [7]
    assert r["strict_partial_span"] == [(6, 8), (10, 11)]
    assert r["loose_partial_span"] == (6, 11)


def test_na_elements_are_left_out_of_a_complete_position():
    # Position 8 holds one element answered y and one na: complete, since
    # every element with evidence counts; its k of n leaves the na one out.
    rows = [(8, "na-", ("y",)), (8, "ma-", ("na",)), (9, "mu-", ("y",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert 8 in r["complete_positions"]
    assert r["position_counts"][8] == (1, 1)
    assert r["strict_complete_span"] == [(8, 10)]


def test_na_criterion_does_not_break_a_chain():
    # English flapping: an element answered (both, na, na) counts; n breaks.
    crit = ["flapping_left", "flapping_internal", "flapping_right"]
    rows = [(8, "x", ("both", "na", "na")), (9, "y", ("na", "na", "na")),
            (11, "z", ("y", "n", "na"))]
    r = segmental.derive(_data=_data(rows, crit, ("y", "y", "y")), strict=False)
    assert r["partial_positions"] == [8, 10]
    assert r["passed_over_positions"] == [9]
    assert r["strict_partial_span"] == [(8, 10)]


def test_tonosegmental_associates_na_is_passed_over_unless_a_sponsor():
    rows = [(8, "na-", ("na", "y")), (9, "mu-", ("na", "n")), (19, "-a", ("y", "n"))]
    r = tonosegmental.derive(_data=_data(rows, ["associates", "sponsors"], ("y", "n")), strict=False)
    assert r["passed_over_positions"] == [9]
    assert r["strict_partial_span"] == [(8, 10), (19, 19)]


def test_a_non_trigger_stays_in_its_positions_count():
    # Chichewa root-extension high tone (Jeff, 2026-12-30): the high-toned
    # extensions (reversive -uk 11, stative -ik/-ek 12, intensive 14) trigger
    # a high tone on the FV; the other extensions are transparent (applies na,
    # trigger n). Passed over where a position holds only those (13, 15-18),
    # but still in the k of n where a trigger shares the position, so 11 and
    # 14 are partial and 12 complete. The root takes no part (n).
    tt = lambda applies, trigger: (applies, trigger)  # noqa: E731
    rows = ([(11, e, tt("na", "y" if e == "-uk" else "n")) for e in ("-ul", "-ol", "-uk", "-ok")]
            + [(12, e, tt("na", "y")) for e in ("-ik", "-ek")]
            + [(13, "-an", tt("na", "n"))]
            + [(14, e, tt("na", "n")) for e in ("-its[CAUS]", "-ets[CAUS]")]
            + [(14, e, tt("na", "y")) for e in ("-its[INT]", "-ets[INT]")]
            + [(p, e, tt("na", "n")) for p, e in ((15, "-idw"), (16, "-il"), (17, "-an"), (18, "-idw"))]
            + [(19, e, tt("y", "n")) for e in ("-a", "-e")])
    r = tonal.derive(_data=_data(rows, ["applies", "trigger"], ("n", "n")), strict=False)
    assert r["path"] == "trigger-target"
    assert r["partial_positions"] == [11, 12, 14, 19]
    assert r["complete_positions"] == [12, 19]
    assert r["position_counts"][11] == (1, 4) and r["position_counts"][14] == (2, 4)
    assert r["passed_over_positions"] == [13, 15, 16, 17, 18]
    assert r["loose_partial_span"] == (11, 19)
    assert r["strict_partial_span"] == [(11, 19)]
    assert r["strict_complete_span"] == [(12, 12), (19, 19)]  # 14 is a gap for completeness


def test_extended_span_is_a_setting_not_a_result():
    assert extend_to_keystone((6, 8), K) == (6, 10)
    assert extend_to_keystone((9, 11), K) == (9, 11)
    assert extend_to_keystone(None, K) == (K, K)
    rows = [(6, "a-", ("y",)), (8, "na-", ("y",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    assert not any("extended" in key for key in r)


def test_hiatus_resolution_excludes_the_root():
    # Applies at the subject marker and tense-aspect only, the root answered
    # n: the domain is 6-8, without the root, and strict is in two pieces
    # (7 is a gap).
    rows = [(6, "a-", ("y",)), (8, "na-", ("y",)), (19, "-a", ("n",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    assert r["keystone_relation"] == "agnostic"
    assert r["loose_partial_span"] == (6, 8)
    assert r["loose_complete_span"] == (6, 8)
    assert r["strict_partial_span"] == [(6, 6), (8, 8)]


def test_a_domain_where_nothing_counts_has_no_span():
    rows = [(6, "a-", ("n",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    assert r["loose_partial_span"] is None
    assert r["strict_partial_span"] == []
    from planars import reports
    assert reports._span_rows("segmental", "x", r, "nyan1308") == []


def test_span_rows_for_strict_pieces():
    from planars import reports
    rows = [(6, "a-", ("y",)), (8, "na-", ("y",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    out = {row["Span_Key"]: row for row in reports._span_rows("segmental", "hiatus", r, "nyan1308")}
    assert out["strict_partial_span_piece1"]["Test_Labels"] == "seg strict partial piece 1"
    assert (out["strict_partial_span_piece2"]["Left_Edge"],
            out["strict_partial_span_piece2"]["Right_Edge"]) == (8, 8)
    assert out["strict_partial_span_piece1"]["Position_Basis"] == "partial"
    assert out["strict_complete_span_piece1"]["Position_Basis"] == "complete"
    assert out["loose_partial_span"]["Left_Edge"] == 6
    assert not any("_Base_Key" in row for row in out.values())


def test_agnostic_context_spans_come_from_the_process_own_positions_with_ties():
    # Hiatus resolution, the root n: the process's own positions are 6 and 8.
    # The bare form (root only) has neither, so the smallest forms add one
    # position each: two tied forms, two minimal rows (Jeff, 2026-12-30).
    from planars import reports
    from planars.contexts import parse_contexts
    rows = [(6, "a-", ("y",)), (8, "na-", ("y",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    contexts = parse_contexts({"bare": {"possible": "all", "obligatory": ["v:verbstem"]}},
                              {"v:p6": 6, "v:p8": 8, "v:verbstem": K})
    out = {row["Test_Labels"]: (row["Left_Edge"], row["Right_Edge"])
           for row in reports._context_rows("segmental", "hiatus", r, "nyan1308", contexts)}
    assert out == {"seg bare minimal with v:p6": (6, 6), "seg bare minimal with v:p8": (8, 8),
                   "seg bare maximal": (6, 8)}


def test_no_context_rows_where_the_process_cannot_apply():
    from planars import reports
    from planars.contexts import parse_contexts
    rows = [(6, "a-", ("y",)), (8, "na-", ("n",))]
    r = segmental.derive(_data=_data(rows, ["applies"], ("n",)), strict=False)
    contexts = parse_contexts({"bare": {"possible": ["v:verbstem", "v:p8"],
                                        "obligatory": ["v:verbstem"]}},
                              {"v:p6": 6, "v:p8": 8, "v:verbstem": K})
    assert reports._context_rows("segmental", "hiatus", r, "nyan1308", contexts) == []


def test_tone_doubling_minimal_form_must_hold_a_trigger():
    # Tone doubling on tonal's trigger-target path: the imperative's
    # obligatory root and final vowel hold no high tone to double, so the
    # smallest form adds the high-toned object marker: 9-19, not 10-19.
    from planars import reports
    from planars.contexts import parse_contexts
    rows = [(9, "mu-", ("y", "both")), (11, "-ul", ("y", "n")), (19, "-a", ("y", "n")),
            (20, "-ni", ("n", "n"))]
    r = tonal.derive(_data=_data(rows, ["applies", "trigger"], ("y", "n")), strict=False)
    assert r["path"] == "trigger-target"
    names = {"v:p9": 9, "v:verbstem": K, "v:p11": 11, "v:p19": 19, "v:p20": 20}
    contexts = parse_contexts({"imp": {"possible": ["v:p9", "v:verbstem", "v:p11", "v:p19", "v:p20"],
                                       "obligatory": ["v:verbstem", "v:p19"]}}, names)
    out = {row["Test_Labels"]: (row["Left_Edge"], row["Right_Edge"])
           for row in reports._context_rows("tonal", "tone_doubling", r, "nyan1308", contexts)}
    assert out == {"tonal imp minimal": (9, 19), "tonal imp maximal": (9, 19)}


def test_tonal_tab_that_fits_no_path_is_an_error():
    # target + trigger was tonal's trigger-target coding until 2026-12-31,
    # when target became applies: such a tab now fits no path.
    rows = [(9, "mu-", ("y", "y"))]
    with pytest.raises(ValueError, match="fits no path|more than one path"):
        tonal.derive(_data=_data(rows, ["target", "trigger"], ("y", "n")), strict=False)


def test_segmental_tab_that_fits_no_path_is_an_error():
    # trigger and environment together are neither kind of rule.
    rows = [(9, "mu-", ("y", "y", "y"))]
    with pytest.raises(ValueError, match="fits no path"):
        segmental.derive(_data=_data(rows, ["trigger", "environment", "applies"], ("y", "n", "n")),
                         strict=False)


def _context_spans(cls, construction, result, names, possible, obligatory):
    from planars import reports
    from planars.contexts import parse_contexts
    contexts = parse_contexts({"c": {"possible": possible, "obligatory": obligatory}}, names)
    return {row["Test_Labels"]: (row["Left_Edge"], row["Right_Edge"])
            for row in reports._context_rows(cls, construction, result, "nyan1308", contexts)}


def test_vowel_harmony_minimal_form_holds_an_extension():
    # Trigger-target: the root triggers (applies n: it does not change), the
    # extensions undergo it. The nonimperative's obligatory SM, root and FV
    # hold no undergoer, so the smallest form adds one extension, either one
    # (tied forms, a minimal span each): 10-11 and 10-12, never 10-10 (the old
    # reading, from the obligatory positions that count).
    rows = [(6, "a-", ("n", "n")), (11, "-ul", ("n", "y")), (12, "-ik", ("n", "y")),
            (19, "-a", ("n", "n"))]
    r = segmental.derive(_data=_data(rows, ["trigger", "applies"], ("y", "n")), strict=False)
    assert r["path"] == "trigger-target"
    assert r["loose_partial_span"] == (10, 12)
    names = {"v:p6": 6, "v:verbstem": K, "v:p11": 11, "v:p12": 12, "v:p19": 19}
    out = _context_spans("segmental", "vowel_harmony", r, names, "all",
                         ["v:p6", "v:verbstem", "v:p19"])
    assert out == {"seg c minimal with v:p11": (10, 11), "seg c minimal with v:p12": (10, 12),
                   "seg c maximal": (10, 12)}


def test_hiatus_minimal_form_holds_its_environment():
    # Environment-target: the SM's vowel glides (applies y) before a
    # vowel-initial tense-aspect marker (environment y); the root takes no
    # part. The smallest nonimperative form adds the marker: 6-8, not 6-6.
    rows = [(5, "si-", ("n", "n")), (6, "a-", ("n", "y")), (8, "a-", ("y", "n")),
            (19, "-a", ("n", "n"))]
    r = segmental.derive(_data=_data(rows, ["environment", "applies"], ("n", "n")), strict=False)
    assert r["path"] == "environment-target"
    assert r["loose_partial_span"] == (6, 8)
    names = {"v:p5": 5, "v:p6": 6, "v:p8": 8, "v:verbstem": K, "v:p19": 19}
    out = _context_spans("segmental", "hiatus_glide", r, names, "all",
                         ["v:p6", "v:verbstem", "v:p19"])
    assert out == {"seg c minimal": (6, 8), "seg c maximal": (6, 8)}


def test_mutual_environment_needs_two_environment_elements():
    # Glide insertion: both sides are environment and neither changes (every
    # applies n), so the smallest form holds two environment elements.
    rows = [(6, "a-", ("y", "n")), (8, "a-", ("y", "n")), (19, "-a", ("n", "n"))]
    r = segmental.derive(_data=_data(rows, ["environment", "applies"], ("n", "n")), strict=False)
    assert r["loose_partial_span"] == (6, 8)
    names = {"v:p6": 6, "v:p8": 8, "v:verbstem": K, "v:p19": 19}
    out = _context_spans("segmental", "glide_insertion", r, names, "all",
                         ["v:p6", "v:verbstem", "v:p19"])
    assert out == {"seg c minimal": (6, 8), "seg c maximal": (6, 8)}


def test_a_transparent_non_conditioner_is_passed_over_and_counted():
    # applies na and not the trigger: passed over by the strict span, and
    # still in its position's k of n (its trigger n is evidence).
    rows = [(11, "-ul", ("n", "y")), (12, "-an", ("n", "na")), (13, "-ik", ("n", "y"))]
    r = segmental.derive(_data=_data(rows, ["trigger", "applies"], ("y", "n")), strict=False)
    assert r["passed_over_positions"] == [12]
    assert r["position_counts"][12] == (0, 1)
    assert r["strict_partial_span"] == [(10, 13)]


def test_both_subject_across_a_gap():
    # Tone doubling: subject both, adverb at 4 n. The strict span is in two
    # pieces around the gap, the loose span bridges it.
    rows = [(3, "NP", ("both",)), (4, "AD-S", ("n",)), (5, "si-", ("y",)),
            (6, "a-", ("y",)), (7, "sa-", ("y",)), (8, "na-", ("y",)), (9, "mu-", ("y",)),
            (11, "-ul", ("y",)), (12, "-ik", ("y",)), (13, "-an", ("y",)), (14, "-its", ("y",)),
            (15, "-idw", ("y",)), (16, "-il", ("y",)), (17, "-an", ("y",)), (18, "-idw", ("y",)),
            (19, "-a", ("y",))]
    r = tonal.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["strict_partial_span"] == [(3, 3), (5, 19)]
    assert r["loose_partial_span"] == (3, 19)


def test_keystone_answer_counts():
    # Root + extension high tone, the root answered y: 10-11.
    rows = [(9, "mu-", ("n",)), (11, "-ul", ("y",))]
    r = tonal.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["loose_partial_span"] == (10, 11)
    assert r["strict_partial_span"] == [(10, 11)]
    assert 10 in r["partial_positions"]


def test_tonosegmental_union_of_associates_and_sponsors():
    # Sponsor at tense-aspect 8, the melody associates with the root and the
    # final vowel: the domain covers both, though the OM at 9 is neither.
    rows = [(8, "na-", ("n", "y")), (9, "mu-", ("n", "n")), (19, "-a", ("y", "n"))]
    r = tonosegmental.derive(_data=_data(rows, ["associates", "sponsors"], ("y", "n")), strict=False)
    assert r["loose_partial_span"] == (8, 19)
    assert r["strict_partial_span"] == [(8, 8), (10, 10), (19, 19)]


def test_metrical_positive_evidence_path_is_keystone_inherent():
    # Penultimate lengthening: subject both across the adverb at 4.
    from planars import metrical
    rows = [(3, "NP", ("both",)), (4, "AD-S", ("n",)), (5, "si-", ("y",)),
            (6, "a-", ("y",)), (7, "sa-", ("y",)), (8, "na-", ("y",)), (9, "mu-", ("y",))]
    r = metrical.derive(_data=_data(rows, ["applies"], ("y",)), strict=False)
    assert r["path"] == "positive-evidence"
    assert r["keystone_relation"] == "inherent"
    assert r["strict_partial_span"] == (5, K)
    assert r["loose_partial_span"] == (3, K)


@pytest.mark.parametrize("criteria", [
    ["accented", "obligatory"],                 # some of the blocked-span criteria
    [],                                         # no criteria
    ["left-interaction"],                       # an optional criterion alone
    ["applies", "accented", "obligatory", "independence"],  # both paths' criteria
    ["mystery"],                                # a criterion no path reads
])
def test_a_metrical_tab_that_fits_no_path_is_an_error(criteria):
    from planars import metrical
    rows = [(9, "mu-", tuple("y" for _ in criteria))]
    with pytest.raises(ValueError, match="fits no path|no criterion columns"):
        metrical.derive(_data=_data(rows, criteria, tuple("y" for _ in criteria)), strict=False)


def test_metrical_blocked_span_path_takes_the_interaction_criteria():
    from planars.schema_values import class_path_of
    assert class_path_of("metrical", ["accented", "obligatory", "independence",
                                      "left-interaction", "right-interaction"]) == "blocked-span"
    assert class_path_of("metrical", ["counts_toward_minimum"]) == "positive-evidence"


def test_loose_partial_with_no_complete_counterpart():
    # Every position of an agnostic loose partial span is gained when nothing is complete.
    counts = {6: (1, 2), 8: (1, 3)}
    assert gained_position_counts((6, 8), None, counts) == [(6, 1, 2), (8, 1, 3)]


def test_strict_piece_weighed_against_complete_pieces():
    counts = {5: (2, 2), 6: (1, 2), 7: (2, 2)}
    assert gained_position_counts((5, 7), [(5, 5), (7, 7)], counts) == [(6, 1, 2)]


def test_keystone_relation_has_no_default():
    from planars import schema_values
    with pytest.raises(KeyError):
        schema_values.keystone_relation("no_such_class")
    assert schema_values.keystone_relation("ciscategorial") == "inherent"
    assert schema_values.keystone_relation("biuniqueness_deviations") == "agnostic"
    assert schema_values.keystone_relation("repair") == "[NEEDS REVIEW]"


def test_needs_review_class_gives_no_span_rows():
    from planars import reports
    r = {"strict_complete_span": (5, 10), "loose_complete_span": (5, 10),
         "strict_partial_span": (5, 10), "loose_partial_span": (5, 10)}
    assert reports._CLASS_HANDLERS["repair"][1](r, "synth0001") == []

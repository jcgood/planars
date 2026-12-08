"""The annotation checker's breaks in a span (coding/annotation_checks.py, #338)."""
from coding.annotation_checks import RUN, span_breaks
from planars.schema_values import KEYSTONE_NAME

HEADER = ["Element", "Position_Name", "Position_Number", "crit", "Source", "Comments"]
YN = {"crit": ["y", "n"]}


def _tab(answers, keystone_at=None):
    """One element per position, numbered from 1; a keystone row inserted at
    ``keystone_at`` if given."""
    rows = [HEADER]
    for pos, a in enumerate(answers, start=1):
        if pos == keystone_at:
            rows.append(["stem", KEYSTONE_NAME, str(pos), "na", "", ""])
        else:
            rows.append([f"e{pos}", f"p:{pos}", str(pos), a, "", ""])
    return rows


def test_run_is_two():
    # The tests below are written for runs of two; the docstring explains why.
    assert RUN == 2


def test_hole_in_a_run_is_flagged():
    found = span_breaks(_tab("yynyy"), ["crit"], YN, "general")
    assert [(f.position, f.value, f.neighbour_value) for f in found] == [(3, "n", "y")]
    assert found[0].rows == ((4, "e3"),)
    assert "position 3" in found[0].line()


def test_alternation_is_not_flagged():
    assert span_breaks(_tab("ynyny"), ["crit"], YN, "general") == []


def test_edges_and_short_runs_are_not_flagged():
    assert span_breaks(_tab("nyyyy"), ["crit"], YN, "general") == []
    assert span_breaks(_tab("ynyy"), ["crit"], YN, "general") == []


def test_keystone_is_passed_over():
    # positions 1 2 [keystone 3] 4 5 6: the hole at 4 has 1, 2 on its left.
    found = span_breaks(_tab("yy?nyy", keystone_at=3), ["crit"], YN, "general")
    assert [f.position for f in found] == [4]


def test_blank_unknown_and_partial_positions_neither_flag_nor_count():
    assert span_breaks(_tab("yy" + " " + "yy"), ["crit"], YN, "general") == []
    rows = _tab("yyny" + "y")
    rows[2][3] = "unknown"          # position 2 no longer has a value
    assert span_breaks(rows, ["crit"], YN, "general") == []
    rows = _tab("yynyy")
    rows.append(["e3b", "p:3", "3", "y", "", ""])   # position 3 now partial
    assert span_breaks(rows, ["crit"], YN, "general") == []


def test_whole_position_with_several_elements_is_flagged_once():
    rows = _tab("yynyy")
    rows.append(["e3b", "p:3", "3", "n", "", ""])
    found = span_breaks(rows, ["crit"], YN, "general")
    assert len(found) == 1 and found[0].rows == ((4, "e3"), (7, "e3b"))


def test_position_number_criteria_are_not_checked():
    values = {"crit": ["<position_number>", "n"]}
    assert span_breaks(_tab("yynyy"), ["crit"], values, "general") == []

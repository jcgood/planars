"""The annotation checker: answers that are probably wrong, worth a second look.

Like a spell-checker it only points; it never changes an answer, and nothing
it finds is an error or counts against a tab. Design: "An annotation
checker" in ``docs/claude-assisted-annotation-design.md`` (#338).
``validate-coding`` runs it on each tab it checks and prints what it finds.

One check so far, **breaks in a span** (``span_breaks``). A criterion's
answers usually change only a few times along the planar, so a position
that differs from the positions on both sides of it, where those all agree,
would put a hole in the span. For each criterion of an element-row tab:

- a position *has a value* when every one of its elements has that same
  answer and it is an ordinary answer (not blank, and not one of the
  values every criterion accepts, ``always_allowed_values``: unknown, not
  applicable). A position whose elements differ (a partial position) never
  has a value: it neither is flagged nor counts as a neighbour.
- a position is flagged when it has a value, and the ``RUN`` nearest
  positions on each side all have one other, same value.
- neighbours are the next positions that have rows in the tab; the keystone
  is passed over, since every span runs through it.
- free-entry criteria and criteria answered with position numbers are not
  checked, and nor are pair-row and keyed-row tabs (they have no positions
  in a row).

``RUN`` is 2, not 1: English has stretches where single positions take
turns (auxiliary, adverb, *not*, adverb, auxiliary ...), and with ``RUN = 1``
those alternations were most of the 98 flags; with 2 there are 14.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from planars.schema_values import ELEMENT_ROW_COLUMNS, is_keystone

from .schemas import free_entry_kind, load_diagnostic_criteria, placeholder

# How many neighbouring positions on each side must agree (see the docstring).
RUN = 2

_ALWAYS_ALLOWED = {v.lower() for v in load_diagnostic_criteria()["always_allowed_values"]}
_POSITION_NUMBER = placeholder("position_number")


@dataclass(frozen=True)
class SecondLook:
    """One position worth a second look, in one criterion of one tab."""
    construction: str
    criterion: str
    position: int
    position_name: str
    value: str
    neighbour_value: str
    rows: Tuple[Tuple[int, str], ...]     # (sheet row number, element)

    def line(self) -> str:
        """One plain line saying what looks odd."""
        elements = ", ".join(e for _, e in self.rows)
        row_nums = ", ".join(str(n) for n, _ in self.rows)
        rows = f"row {row_nums}" if len(self.rows) == 1 else f"rows {row_nums}"
        return (f"{self.construction}, {self.criterion}: position {self.position} "
                f"{self.position_name} ({elements}; {rows}) is '{self.value}', but the "
                f"{RUN} positions on each side are all '{self.neighbour_value}'")


def _checked(values: Optional[List[str]]) -> bool:
    """Whether a criterion's answers can be compared along the planar."""
    if not values or free_entry_kind(values):
        return False
    return _POSITION_NUMBER not in {v.lower() for v in values}


def span_breaks(rows: List[List[str]], params: List[str],
                values: Dict[str, List[str]], construction: str) -> List[SecondLook]:
    """Positions whose answer breaks a run of agreeing neighbours.

    ``rows`` is an element-row tab, header first (as ``validate_coding``
    reads it); ``params`` and ``values`` are the tab's criteria and what
    each allows. Rows whose Position_Number is not a number are left to
    the validator, which reports them.
    """
    if not rows:
        return []
    header = rows[0]
    col = {name: i for i, name in enumerate(header)}
    if not set(ELEMENT_ROW_COLUMNS) <= col.keys():
        return []

    def cell(row: List[str], name: str) -> str:
        i = col[name]
        return row[i].strip() if i < len(row) else ""

    found: List[SecondLook] = []
    for param in params:
        if param not in col or not _checked(values.get(param)):
            continue
        by_pos: Dict[int, List[Tuple[int, str, str]]] = defaultdict(list)
        names: Dict[int, str] = {}
        for row_num, row in enumerate(rows[1:], start=2):
            if is_keystone(cell(row, "Position_Name")):
                continue
            try:
                pos = int(float(cell(row, "Position_Number")))
            except ValueError:
                continue
            by_pos[pos].append((row_num, cell(row, "Element"), cell(row, param).lower()))
            names.setdefault(pos, cell(row, "Position_Name"))

        def value_of(pos: int) -> Optional[str]:
            answers = {v for _, _, v in by_pos[pos]}
            if len(answers) != 1:
                return None
            v = answers.pop()
            return v if v and v not in _ALWAYS_ALLOWED else None

        order = sorted(by_pos)
        for i, pos in enumerate(order):
            v = value_of(pos)
            if v is None or i < RUN or i + RUN >= len(order):
                continue
            around = {value_of(q) for q in order[i - RUN:i] + order[i + 1:i + 1 + RUN]}
            if len(around) == 1 and None not in around and v not in around:
                found.append(SecondLook(
                    construction, param, pos, names[pos], v, around.pop(),
                    tuple((n, e) for n, e, _ in by_pos[pos])))
    return found

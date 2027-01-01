"""Cells that refer to planar positions: reading them and renumbering them.

Some criteria take positions as their answer:

- conditioned_by (biuniqueness_deviations, ``<position_names>``): each
  position written by its number (``31``) or its name (``v:verbinflection``),
  several separated by commas; numbers are what annotators see in the planar
  and are quicker to type (Jeff, 2026-10-22).
- co_exponents (``<co_exponent_sets>``): pieces ``form@position``, the
  position again by number or name; read by planars/co_exponent_sets.py,
  renumbered here.
- dependent-on-left/right (free_occurrence, ``<position_number>``): position
  numbers only, several separated by commas meaning "any one of these is
  enough" (``8, 12, 30``). ``&`` is kept for "all of these" and refused until
  that is needed, so no cell typed now can be read either way. ``|`` is
  refused with what to type instead. (#318 chose ``|`` for "any", 2026-10-22,
  keeping the comma for "all"; Jeff changed it 2026-12-29: annotators type
  commas, Adam did, nobody ever typed ``|``, and Example cells already use
  ``|`` between example sentences.) ``position_numbers`` reads such a cell.

A number only means something against the planar it was typed with, so two
things live here, used by everything that reads or rewrites such a cell:

- ``as_names``: the positions a cell names, numbers turned into names with the
  current planar. What the tooling builds from a cell (a morpheme label, a
  span) uses names, which no renumbering changes.
- ``renumber``: a cell rewritten from one numbering to another, matched by
  position name. sync-planar runs it on every class sheet when the planar's
  numbers shift, so a typed ``31`` becomes ``32`` when a position is inserted
  before it. A number whose position is gone is left as typed and reported.

A number is a whole item of the cell (between commas or semicolons) or the
position after ``@`` in a co-exponent piece (``-ing@31``,
planars/co_exponent_sets.py). The ``1`` in ``v:neg1`` is part of a name, and
a digit inside a form or morpheme label (``i-[4/9]@v:sm``) is never a number.
"""
from __future__ import annotations

import re
from typing import List, Mapping, Tuple

_NUMBER = re.compile(r"(?:^|(?<=[,;@]))(\s*)(\d+)(?=\s*(?:$|[,;]))")


def split_positions(cell) -> List[str]:
    """The comma-separated items of a cell, stripped; blank for an empty cell."""
    return [p.strip() for p in str(cell or "").split(",") if p.strip()]


# Separates the positions of a <position_number> cell: any one is enough.
ANY_OF = ","
# Kept for "all of these" (not yet supported), and the old "any" separator.
ALL_OF = "&"
_OLD_ANY_OF = "|"

# What a <position_number> cell may hold instead of positions
# (diagnostic_criteria.yaml always_allowed_values, plus blank).
_NO_POSITIONS = {"", "na", "?"}


def position_numbers(cell) -> Tuple[List[int], List[str]]:
    """(position numbers, what is wrong) for a ``<position_number>`` cell.

    ``8, 12, 30`` gives ``[8, 12, 30]``; blank, ``na`` and ``?`` give no
    numbers. Anything else that is not a number is reported, never guessed
    at: ``&`` (all of these) is not supported yet, and ``|`` is reported
    with what to type instead."""
    text = str(cell or "").strip()
    if text.lower() in _NO_POSITIONS:
        return [], []
    if ALL_OF in text:
        return [], [f"{ALL_OF} (all of these positions) is not supported yet: "
                    f"use commas if any one of them is enough, or say in Comments "
                    f"that all are needed"]
    if _OLD_ANY_OF in text:
        fixed = ", ".join(p.strip() for p in text.split(_OLD_ANY_OF))
        return [], [f"write {fixed}: commas between positions mean any one of them is enough"]
    numbers: List[int] = []
    bad: List[str] = []
    for item in text.split(ANY_OF):
        item = item.strip()
        if item.isdigit():
            numbers.append(int(item))
        else:
            bad.append(item or "(empty)")
    if bad:
        return [], [f"not a position number: {', '.join(bad)}"]
    return numbers, []


def as_names(cell, number_to_name: Mapping[int, str]) -> Tuple[List[str], List[str]]:
    """(position names, items that are no position) for a cell's items, in
    order. An item is a position if it is a name in ``number_to_name`` or a
    number it holds; a number is given as its name."""
    known = set(number_to_name.values())
    names: List[str] = []
    unknown: List[str] = []
    for item in split_positions(cell):
        if item in known:
            names.append(item)
        elif item.isdigit() and int(item) in number_to_name:
            names.append(number_to_name[int(item)])
        else:
            unknown.append(item)
    return names, unknown


def renumber(cell, old_number_to_name: Mapping[int, str],
             new_name_to_number: Mapping[str, int]) -> Tuple[str, List[int]]:
    """``cell`` with each number rewritten from the old numbering to the new,
    matched by position name, and the numbers that could not be (their
    position is not in the new planar, or was never in the old one). Those,
    names and anything else are left exactly as typed."""
    unresolved: List[int] = []

    def swap(m: "re.Match") -> str:
        n = int(m.group(2))
        name = old_number_to_name.get(n)
        if name is None or name not in new_name_to_number:
            unresolved.append(n)
            return m.group(0)
        return m.group(1) + str(new_name_to_number[name])

    return _NUMBER.sub(swap, str(cell or "")), unresolved

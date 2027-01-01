"""Co-exponent sets: the forms that express one meaning together (#254, #362).

A co-exponent set is identified by its pieces, each a form at a planar
position: English *be* at v:progressive with *-ing* at v:verbinflection;
Chichewa's doubled *-an* at v:recp1 and v:recp2; the negative past *si-*,
*na-*, *-e*. Two entries with the same pieces are one set, so one morpheme
and one extended-exponence domain, however they were entered (Jeff,
2027-01-01: the earlier notation named only positions and was filled in from
each side, so every domain was counted twice, and a position holding several
forms could not say which one was meant).

**How a set is written** (biuniqueness_deviations' ``co_exponents``, value
kind ``<co_exponent_sets>``). A set is entered once, on the elements-tab row
of its leftmost piece, naming its other pieces; every other piece's cell is
blank. Each piece is ``form@position``: the form as the planar lists it, with
or without its morpheme label (``na-`` is enough when only one form at that
position is ``na-``; ``ku-[PROG]`` when two are); the position by name or
number. Pieces are separated by commas, sets by semicolons, for a form that
is the leftmost piece of more than one set:

    si-'s row:  na-@v:tamp, -e@v:fv
    be at 3:    -ing@31; -ed@31

Everything that reads, checks or rewrites such a cell calls this module:
``read_cell`` (the sets a row's cell gives, and what is wrong with it),
``label`` / ``pieces_of_label`` (a set's morpheme label on the morphemes tab
and back), ``rename_cell`` / ``rename_label`` (restructure-sheets' position
and element renames). sync-planar renumbers the numbers after ``@`` with
``planars.position_cells.renumber``, which touches no digit inside a form or
morpheme label.
"""
from __future__ import annotations

from typing import List, Mapping, Optional, Sequence, Tuple

from planars.elements import element_form, morpheme_label, wrap_element

SET_SEP = ";"
PIECE_SEP = ","
AT = "@"
LABEL_SEP = " + "

# A piece: (position name, element as the sheets show it, e.g. "[na-][PST]").
Piece = Tuple[str, str]


def _bare(element: str) -> str:
    """The form without its morpheme label or brackets: ``[na-][PST]`` -> ``na-``."""
    return element_form(wrap_element(element)).strip("[]")


def split_cell(cell) -> Tuple[List[List[Tuple[str, str]]], List[str]]:
    """The cell's sets as typed, each a list of (form, position) texts, and
    syntax problems. A blank cell gives no sets."""
    sets: List[List[Tuple[str, str]]] = []
    problems: List[str] = []
    for chunk in str(cell or "").split(SET_SEP):
        items = [p.strip() for p in chunk.split(PIECE_SEP) if p.strip()]
        if not items:
            continue  # a blank cell, or a stray semicolon
        pieces = []
        for item in items:
            if item.count(AT) != 1:
                problems.append(f"'{item}' is not form@position (e.g. -ing@v:verbinflection)")
                continue
            form, pos = (s.strip() for s in item.split(AT))
            if not form or not pos:
                problems.append(f"'{item}' is not form@position (e.g. -ing@v:verbinflection)")
                continue
            pieces.append((form, pos))
        if pieces:
            sets.append(pieces)
    return sets, problems


def resolve_piece(form: str, pos: str, elements_at: Mapping[str, Sequence[str]],
                  number_to_name: Mapping[int, str]) -> Tuple[Optional[Piece], Optional[str]]:
    """(piece, None), or (None, what is wrong), for one typed piece."""
    name = pos if pos in elements_at else (
        number_to_name.get(int(pos)) if pos.isdigit() else None)
    if name is None:
        return None, f"{pos} is not a position in the planar"
    listed = [wrap_element(e) for e in elements_at.get(name, [])]
    wanted = wrap_element(form)
    if wanted in listed:
        return (name, wanted), None
    if morpheme_label(form) is None:
        same = [e for e in listed if _bare(e) == _bare(form)]
        if len(same) == 1:
            return (name, same[0]), None
        if same:
            return None, (f"{form} at {name} could be {' or '.join(same)}: "
                          f"write the morpheme label")
    return None, f"{form} is not listed at {name}"


def read_cell(cell, row_element: str, row_position: str,
              elements_at: Mapping[str, Sequence[str]],
              position_order: Mapping[str, int]) -> Tuple[List[Tuple[Piece, ...]], List[str]]:
    """The co-exponent sets one elements-tab row's cell gives, each with the
    row's own piece, in planar order; and what is wrong with the cell.

    ``elements_at`` is {position name: elements listed there}; ``position_order``
    {position name: number}. A set with a problem is left out. The row must be
    its set's leftmost piece: a piece at or left of the row's position is a
    problem, naming the row the set belongs on."""
    number_to_name = {n: name for name, n in position_order.items()}
    own: Piece = (row_position, wrap_element(row_element))
    raw_sets, problems = split_cell(cell)
    sets: List[Tuple[Piece, ...]] = []
    for raw in raw_sets:
        pieces: List[Piece] = [own]
        ok = True
        for form, pos in raw:
            piece, problem = resolve_piece(form, pos, elements_at, number_to_name)
            if problem:
                problems.append(problem)
                ok = False
                continue
            if piece in pieces:
                problems.append(f"{form}@{pos} is named twice in one set"
                                if piece != own else
                                f"{form}@{pos} is this row's own form: name only the other pieces")
                ok = False
                continue
            if position_order.get(piece[0], 0) <= position_order.get(row_position, 0):
                leftmost = min([own, piece], key=lambda p: (position_order.get(p[0], 0), p[1]))
                problems.append(
                    f"{piece[1]} at {piece[0]} is not to the right of this row: enter the "
                    f"set once, on its leftmost piece's row ({leftmost[1]} at {leftmost[0]})")
                ok = False
                continue
            pieces.append(piece)
        if not ok:
            continue
        ordered = tuple(sorted(pieces, key=lambda p: (position_order.get(p[0], 0), p[1])))
        if ordered in sets:
            problems.append(f"the set {label(ordered)} is entered twice")
            continue
        sets.append(ordered)
    return sets, problems


def label(pieces: Sequence[Piece]) -> str:
    """A set's morpheme label, its pieces in the order given (planar order
    from read_cell): ``[si-][NEG]@v:neg1 + [na-][PST]@v:tamp + [-e]@v:fv``.
    Positions by name, so no renumbering changes it."""
    return LABEL_SEP.join(f"{element}{AT}{pos}" for pos, element in pieces)


def pieces_of_label(text: str) -> Optional[List[Piece]]:
    """The pieces of a label ``label`` made, or None if ``text`` is not one."""
    parts = [p.strip() for p in str(text).split(LABEL_SEP)]
    if len(parts) < 2 or any(p.count(AT) != 1 for p in parts):
        return None
    return [(pos.strip(), element.strip()) for element, pos in (p.split(AT) for p in parts)]


def rename_label(text: str, position_renames: Mapping[str, str],
                 element_renames: Mapping[str, str]) -> str:
    """A set's label with position and element renames applied; any other
    text unchanged."""
    pieces = pieces_of_label(text)
    if pieces is None:
        return text
    return label([(position_renames.get(pos, pos), element_renames.get(el, el))
                  for pos, el in pieces])


def rename_cell(cell, position_renames: Mapping[str, str],
                element_renames: Mapping[str, str]) -> str:
    """A ``co_exponents`` cell with position and element renames applied to
    its pieces, spacing normalised; a cell that cannot be read is returned as
    typed (validate-coding reports it)."""
    raw_sets, problems = split_cell(cell)
    if problems or not raw_sets:
        return str(cell or "")
    out = []
    for raw in raw_sets:
        pieces = []
        for form, pos in raw:
            new_form = element_renames.get(wrap_element(form))
            pieces.append(f"{new_form or form}{AT}{position_renames.get(pos, pos)}")
        out.append(f"{PIECE_SEP} ".join(pieces))
    return f"{SET_SEP} ".join(out)

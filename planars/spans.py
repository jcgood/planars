"""Span arithmetic shared by every analysis module.

``strict_span`` (contiguous from the keystone, no gaps), ``loose_span`` (to
the farthest in-span position on each side), ``blocked_span`` (up to the
first blocking position), ``position_sets_from_element_mask`` (partial and
complete positions from a per-element yes/no, with each position's *k of n*),
``gained_position_counts`` (the positions a partial span gains over its
complete counterpart, with their k of n), ``agnostic_loose_span`` and
``agnostic_strict_pieces`` (a keystone-agnostic class's spans, read from its
counting positions alone; the strict span passes over a position with no
evidence, and breaks only at a gap), ``extend_to_keystone`` (the comparison setting;
no result calls it), ``positive_evidence_spans`` (the position sets and the
four spans of a class read by positive evidence, inherent or agnostic) and
``fmt_span`` / ``fmt_pieces`` (spans as text). The terms themselves are
defined in ``schemas/terms.yaml``.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

import pandas as pd

from planars.schema_values import KEYSTONE_AGNOSTIC, KEYSTONE_INHERENT


def blocked_span(
    all_positions: Set[int],
    blocked_positions: Set[int],
    keystone_pos: int,
) -> Tuple[int, int]:
    """Expand from keystone through all positions, stopping just before any blocked position.

    The blocked position is excluded from the span. Used for stress domains where
    the edge is defined by the first position containing a boundary-triggering element,
    rather than by positions that count toward the span.

    Walking outward from the keystone in each direction, we include each successive
    position until we reach one in blocked_positions — at which point we stop and
    exclude that position (and everything beyond it). The keystone itself is always
    included regardless of whether it is in blocked_positions.

    Args:
        all_positions: all position numbers in the data (excluding keystone).
        blocked_positions: positions that trigger a domain boundary.
        keystone_pos: position number of the keystone (v:verbstem).

    Returns:
        (left_edge, right_edge) position numbers of the span.
    """
    left = right = keystone_pos

    # Walk leftward from keystone; stop before the first blocked position.
    for pos in sorted([p for p in all_positions if p < keystone_pos], reverse=True):
        if pos in blocked_positions:
            break
        left = pos

    # Walk rightward from keystone; stop before the first blocked position.
    for pos in sorted([p for p in all_positions if p > keystone_pos]):
        if pos in blocked_positions:
            break
        right = pos

    return left, right


def fmt_span(span: Optional[Tuple[int, int]], pos_to_name: Dict[int, str]) -> str:
    """Format a (left, right) span as a human-readable string with position names.

    Args:
        span: (left_edge, right_edge) position number pair, or None for a
            keystone-agnostic span with no counting position.
        pos_to_name: mapping from position number to position name.

    Returns:
        A string like "positions 3–7  (det:article → v:verbstem)".
    """
    if span is None:
        return "none (no position counts toward the span)"
    l, r = span
    return f"positions {l}\u2013{r}  ({pos_to_name.get(l, '?')} \u2192 {pos_to_name.get(r, '?')})"


def fmt_pieces(pieces: List[Tuple[int, int]], pos_to_name: Dict[int, str]) -> str:
    """A keystone-agnostic strict span (its pieces) as text: one piece as
    fmt_span gives it, several joined with " + "."""
    if not pieces:
        return fmt_span(None, pos_to_name)
    return " + ".join(fmt_span(piece, pos_to_name) for piece in pieces)


def strict_span(span_positions: Set[int], keystone_pos: int) -> Tuple[int, int]:
    """Contiguous (no gaps) expansion from keystone.

    Extends left and right from the keystone only while adjacent positions are in
    span_positions. The first gap on either side halts expansion in that direction.
    The keystone itself is always included even if it is not in span_positions.

    Args:
        span_positions: position numbers that count toward the span.
        keystone_pos: position number of the keystone (v:verbstem).

    Returns:
        (left_edge, right_edge) position numbers of the span.
    """
    left = right = keystone_pos
    while (left - 1) in span_positions:
        left -= 1
    while (right + 1) in span_positions:
        right += 1
    return left, right


def loose_span(span_positions: Set[int], keystone_pos: int) -> Tuple[int, int]:
    """Non-contiguous (gaps allowed) expansion from keystone.

    Extends to the farthest in-span position on each side, regardless of
    whether intermediate positions are in span_positions. The keystone is always
    included.

    Args:
        span_positions: position numbers that count toward the span.
        keystone_pos: position number of the keystone (v:verbstem).

    Returns:
        (left_edge, right_edge) position numbers of the span.
    """
    left_candidates = [p for p in span_positions if p < keystone_pos]
    right_candidates = [p for p in span_positions if p > keystone_pos]
    left = min(left_candidates) if left_candidates else keystone_pos
    right = max(right_candidates) if right_candidates else keystone_pos
    return left, right


def agnostic_loose_span(span_positions: Set[int]) -> Optional[Tuple[int, int]]:
    """A keystone-agnostic loose span: leftmost to rightmost position that
    counts, gaps bridged (schemas/terms.yaml, "loose span"). It contains the
    keystone only if the keystone counts or falls between counting positions.
    None when no position counts: such a domain has no stretch to report."""
    if not span_positions:
        return None
    return min(span_positions), max(span_positions)


def agnostic_strict_pieces(span_positions: Set[int],
                           passed_over: Set[int] = frozenset()) -> List[Tuple[int, int]]:
    """A keystone-agnostic strict span: the runs of counting positions, left
    to right (schemas/terms.yaml, "strict span"). A run carries on across a
    position in ``passed_over`` (no evidence either way: every element
    answered na, or the position absent from the context being read) and
    breaks at any other position that does not count, a gap. One piece when
    no gap lies inside, more otherwise; none when no position counts. A
    piece starts and ends at counting positions."""
    pieces: List[Tuple[int, int]] = []
    for pos in sorted(span_positions):
        if pieces and all(p in passed_over for p in range(pieces[-1][1] + 1, pos)):
            pieces[-1] = (pieces[-1][0], pos)
        else:
            pieces.append((pos, pos))
    return pieces


def extend_to_keystone(span: Optional[Tuple[int, int]], keystone_pos: int) -> Tuple[int, int]:
    """A span stretched to include the keystone (schemas/terms.yaml, "extended
    span"). Not a result: no class reports it. An analysis comparing a
    keystone-agnostic span with spans that contain the keystone by
    definition calls this, and records that it did. A missing span (None)
    becomes the keystone alone."""
    if span is None:
        return keystone_pos, keystone_pos
    left, right = span
    return min(left, keystone_pos), max(right, keystone_pos)


def positive_evidence_spans(
    domain_df: pd.DataFrame, element_mask: pd.Series, keystone_pos: int,
    relation: str, no_evidence_mask: Optional[pd.Series] = None,
    pass_over_mask: Optional[pd.Series] = None,
) -> Dict[str, object]:
    """The position sets and spans of a class read by positive evidence.

    ``domain_df`` holds the rows the span rule reads, the keystone's
    included; ``element_mask`` says which elements count toward the span;
    ``relation`` is the class's keystone_relation ("inherent" or
    "agnostic", planars.schema_values). Returns complete_positions and
    partial_positions (sorted lists), position_counts (each position's k of
    n), and four spans, strict and loose over complete and partial
    positions:

    - inherent: built outward from the keystone (strict_span, loose_span),
      so each is a (left, right) pair containing the keystone;
      ``no_evidence_mask`` and ``pass_over_mask`` must be None.
    - agnostic: read from the counting positions alone. ``no_evidence_mask``
      (required) says which elements give no evidence either way (every
      criterion na: the element cannot host the process and does not
      interrupt it; decisions.tsv, #347). They are left out of the k of n,
      so a position is complete when every element with evidence counts.
      ``pass_over_mask`` (default: ``no_evidence_mask``) says which elements
      are transparent: a position all of whose elements are is passed over
      by the strict span (``passed_over_positions``), never a gap. The two
      differ on a conditioned reading, where an element that undergoes
      nothing (applies or associates na) and conditions nothing is
      transparent but its conditioner's n is evidence,
      so it stays in the k of n (Chichewa root-extension high tone: the
      causative beside the intensive makes v:caus partial; Jeff,
      2026-12-30). Each loose span
      is a (left, right) pair, or None when no position counts; each strict
      span is a list of pieces (agnostic_strict_pieces), empty when none
      counts.
    """
    if relation == KEYSTONE_AGNOSTIC:
        if no_evidence_mask is None:
            raise ValueError("positive_evidence_spans: a keystone-agnostic class "
                             "needs no_evidence_mask (which elements answered na)")
        evidence_df = domain_df[~no_evidence_mask]
        partial, complete, counts = position_sets_from_element_mask(
            evidence_df, element_mask[~no_evidence_mask])
        transparent = no_evidence_mask if pass_over_mask is None else pass_over_mask
        positions = domain_df["Position_Number"].astype(int)
        passed_over = set(positions) - set(positions[~transparent])
    else:
        if no_evidence_mask is not None or pass_over_mask is not None:
            raise ValueError("positive_evidence_spans: no_evidence_mask and pass_over_mask "
                             "apply only to a keystone-agnostic class")
        partial, complete, counts = position_sets_from_element_mask(domain_df, element_mask)
        passed_over = set()
    out = {
        "complete_positions": sorted(complete),
        "partial_positions":  sorted(partial),
        "position_counts":    counts,
        "keystone_relation":  relation,
    }
    if relation == KEYSTONE_INHERENT:
        out.update({
            "strict_complete_span": strict_span(complete, keystone_pos),
            "loose_complete_span":  loose_span(complete, keystone_pos),
            "strict_partial_span":  strict_span(partial, keystone_pos),
            "loose_partial_span":   loose_span(partial, keystone_pos),
        })
    elif relation == KEYSTONE_AGNOSTIC:
        out.update({
            "passed_over_positions": sorted(passed_over),
            "strict_complete_span": agnostic_strict_pieces(complete, passed_over),
            "loose_complete_span":  agnostic_loose_span(complete),
            "strict_partial_span":  agnostic_strict_pieces(partial, passed_over),
            "loose_partial_span":   agnostic_loose_span(partial),
        })
    else:
        raise ValueError(f"positive_evidence_spans: keystone_relation must be "
                         f"{KEYSTONE_INHERENT!r} or {KEYSTONE_AGNOSTIC!r}, got {relation!r}")
    return out


def position_sets_from_element_mask(
    data_df: pd.DataFrame, element_mask: pd.Series
) -> Tuple[Set[int], Set[int], Dict[int, Tuple[int, int]]]:
    """Compute the partial and complete position sets from an element-level mask.

    A position is partial if at least one of its elements satisfies the mask.
    A position is complete if all of its elements satisfy the mask.

    Args:
        data_df: DataFrame of non-keystone rows, must have a "Position_Number" column.
        element_mask: boolean Series aligned to data_df's index indicating which
            elements satisfy the span condition.

    Returns:
        (partial_positions, complete_positions, counts): the two sets of
        integer position numbers, and for every position with elements its
        *k of n* as ``{position: (k, n)}`` -- how many of its n elements
        satisfy the mask. A partial span's weight is read from these counts
        (``gained_position_counts``).
    """
    counts: Dict[int, Tuple[int, int]] = {
        int(pos): (int(element_mask.loc[grp.index].sum()), len(grp))
        for pos, grp in data_df.groupby("Position_Number")
    }
    partial_positions: Set[int] = {pos for pos, (k, _n) in counts.items() if k > 0}
    # A position is complete only when every element in it passes the mask.
    complete_positions: Set[int] = {pos for pos, (k, n) in counts.items() if n > 0 and k == n}
    return partial_positions, complete_positions, counts


def gained_position_counts(
    span: Tuple[int, int],
    counterpart: Optional[Tuple[int, int]],
    counts: Dict[int, Tuple[int, int]],
) -> List[Tuple[int, int, int]]:
    """The positions `span` covers beyond `counterpart`, each with its k of n.

    `span` is a span that lets in positions where only some elements satisfy
    the span rule (a partial span); `counterpart` is the same span built from
    positions where every element does (its complete span). Each position
    inside `span` but outside `counterpart` is returned as
    ``(position, k, n)`` from `counts` (``position_sets_from_element_mask``'s
    third value), in position order; a loose span's gap is gained with k = 0.
    A position with no elements in the data has no count and is left out.
    In a keystone-inherent class the keystone is never gained: both spans
    always contain it. A keystone-agnostic loose span's counterpart may be
    None (no position complete): then every position of `span` is gained.
    `counterpart` may also be a list of pieces (a keystone-agnostic strict
    span): a position is gained when no piece covers it.
    """
    left, right = span
    if counterpart is None:
        pieces: List[Tuple[int, int]] = []
    elif isinstance(counterpart, list):
        pieces = counterpart
    else:
        pieces = [counterpart]
    gained = [p for p in range(left, right + 1)
              if not any(c_left <= p <= c_right for c_left, c_right in pieces)]
    return [(p, *counts[p]) for p in gained if p in counts]

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd

from planars.io import load_filled_tsv
from planars.positive_evidence import all_criteria_count, derive_positive, format_positive
from planars.spans import blocked_span, fmt_span, position_sets_from_element_mask

from planars.schema_values import class_path_of, class_paths, required_criteria

# Empty: metrical's criteria are construction-specific, one set per path.
_REQUIRED_CRITERIA = required_criteria("metrical")

# The two paths, by their names in diagnostic_classes.yaml's metrical
# `paths` (the type lattice's PROCEDURE values). Which criteria each reads is
# declared there, not here; the module fails at import if the schema names
# other paths, so a path added there cannot go unread.
BLOCKED_PATH = "blocked-span"
POSITIVE_PATH = "positive-evidence"
if set(class_paths("metrical")) != {BLOCKED_PATH, POSITIVE_PATH}:
    raise RuntimeError(f"planars/metrical.py reads the paths {BLOCKED_PATH!r} and "
                       f"{POSITIVE_PATH!r}; diagnostic_classes.yaml declares "
                       f"{sorted(class_paths('metrical'))}")
BLOCKED_CRITERIA = class_paths("metrical")[BLOCKED_PATH][0]


def derive_metrical_domains(
    tsv_path: Optional[Path] = None,
    strict: bool = True,
    *,
    _data: Optional[Tuple] = None,
) -> Dict[str, object]:
    """Derive metrical phonological domains from a filled metrical TSV.

    Two paths, chosen by the tab's own criterion columns against the
    class's ``paths`` in diagnostic_classes.yaml (planars.schema_values.
    class_path_of): a tab with no criteria, or whose criteria fit no path
    or both, is an error.

    - **Blocked-span path** (accented, obligatory, independence; optionally
      left-interaction and right-interaction, which no rule reads yet, #17):
      the domain expands from the keystone until an independently or
      obligatorily accented position creates a boundary. Construction:
      stress_domain (English, stan1293).
    - **Positive-evidence path** (applies or counts_toward_minimum, each
      answered y/n/both; called the counting path until 2026-12-31): an
      element counts toward the span when its criteria are y or both, read
      as segmental reads them (planars/positive_evidence.py). Constructions:
      penultimate_lengthening (criterion applies: is the element inside the
      stretch that ends in one lengthened penult?) and disyllabic_minimality
      (criterion counts_toward_minimum: does it count toward the two-syllable
      minimum?), Chichewa, decided 2026-12-29.

    Both paths are keystone-inherent (keystone_relation in
    diagnostic_classes.yaml): each reports the metrical domain the keystone
    is in, so its spans contain the keystone by definition (Jeff,
    2026-12-30). Other metrical domains are not reported; a test of whether
    they partition the whole (hypothesis 3) would need them, and the
    positive-evidence path's answers mark only one stretch.

    Diagnostic criteria (blocked-span path)
    ---------------------------------------
    accented    : y/n/both — whether this element bears accent (stress or pitch-accent).
    obligatory  : y/n      — whether accent on this element is obligatory.
    independence: y/n      — whether this element's accent is metrically independent
                             (i.e. it does not cliticize to a neighbouring domain).

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    Blocked-span path (accented/obligatory/independence criteria):
      Expand from keystone in each direction, stopping just before the first
      position where the blocking condition holds.

      Minimal metrical domain — blocked by: accented ∈ {y, both} AND independence = y.
        An independently-accented element begins a new metrical domain; the minimal
        domain ends just before it.

      Maximal metrical domain — blocked by: obligatory = y AND independence = y.
        An obligatorily-independent element creates a hard boundary.

      The keystone always remains part of the domain. Its criterion values
      participate in blocking checks but it is never excluded from the span.
      Returns minimal/maximal × partial/complete = 4 blocked spans.

    Positive-evidence path (applies or counts_toward_minimum, e.g.
    penultimate_lengthening with applies, disyllabic_minimality with
    counts_toward_minimum; called the counting path until 2026-12-31):
      An element counts toward the span when ALL of its tab's criteria are
      in {y, both}. Complete: ALL elements in the position count. Partial:
      at least one does. Keystone-inherent, like the blocked-span path: the
      domain reported is the metrical domain the keystone is in, so it
      contains the keystone by definition. Returns four spans
      (strict/loose × complete/partial), built outward from the keystone.
      Where a gap lies between a both element and the keystone, the strict
      span leaves it out and the loose span takes it in (Chichewa
      penultimate lengthening: subject both, strict 5–23, loose 3–23). The
      keystone answered n contradicts the definition: validate-coding
      reports it as an error.

    Returns a dict with keystone_position, position_number_to_name,
    element_table, missing_data and path ("blocked-span" or
    "positive-evidence"). The blocked-span path adds the blocked position
    sets, each domain's position counts (each position's k of n elements
    that do not block) and four span keys (minimal/maximal ×
    partial/complete); the positive-evidence path adds complete/partial
    positions, position_counts and the four strict/loose span keys.
    """
    if _data is None:
        _data = load_filled_tsv(tsv_path, _REQUIRED_CRITERIA, strict=strict)
    path = class_path_of("metrical", _data[3])
    if path == POSITIVE_PATH:
        result = derive_positive(None, strict, _data, _REQUIRED_CRITERIA, all_criteria_count,
                                 "metrical", no_evidence_rule=None)
        result["path"] = POSITIVE_PATH
        return result
    data_df, keystone_pos, pos_to_name, _, keystone_df = _data

    missing_data = {}
    if not strict:
        for c in sorted(BLOCKED_CRITERIA):
            blank_els = data_df.loc[data_df[c] == "", "Element"].tolist()
            if blank_els:
                missing_data[c] = blank_els

    all_positions = set(data_df["Position_Number"].unique().tolist())

    # Include keystone rows in blocking checks so the ROOT position can itself
    # trigger a domain boundary, while always remaining part of the span.
    blocking_df = pd.concat([data_df, keystone_df], ignore_index=True)

    # Minimal domain: blocked by independently accented position.
    minimal_block_mask = (
        blocking_df["accented"].isin({"y", "both"}) &
        (blocking_df["independence"] == "y")
    )
    minimal_partial_blocked, minimal_complete_blocked, minimal_blocking = position_sets_from_element_mask(
        blocking_df, minimal_block_mask
    )

    # Maximal domain: blocked by obligatory + independent accent.
    maximal_block_mask = (
        (blocking_df["obligatory"] == "y") &
        (blocking_df["independence"] == "y")
    )
    maximal_partial_blocked, maximal_complete_blocked, maximal_blocking = position_sets_from_element_mask(
        blocking_df, maximal_block_mask
    )

    # Each position's k of n, counting the elements that do NOT block (that
    # let the domain through). Here the complete span is the wider one: it
    # stops only where every element blocks, so it gains positions where only
    # some elements let it through -- the reverse of the classes whose
    # partial span is the wider one.
    def _passing(blocking):
        return {pos: (n - k, n) for pos, (k, n) in blocking.items()}

    return {
        "keystone_position":                  keystone_pos,
        "position_number_to_name":            pos_to_name,
        "element_table":                      data_df,
        "missing_data":                       missing_data,
        "path":                               BLOCKED_PATH,
        "minimal_partial_blocked_positions":  sorted(minimal_partial_blocked),
        "minimal_complete_blocked_positions": sorted(minimal_complete_blocked),
        "maximal_partial_blocked_positions":  sorted(maximal_partial_blocked),
        "maximal_complete_blocked_positions": sorted(maximal_complete_blocked),
        "minimal_position_counts":            _passing(minimal_blocking),
        "maximal_position_counts":            _passing(maximal_blocking),
        "minimal_partial_span":              blocked_span(all_positions, minimal_partial_blocked,  keystone_pos),
        "minimal_complete_span":              blocked_span(all_positions, minimal_complete_blocked, keystone_pos),
        "maximal_partial_span":               blocked_span(all_positions, maximal_partial_blocked,  keystone_pos),
        "maximal_complete_span":              blocked_span(all_positions, maximal_complete_blocked, keystone_pos),
    }


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_metrical_domains result dict as a human-readable string."""
    if result["path"] == POSITIVE_PATH:
        return format_positive(result, "metrical")
    p = result["position_number_to_name"]
    fmt = lambda span: fmt_span(span, p)
    lines = []
    missing = result.get("missing_data", {})
    if missing:
        lines.append("NOTE: Some cells are unannotated — spans computed treating blanks as outside the span.")
        for col, elements in missing.items():
            preview = elements[:5]
            suffix = f" … ({len(elements)} total)" if len(elements) > 5 else ""
            lines.append(f"  {col}: {preview}{suffix}")
        lines.append("")
    lines += [
        f"Keystone position: {result['keystone_position']} ({p.get(result['keystone_position'], '?')})",
        "",
        f"Minimal partial blocked positions:  {result['minimal_partial_blocked_positions']}",
        f"Minimal complete blocked positions: {result['minimal_complete_blocked_positions']}",
        f"Maximal partial blocked positions:  {result['maximal_partial_blocked_positions']}",
        f"Maximal complete blocked positions: {result['maximal_complete_blocked_positions']}",
        "",
        f"Minimal metrical span (partial):   {fmt(result['minimal_partial_span'])}",
        f"Minimal metrical span (complete):  {fmt(result['minimal_complete_span'])}",
        f"Maximal metrical span (partial):   {fmt(result['maximal_partial_span'])}",
        f"Maximal metrical span (complete):  {fmt(result['maximal_complete_span'])}",
    ]
    return "\n".join(lines)


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_metrical_domains

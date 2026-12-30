"""The shared span reading for classes read by positive evidence.

Used by segmental, tonal, tonosegmental and intonational (and metrical's
counting path, planars/metrical.py, which reports no local spans): each annotator answer says whether an
element is inside the domain, and the spans are read from the elements that
count. Each module keeps its own span rule (which answers count) in its
docstring and passes it here as an element mask; this module does the rest,
so the four do not carry four copies of the same code.

What it returns, for every such class: the position sets (complete: every
element counts; partial: at least one does), each position's k of n, and six
spans: strict, loose and local, each over complete and partial positions
(schemas/terms.yaml). The local span is what these classes add over the
others: their domains need not contain the keystone (Chichewa hiatus
resolution, 6-8, keystone at 10). Its extended span is the loose span, so
it is not computed twice.

The keystone's own answers count: its rows are part of what the mask
reads. When they put it outside the domain (answered, and no row counts:
Chichewa hiatus resolution, the root answered n), there is no span that
contains the keystone, so the strict and loose spans are None ("none") and
the local span alone gives the domain; the context spans are left out too
(planars/reports.py). A keystone coded na (keystone_active false), blank or
? is not known to be outside, and the spans keep it inside as before.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from planars.io import load_filled_tsv
from planars.spans import fmt_span, positive_evidence_spans

# Answers that put an element inside a domain: y always, both sometimes (an
# element variably inside, e.g. the Chichewa subject in penultimate
# lengthening). Strict and loose spans then separate the two readings where
# a gap lies between them.
IN_SPAN_VALUES = frozenset({"y", "both"})

# Keystone cells that say nothing about whether it is inside: blank (not yet
# coded), na (the class is not active at the keystone) and ? (unknown).
NOT_AN_ANSWER = frozenset({"", "na", "?"})

Mask = Callable[[pd.DataFrame, List[str]], pd.Series]


def all_criteria_count(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element whose every criterion is y or both."""
    mask = pd.Series(True, index=df.index)
    for col in criteria:
        mask &= df[col].isin(IN_SPAN_VALUES)
    return mask


def any_criterion_counts(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element with at least one criterion y or both."""
    mask = pd.Series(False, index=df.index)
    for col in criteria:
        mask |= df[col].isin(IN_SPAN_VALUES)
    return mask


def derive_positive(
    tsv_path: Optional[Path],
    strict: bool,
    _data: Optional[Tuple],
    required: Iterable[str],
    mask: Mask,
) -> Dict[str, object]:
    """Read one filled tab of a positive-evidence class.

    ``required`` is the class's required criteria (checked as columns by
    load_filled_tsv); ``mask`` decides from the tab's criterion columns which
    elements count. A tab with no criterion columns is an error when strict,
    and gives no counting position otherwise (check-codebook's schema check).
    """
    if _data is None:
        _data = load_filled_tsv(tsv_path, set(required), strict=strict)
    data_df, keystone_pos, pos_to_name, criterion_cols, keystone_df = _data
    criterion_cols = list(criterion_cols)
    if not criterion_cols and strict:
        raise ValueError(
            "tab has no criterion columns; check construction_criteria in "
            "diagnostics_{lang_id}.yaml")

    domain_df = pd.concat([data_df, keystone_df], ignore_index=True)

    # Blanks are counted over the keystone's rows too, since its answers count.
    missing_data: Dict[str, List[str]] = {}
    if not strict:
        for col in criterion_cols:
            blank = domain_df.loc[domain_df[col] == "", "Element"].tolist()
            if blank:
                missing_data[col] = blank

    if criterion_cols:
        element_mask = mask(domain_df, criterion_cols)
    else:
        element_mask = pd.Series(False, index=domain_df.index)

    return {
        "keystone_position":       keystone_pos,
        "position_number_to_name": pos_to_name,
        "element_table":           data_df,
        "missing_data":            missing_data,
        "criterion_cols":          criterion_cols,
        **positive_evidence_spans(domain_df, element_mask, keystone_pos,
                                  keystone_outside(keystone_df, criterion_cols, mask)),
    }


def keystone_outside(keystone_df: pd.DataFrame, criterion_cols: List[str], mask: Mask) -> bool:
    """Whether the keystone's own answers put it outside the domain: it has
    an answer (not blank, na or ?) and none of its rows counts. A keystone
    coded na throughout (keystone_active false), blank (not yet coded) or ?
    is not known to be outside, and the spans keep it inside, as before."""
    if keystone_df.empty or not criterion_cols:
        return False
    answers = keystone_df[criterion_cols].astype(str).stack()
    answered = ~answers.isin(NOT_AN_ANSWER)
    if not answered.any():
        return False
    return not mask(keystone_df, criterion_cols).any()


def format_positive(result: Dict[str, object], label: str, local: bool = True) -> str:
    """A positive-evidence result as text; ``label`` names the class.
    ``local=False`` leaves out the local spans (metrical's counting path,
    whose domains always contain the root)."""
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
    criteria = result.get("criterion_cols", [])
    lines += [
        f"Keystone position: {result['keystone_position']} ({p.get(result['keystone_position'], '?')})",
        f"Criteria: {', '.join(criteria) if criteria else '(none)'}",
        "",
        f"{label.capitalize()} domain complete positions: {result['complete_positions']}",
        f"{label.capitalize()} domain partial positions:  {result['partial_positions']}",
        "",
        f"Strict complete {label} span: {fmt(result['strict_complete_span'])}",
        f"Loose complete {label} span:  {fmt(result['loose_complete_span'])}",
        f"Strict partial {label} span:  {fmt(result['strict_partial_span'])}",
        f"Loose partial {label} span:   {fmt(result['loose_partial_span'])}",
    ]
    if local:
        lines += [
            f"Local complete {label} span:  {fmt(result['local_complete_span'])}",
            f"Local partial {label} span:   {fmt(result['local_partial_span'])}",
        ]
    return "\n".join(lines)

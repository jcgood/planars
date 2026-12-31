"""The shared span reading for classes read by positive evidence.

Used by segmental, tonal, tonosegmental and intonational, and by metrical's
positive-evidence path (planars/metrical.py): each annotator answer says whether an
element is inside the domain, and the spans are read from the elements that
count. Each module keeps its own span rule (which answers count) in its
docstring and passes it here as an element mask; this module does the rest,
so the five do not carry five copies of the same code.

What it returns, for every such class: the position sets (complete: every
element counts; partial: at least one does), each position's k of n, and four
spans, strict and loose over complete and partial positions
(planars.spans.positive_evidence_spans). How they are read follows the
class's keystone_relation (schemas/diagnostic_classes.yaml, read through
planars.schema_values; there is no default):

- keystone-agnostic (segmental, tonal, tonosegmental, intonational): the
  keystone is an ordinary position whose own answers count. The loose span
  runs from the leftmost to the rightmost counting position, the strict span
  is its pieces, and either may be empty: Chichewa hiatus resolution, the
  root answered n, is 6-8 with the keystone at 10. Only n (the process does
  not continue past the element: opaque) makes a gap between pieces; na
  (the element cannot host the process and does not interrupt it:
  transparent) is no evidence: a criterion answered na is left out of the
  element's reading, an element with every criterion na is left out of its
  position's k of n, and a position whose every element is so answered is
  passed over (decisions.tsv, #347). On the trigger-target reading an
  element that is target na and not a trigger is transparent (passed over
  like na) but stays in the k of n, since its trigger n is evidence (Jeff,
  2026-12-30). An element answered blank or ? does not count.
- keystone-inherent (metrical's positive-evidence path): the domain is the one the
  keystone is in, so the spans are built outward from it and contain it by
  definition. The keystone answered n contradicts that; validate-coding
  reports it, and the spans are built as if it were inside.

No class reports an extended span: stretching a span to the keystone is a
comparison setting (planars.spans.extend_to_keystone), not a result.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from planars.io import load_filled_tsv
from planars.schema_values import KEYSTONE_AGNOSTIC, keystone_relation
from planars.spans import (fmt_pieces, fmt_span, position_sets_from_element_mask,
                           positive_evidence_spans)

# Answers that put an element inside a domain: y always, both sometimes (an
# element variably inside, e.g. the Chichewa subject in penultimate
# lengthening). Strict and loose spans then separate the two readings where
# a gap lies between them.
IN_SPAN_VALUES = frozenset({"y", "both"})

# The answer that is no evidence either way (decisions.tsv, #347): the
# element cannot host the process and does not interrupt it (transparent,
# Finnish neutral vowels). n is the opposite: the process does not continue
# past the element (opaque, Turkish -Iyor), a gap.
NO_EVIDENCE_VALUE = "na"

Mask = Callable[[pd.DataFrame, List[str]], pd.Series]


def all_criteria_count(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element whose every criterion not answered na is y or
    both, with at least one such criterion. A criterion answered na is no
    evidence (decisions.tsv, #347), so in a multi-criterion chain (English
    flapping) only n breaks it; an element with every criterion na does not
    count (``no_evidence`` marks it to be passed over)."""
    mask = pd.Series(True, index=df.index)
    some_evidence = pd.Series(False, index=df.index)
    for col in criteria:
        answered = df[col] != NO_EVIDENCE_VALUE
        mask &= ~answered | df[col].isin(IN_SPAN_VALUES)
        some_evidence |= answered
    return mask & some_evidence


def any_criterion_counts(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element with at least one criterion y or both."""
    mask = pd.Series(False, index=df.index)
    for col in criteria:
        mask |= df[col].isin(IN_SPAN_VALUES)
    return mask


def no_evidence(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element whose every criterion is answered na: no
    evidence either way, so a keystone-agnostic strict span passes over it.
    False for every element of a tab with no criterion columns."""
    if not criteria:
        return pd.Series(False, index=df.index)
    mask = pd.Series(True, index=df.index)
    for col in criteria:
        mask &= df[col] == NO_EVIDENCE_VALUE
    return mask


# The trigger-target reading (tonosegmental, and tonal's trigger-target
# path): the domain is the union of a process's targets and the elements
# that bring it about, and a context's minimal form must hold one of each.
# The rule reads these two by name, as metrical's reads accented; that both
# are a class's criteria is the schema's (tonosegmental's required_criteria,
# tonal's trigger-target path), checked when a tab is read.
TARGET = "target"
TRIGGER = "trigger"


def target_na_not_trigger(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element answered target na that is not a trigger:
    transparent, so a position of such elements alone is passed over by the
    strict span (trigger n says only that the element does not bring the
    process about, not that the process stops there; trigger has no na).
    The trigger-target reading's ``pass_over_rule``, not its
    ``no_evidence_rule``: the trigger n is evidence, so the element stays in
    its position's k of n (Jeff, 2026-12-30)."""
    mask = df[TARGET] == NO_EVIDENCE_VALUE if TARGET in criteria else pd.Series(False, index=df.index)
    if TRIGGER in criteria:
        mask &= ~df[TRIGGER].isin(IN_SPAN_VALUES)
    return mask


def trigger_target_requires(criteria: List[str]) -> Dict[str, Mask]:
    """What a context's minimal form must hold on the trigger-target
    reading: an element that is a trigger and one that is a target
    (``derive_positive``'s ``context_requires``)."""
    missing = {TARGET, TRIGGER} - set(criteria)
    if missing:
        raise ValueError(f"the trigger-target reading needs criteria {sorted(missing)}")
    return {crit: (lambda df, _c, crit=crit: df[crit].isin(IN_SPAN_VALUES))
            for crit in (TRIGGER, TARGET)}


def derive_positive(
    tsv_path: Optional[Path],
    strict: bool,
    _data: Optional[Tuple],
    required: Iterable[str],
    mask: Mask,
    class_name: str,
    *,
    no_evidence_rule: Optional[Mask],
    pass_over_rule: Optional[Mask] = None,
    context_requires: Optional[Dict[str, Mask]] = None,
) -> Dict[str, object]:
    """Read one filled tab of a positive-evidence class.

    ``required`` is the class's required criteria (checked as columns by
    load_filled_tsv); ``mask`` decides from the tab's criterion columns which
    elements count; ``class_name`` names the class whose keystone_relation
    decides how the spans are read; ``no_evidence_rule`` decides which
    elements give no evidence either way, and so leave their position's k of
    n (``no_evidence``; every keystone-agnostic class must give one, and a
    keystone-inherent class, such as metrical's positive-evidence path, None). ``pass_over_rule`` decides which
    elements are transparent, so that a position of them alone is passed
    over by the strict span (default: ``no_evidence_rule``; on the
    trigger-target reading ``target_na_not_trigger``, since a trigger n is
    evidence but the element is transparent; Jeff, 2026-12-30).
    ``context_requires`` names what a context's minimal form must hold for
    the process to apply, one element mask each (``trigger_target_requires``);
    the result's ``context_requires`` gives each as the positions where at
    least one element passes it. Without it, the result has
    ``context_requires`` None and a form needs one counting position
    (planars/contexts.py).
    A tab with no criterion columns is an error when strict, and gives no
    counting position otherwise (check-codebook's schema check).
    """
    relation = keystone_relation(class_name)
    if (relation == KEYSTONE_AGNOSTIC) != (no_evidence_rule is not None):
        raise ValueError(f"derive_positive: {class_name} is keystone-{relation}; "
                         "a keystone-agnostic class needs a no_evidence_rule, "
                         "and only such a class")
    if pass_over_rule is not None and no_evidence_rule is None:
        raise ValueError(f"derive_positive: {class_name}: a pass_over_rule needs a "
                         "no_evidence_rule (keystone-agnostic classes only)")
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
    passed = transparent = None
    if no_evidence_rule is not None:
        none = pd.Series(False, index=domain_df.index)
        passed = no_evidence_rule(domain_df, criterion_cols) if criterion_cols else none
        if pass_over_rule is not None:
            transparent = pass_over_rule(domain_df, criterion_cols) if criterion_cols else none
    requires = None
    if context_requires is not None:
        requires = {name: position_sets_from_element_mask(domain_df, m(domain_df, criterion_cols))[0]
                    for name, m in context_requires.items()}

    return {
        "context_requires":        requires,
        "keystone_position":       keystone_pos,
        "position_number_to_name": pos_to_name,
        "element_table":           data_df,
        "missing_data":            missing_data,
        "criterion_cols":          criterion_cols,
        **positive_evidence_spans(domain_df, element_mask, keystone_pos, relation, passed,
                                  transparent),
    }


def format_positive(result: Dict[str, object], label: str) -> str:
    """A positive-evidence result as text; ``label`` names the class. A
    keystone-agnostic strict span is shown as its pieces."""
    p = result["position_number_to_name"]
    fmt = lambda span: fmt_pieces(span, p) if isinstance(span, list) else fmt_span(span, p)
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
    return "\n".join(lines)

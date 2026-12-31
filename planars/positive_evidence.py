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
  passed over (decisions.tsv, #347). On a conditioned reading (below) an
  element whose undergoer criterion is na and that does not condition the
  process is transparent (passed over like na) but stays in the k of n,
  since its conditioner's n is evidence (Jeff, 2026-12-30). An element
  answered blank or ? does not count.

Conditioned readings (``ConditionedReading``) are for a tab whose answers
separate the elements that condition a process from those that undergo it:
segmental's and tonal's two kinds of phonological rule, trigger-target
(``trigger`` and ``applies``) and environment-target (``environment`` and
``applies``), declared per construction in the language's diagnostics file
(``rule_kinds``; Jeff, 2026-12-31), and tonosegmental's melodies
(``sponsors`` and ``associates``: tune-text association). An element counts if it conditions or undergoes the
process, and a context's minimal form must hold one of each, or two
conditioning elements on an environment-target tab where none undergoes it
(mutual environment: glide insertion). A tab whose answers do not separate
the two (``applies`` alone, English aspiration and flapping) is read by
``all_criteria_count``, and its forms need one counting position. Each
class's paths are registered in its module (``check_paths``).
- keystone-inherent (metrical's positive-evidence path): the domain is the one the
  keystone is in, so the spans are built outward from it and contain it by
  definition. The keystone answered n contradicts that; validate-coding
  reports it, and the spans are built as if it were inside.

No class reports an extended span: stretching a span to the keystone is a
comparison setting (planars.spans.extend_to_keystone), not a result.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from planars.io import load_filled_tsv
from planars.schema_values import (ENVIRONMENT_TARGET, KEYSTONE_AGNOSTIC, RULE_KINDS,
                                   TRIGGER_TARGET, class_paths, keystone_relation)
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


# Conditioned readings: a tab whose answers separate the elements that
# condition a process from those that undergo it. The domain is the union of
# the two (an element counts if it conditions or undergoes the process), and
# a context's minimal form is the smallest in which the process applies: it
# holds a conditioning element and an undergoing one, or, where no element
# undergoes it, two conditioning ones (Jeff, 2026-12-31). The rule reads these
# criteria by name, as metrical's reads accented; that they are a class's
# criteria is the schema's (tonosegmental's required_criteria; segmental's and
# tonal's paths), checked when a tab is read.
#
# The two kinds of phonological rule (Jeff, 2026-12-31; schemas/terms.yaml),
# each a path of segmental and tonal in diagnostic_classes.yaml and declared
# per construction in the language's diagnostics file (``rule_kinds``):
# - trigger-target: the undergoer's result is stated in terms of a feature of
#   the trigger, alike (harmony, assimilation, tone doubling) or unlike
#   (dissimilation);
# - environment-target: elements make up an environment that allows the
#   change, and the result does not depend on their features. An environment
#   with no undergoer (glide insertion: both sides environment, neither
#   alternates) is mutual, read from the answers, never declared.
# Tonosegmental's melodies are read the same way, with sponsors for the
# conditioner and associates for the undergoer (tune-text association: a
# melody's sponsor is the morpheme whose melody it is; Jeff, 2026-12-31).
APPLIES = "applies"
TRIGGER = "trigger"
ENVIRONMENT = "environment"
ASSOCIATES = "associates"
SPONSORS = "sponsors"

# A context requirement: the positions that pass an element test, and how
# many of them a form must hold (planars.contexts.ContextEvidence.requires).
Requirement = Tuple[pd.Series, int]


@dataclass(frozen=True)
class ConditionedReading:
    """How a conditioned tab is read: ``conditioner`` names the criterion
    for the elements that condition the process (trigger or environment;
    tonosegmental: sponsors), ``undergoer`` the one for those that undergo it
    (applies; tonosegmental: associates); ``mutual`` whether two conditioning elements are enough for a
    form when no element undergoes the process."""
    conditioner: str
    undergoer: str
    mutual: bool

    @property
    def criteria(self) -> Tuple[str, str]:
        return (self.conditioner, self.undergoer)

    def _check(self, criteria: List[str]) -> None:
        missing = set(self.criteria) - set(criteria)
        if missing:
            raise ValueError(f"the {self.conditioner}/{self.undergoer} reading needs "
                             f"criteria {sorted(missing)}")

    def mask(self, df: pd.DataFrame, criteria: List[str]) -> pd.Series:
        """True for an element that conditions or undergoes the process."""
        self._check(criteria)
        return any_criterion_counts(df, list(self.criteria))

    def pass_over(self, df: pd.DataFrame, criteria: List[str]) -> pd.Series:
        """True for an element whose undergoer criterion is na and that does
        not condition the process: transparent, so a position of such
        elements alone is passed over by the strict span (an n for the
        conditioner says only that the element does not condition the
        process, not that the process stops there; no conditioner, trigger,
        environment or sponsors, has na). The reading's ``pass_over_rule``, not its
        ``no_evidence_rule``: the conditioner's n is evidence, so the element
        stays in its position's k of n (Jeff, 2026-12-30)."""
        self._check(criteria)
        return (df[self.undergoer] == NO_EVIDENCE_VALUE) & ~df[self.conditioner].isin(IN_SPAN_VALUES)

    def requires(self, df: pd.DataFrame, criteria: List[str]) -> Dict[str, Requirement]:
        """What a context's minimal form must hold for the process to
        apply: a conditioning element and an undergoing one; for a mutual
        reading where no element undergoes the process, two conditioning
        ones."""
        self._check(criteria)
        conditions = df[self.conditioner].isin(IN_SPAN_VALUES)
        undergoes = df[self.undergoer].isin(IN_SPAN_VALUES)
        if self.mutual and not undergoes.any():
            return {self.conditioner: (conditions, 2)}
        return {self.conditioner: (conditions, 1), self.undergoer: (undergoes, 1)}


# The readings each kind of rule gets, and tonosegmental's.
RULE_KIND_READINGS: Dict[str, ConditionedReading] = {
    TRIGGER_TARGET: ConditionedReading(TRIGGER, APPLIES, mutual=False),
    ENVIRONMENT_TARGET: ConditionedReading(ENVIRONMENT, APPLIES, mutual=True),
}
MELODY_READING = ConditionedReading(SPONSORS, ASSOCIATES, mutual=False)
if set(RULE_KIND_READINGS) != set(RULE_KINDS):
    raise RuntimeError(f"planars/positive_evidence.py reads the rule kinds {sorted(RULE_KIND_READINGS)}; "
                       f"planars.schema_values.RULE_KINDS is {sorted(RULE_KINDS)}")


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
    context_requires: Optional[Callable[[pd.DataFrame, List[str]], Dict[str, Requirement]]] = None,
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
    over by the strict span (default: ``no_evidence_rule``; on a
    conditioned reading ``ConditionedReading.pass_over``, since a
    conditioner's n is evidence but the element is transparent; Jeff,
    2026-12-30).
    ``context_requires`` says, from the tab's answers, what a context's
    minimal form must hold for the process to apply: an element mask and a
    count each (``ConditionedReading.requires``); the result's
    ``context_requires`` gives each as (the positions where at least one
    element passes the mask, the count). Without it, the result has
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
    if context_requires is not None and criterion_cols:
        requires = {name: (frozenset(position_sets_from_element_mask(domain_df, m)[0]), count)
                    for name, (m, count) in context_requires(domain_df, criterion_cols).items()}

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


def derive_conditioned(
    tsv_path: Optional[Path],
    strict: bool,
    _data: Optional[Tuple],
    required: Iterable[str],
    class_name: str,
    reading: ConditionedReading,
) -> Dict[str, object]:
    """``derive_positive`` on a conditioned reading (a keystone-agnostic
    class only): an element counts if it conditions or undergoes the
    process, a transparent one is passed over, and a context's minimal form
    holds what ``reading.requires`` says."""
    return derive_positive(tsv_path, strict, _data, required, reading.mask, class_name,
                           no_evidence_rule=no_evidence, pass_over_rule=reading.pass_over,
                           context_requires=reading.requires)


def check_paths(class_name: str, coarse_paths: Iterable[str]) -> None:
    """Raise unless the class's paths in diagnostic_classes.yaml are exactly
    the rule kinds and ``coarse_paths``, the module's own list of paths whose
    answers do not separate conditioning from undergoing (each read by
    ``all_criteria_count``). Called when a module is imported, so a path
    added to the schema and not to its module fails at once."""
    declared = set(class_paths(class_name))
    expected = set(RULE_KIND_READINGS) | set(coarse_paths)
    if declared != expected:
        raise RuntimeError(f"planars/{class_name}.py reads the paths {sorted(expected)}; "
                           f"diagnostic_classes.yaml declares {sorted(declared)}")


def derive_by_path(
    class_name: str,
    path: str,
    coarse_paths: Iterable[str],
    strict: bool,
    _data: Tuple,
    required: Iterable[str],
) -> Dict[str, object]:
    """Read a tab of a keystone-agnostic class whose paths include the rule
    kinds (segmental, tonal): a rule-kind path by its conditioned reading;
    a path in ``coarse_paths`` by ``all_criteria_count`` (an element counts
    when every criterion it has evidence for puts it inside, and a context's
    form needs one counting position); any other path is an error. The
    result has ``path``."""
    reading = RULE_KIND_READINGS.get(path)
    if reading is not None:
        result = derive_conditioned(None, strict, _data, required, class_name, reading)
    elif path in set(coarse_paths):
        result = derive_positive(None, strict, _data, required, all_criteria_count, class_name,
                                 no_evidence_rule=no_evidence)
    else:
        raise ValueError(f"{class_name}: no reading for path {path!r}")
    result["path"] = path
    return result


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

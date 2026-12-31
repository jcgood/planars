from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from planars.positive_evidence import (IN_SPAN_VALUES, NO_EVIDENCE_VALUE, any_criterion_counts,
                                       derive_positive, format_positive)
from planars.schema_values import required_criteria

_REQUIRED_CRITERIA = required_criteria("tonosegmental")


def derive_tonosegmental_domains(
    tsv_path: Optional[Path] = None,
    strict: bool = True,
    *,
    _data: Optional[Tuple] = None,
) -> Dict[str, object]:
    """Derive tonosegmental domains from a filled tonosegmental TSV.

    (Status: schemas/diagnostic_classes_status.yaml.) Tonosegmental domains cover patterns where a tonal melody
    is assigned to a segmental span as the surface realisation of a grammatical
    or semantic feature. The tonal pattern is not a general phonological spreading
    or sandhi rule (those belong in tonal.py) but rather a morphological exponent:
    the melody encodes a specific TAM category, agreement feature, or lexical
    distinction, and its domain is the span over which it applies.

    Examples include:
    - Chatino TAM tone melodies (tonal alternations at positions 10-13)
    - Cherokee superhigh-assignment domain (pos. 5/7-22)
    - Chichewa tense-aspect melodies (one construction per pattern)

    Each tonosegmental process is annotated in its own TSV (one process per
    construction). Multiple processes may identify different spans. The
    reading is planars/positive_evidence.py's.

    Diagnostic criteria (issue #70, decided 2026-12-29)
    ---------------------------------------------------
    target  : y/n/both/na — whether the melody's tones land on this element
              (na: it cannot carry them and does not interrupt the melody).
    trigger : y/n/both — whether this element brings the melody about (the
              tense-aspect marker whose melody it is).
    The domain is the union of the two: a melody's span runs from its trigger
    to its targets, wherever each lies.

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    An element counts toward the span if target ∈ {y, both} OR trigger ∈
    {y, both}: the domain is the union of the melody's targets and its
    trigger. n: the process does not continue past the element (opaque), a
    gap; target na on an element that is not a trigger: the element cannot
    host the melody and does not interrupt it (transparent), no evidence
    (decisions.tsv, #347).
    Complete position: every element with evidence counts. Partial
    position: at least one element counts. A position whose every element
    gives no evidence is passed over by the strict span.
    Keystone-agnostic: the keystone is an ordinary position whose own
    answers count. The loose span runs from the leftmost to the rightmost
    counting position; the strict span is its pieces (more than one where a
    gap, a position that does not count and is not passed over, lies
    inside). Each over complete and partial positions. No span when no
    position counts. (A gap often lies between a trigger and its targets.)

    No evidence here is target na with the element not a trigger (trigger n
    says only that the element does not bring the melody about, not that
    the melody stops there; trigger has no na).
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, any_criterion_counts,
                           "tonosegmental", no_evidence_rule=target_na_not_trigger)


def target_na_not_trigger(df: pd.DataFrame, criteria: List[str]) -> pd.Series:
    """True for an element answered target na that is not a trigger: no
    evidence either way, so the strict span passes over it."""
    mask = df["target"] == NO_EVIDENCE_VALUE if "target" in criteria else pd.Series(False, index=df.index)
    if "trigger" in criteria:
        mask &= ~df["trigger"].isin(IN_SPAN_VALUES)
    return mask


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonosegmental_domains result dict as a human-readable string."""
    return format_positive(result, "tonosegmental")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonosegmental_domains

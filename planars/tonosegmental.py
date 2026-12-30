from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import any_criterion_counts, derive_positive, format_positive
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
    target  : y/n/both — whether the melody's tones land on this element.
    trigger : y/n/both — whether this element brings the melody about (the
              tense-aspect marker whose melody it is).
    The domain is the union of the two: a melody's span runs from its trigger
    to its targets, wherever each lies.

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    An element counts toward the span if target ∈ {y, both} OR trigger ∈
    {y, both}: the domain is the union of the melody's targets and its
    trigger. The keystone's own answers count. Complete position: ALL
    elements in the position count. Partial position: at least one element
    counts. Returns six spans: strict, loose and local, each over complete
    and partial positions. The local span runs from the leftmost to the
    rightmost counting position and need not contain the keystone; its
    extended span is the loose span. When the keystone's own answers put
    it outside the domain (answered, and none counts), there is no strict
    or loose span (none) and the local span alone gives the domain.
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, any_criterion_counts)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonosegmental_domains result dict as a human-readable string."""
    return format_positive(result, "tonosegmental")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonosegmental_domains

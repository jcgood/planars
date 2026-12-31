from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import MELODY_READING, derive_conditioned, format_positive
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

    Diagnostic criteria (issue #70, decided 2026-12-29; named for tune-text
    association, Jeff, 2026-12-31)
    ---------------------------------------------------------------------
    associates : y/n/both/na — whether the melody's tones associate with
                 (land on) this element (na: it cannot carry them and does
                 not interrupt the melody).
    sponsors   : y/n/both — whether this element sponsors the melody (is the
                 tense-aspect marker whose melody it is).
    The domain is the union of the two: a melody's span runs from its sponsor
    to the elements it associates with, wherever each lies. Not applies and
    trigger, the trigger-target rule's words: a melody is its sponsor's
    exponent, not a rule whose result is stated in terms of a feature of it.

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    An element counts toward the span if associates ∈ {y, both} OR sponsors
    ∈ {y, both}: the domain is the union of the elements the melody
    associates with and its sponsor. n: the melody does not continue past
    the element (opaque), a gap; associates na on an element that does not
    sponsor the melody: the element cannot carry the melody and does not
    interrupt it (transparent; decisions.tsv, #347). A position whose every
    element is transparent is passed over by the strict span. A transparent
    element still counts in its position's k of n, as one that does not
    count: its sponsors n is evidence (Jeff, 2026-12-30). A context's
    minimal form holds a sponsor and an element the melody associates with.
    Complete position: every element counts. Partial position: at least one
    element counts. Keystone-agnostic: the keystone is an ordinary position
    whose own answers count. The loose span runs from the leftmost to the
    rightmost counting position; the strict span is its pieces (more than
    one where a gap, a position that does not count and is not passed over,
    lies inside). Both are read over complete and partial positions. No span
    when no position counts.

    (A gap often lies between a sponsor and the elements its melody
    associates with.)

    Transparent here is associates na with the element not a sponsor
    (sponsors n says only that the element does not sponsor the melody, not
    that the melody stops there; sponsors has no na, so no element leaves
    the k of n). The reading is positive_evidence's conditioned one
    (``MELODY_READING``), as segmental's and tonal's rule-kind tabs are read
    (planars/contexts.py).
    """
    return derive_conditioned(tsv_path, strict, _data, _REQUIRED_CRITERIA, "tonosegmental",
                              MELODY_READING)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonosegmental_domains result dict as a human-readable string."""
    return format_positive(result, "tonosegmental")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonosegmental_domains

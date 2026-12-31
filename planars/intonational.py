from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import all_criteria_count, derive_positive, format_positive, no_evidence
from planars.schema_values import required_criteria

_REQUIRED_CRITERIA = required_criteria("intonational")


def derive_intonational_domains(
    tsv_path: Optional[Path] = None,
    strict: bool = True,
    *,
    _data: Optional[Tuple] = None,
) -> Dict[str, object]:
    """Derive intonational domains from a filled intonational TSV.

    (Status: schemas/diagnostic_classes_status.yaml.) Intonational domains cover the span of verbal positions
    governed by an intonational phonological pattern — i.e., the span over
    which an intonation contour (boundary tone, pitch reset, declination, etc.)
    applies within the verbal planar structure.

    Distinct from tonosegmental.py (tonal melody overlays encoding grammatical
    features) and tonal.py (general tonal spreading/assignment processes).
    Intonational patterns are typically defined by prosodic boundary cues
    rather than tonal melody assignment.

    Each intonational pattern is annotated in its own TSV (one pattern per
    construction). Multiple patterns may identify different spans. The
    reading is planars/positive_evidence.py's.

    Diagnostic criterion
    --------------------
    associates : y/n/both/na — whether the tune's tones associate with this
                 element (tune-text association; Jeff, 2026-12-31). both =
                 sometimes inside the domain (the Chichewa question marker).

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    An element counts toward the span if associates ∈ {y, both} (both:
    sometimes inside the domain). n: the tune does not continue past the
    element (opaque), a gap; na: the element cannot carry the tune and does
    not interrupt it (transparent), no evidence (decisions.tsv, #347).
    Complete position: every element with evidence (not na) counts. Partial
    position: at least one element counts. A position whose every element is
    na is passed over by the strict span. Keystone-agnostic: the keystone is
    an ordinary position whose own answer counts. The loose span runs from
    the leftmost to the rightmost counting position; the strict span is its
    pieces (more than one where a gap, a position that does not count and is
    not passed over, lies inside). Both are read over complete and partial
    positions. No span when no position counts.
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, all_criteria_count,
                           "intonational", no_evidence_rule=no_evidence)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_intonational_domains result dict as a human-readable string."""
    return format_positive(result, "intonational")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_intonational_domains

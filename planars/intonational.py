from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import all_criteria_count, derive_positive, format_positive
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
    applies : y/n/both — whether the intonational pattern applies to this
              element. both = sometimes inside the domain (the Chichewa
              question marker).

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    An element counts toward the span if applies ∈ {y, both} (both: sometimes
    inside the domain); the keystone's own answer counts. Complete position:
    ALL elements in the position count. Partial position: at least one
    element counts. Returns six spans: strict, loose and local, each over
    complete and partial positions. Where a gap lies between a both element
    and the keystone, the strict span leaves it out and the loose span takes
    it in. The local span runs from the leftmost to the rightmost counting
    position and need not contain the keystone; its extended span is the
    loose span. When the keystone's own answers put it outside the domain
    (answered, and none counts), there is no strict or loose span (none)
    and the local span alone gives the domain.
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, all_criteria_count)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_intonational_domains result dict as a human-readable string."""
    return format_positive(result, "intonational")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_intonational_domains

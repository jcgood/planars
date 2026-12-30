from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import all_criteria_count, derive_positive, format_positive
from planars.schema_values import required_criteria

_REQUIRED_CRITERIA = required_criteria("tonal")


def derive_tonal_domains(
    tsv_path: Optional[Path] = None,
    strict: bool = True,
    *,
    _data: Optional[Tuple] = None,
) -> Dict[str, object]:
    """Derive tonal domains from a filled tonal TSV.

    (Status: schemas/diagnostic_classes_status.yaml.) Tonal domains cover general tonal phonological processes
    that are not tonosegmental overlays (tone melodies assigned to segmental
    spans as morphological exponents). Examples include tonal spreading
    rules (e.g., Cherokee H1-spreading), tonal assignment rules conditioned
    by morphological or phonological environment (e.g., Cherokee H3-assignment),
    and other processes where a tonal rule applies within a defined span of
    the verbal planar structure (Chichewa tone doubling, final retraction,
    plateauing, the enclitic tone shift).

    Distinct from tonosegmental.py, which handles tonal melody domains where
    a specific tonal pattern is assigned to a segmental span as the surface
    realisation of a grammatical or semantic feature (e.g., Chatino TAM
    tone melodies, Cherokee superhigh assignment).

    Each tonal rule is annotated in its own TSV (one rule per construction).
    Multiple rules may identify different spans. The reading is
    planars/positive_evidence.py's.

    Diagnostic criterion
    --------------------
    applies : y/n/both — whether the tonal process applies to this element.
              both = sometimes inside the domain (the Chichewa subject in
              tone doubling).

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

    (The Chichewa enclitic tone shift's local span, 19-21, excludes the root.)
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, all_criteria_count)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonal_domains result dict as a human-readable string."""
    return format_positive(result, "tonal")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonal_domains

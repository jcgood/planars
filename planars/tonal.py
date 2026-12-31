from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import all_criteria_count, derive_positive, format_positive, no_evidence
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
    applies : y/n/both/na — whether the tonal process applies to this
              element. both = sometimes inside the domain (the Chichewa
              subject in tone doubling).

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    An element counts toward the span if applies ∈ {y, both} (both: sometimes
    inside the domain). n: the process does not continue past the element
    (opaque), a gap; na: the element cannot host the process and does not
    interrupt it (transparent), no evidence (decisions.tsv, #347).
    Complete position: every element with evidence (not na) counts.
    Partial position: at least one element counts. A position whose every
    element is na is passed over by the strict span.
    Keystone-agnostic: the keystone is an ordinary position whose own answer
    counts. The loose span runs from the leftmost to the rightmost counting
    position; the strict span is its pieces (more than one where a gap, a
    position that does not count and is not passed over, lies inside). Each
    over complete and partial positions. No span when no position counts.

    (The Chichewa enclitic tone shift, 19-21, does not include the root;
    tone doubling's strict span is in two pieces, 3-3 and 5-23, around a
    gap at 4.)
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, all_criteria_count,
                           "tonal", no_evidence_rule=no_evidence)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonal_domains result dict as a human-readable string."""
    return format_positive(result, "tonal")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonal_domains

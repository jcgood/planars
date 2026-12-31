from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import all_criteria_count, derive_positive, format_positive, no_evidence
from planars.schema_values import required_criteria

# Criteria are construction-specific (declared via construction_criteria in
# diagnostics_{lang_id}.yaml) so no single set of required criteria applies to
# all segmental constructions; the tab's own criterion columns are read.
# (diagnostic_classes.yaml's required_criteria for the class is empty.)
_REQUIRED_CRITERIA = required_criteria("segmental")


def derive_segmental_domains(
    tsv_path: Optional[Path] = None,
    strict: bool = True,
    *,
    _data: Optional[Tuple] = None,
) -> Dict[str, object]:
    """Derive segmental phonological domains from a filled segmental TSV.

    Each segmental process is annotated in its own TSV (one construction per
    TSV). Multiple segmental processes in one language may identify different
    spans. Criteria are construction-specific — declared via construction_criteria
    in diagnostics_{lang_id}.yaml — and read from the TSV's own columns. The
    reading is planars/positive_evidence.py's, shared with tonal,
    tonosegmental and intonational.

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    Construction-specific positive-evidence path:

    Each construction declares its own criteria via construction_criteria in
    diagnostics_{lang_id}.yaml. An element counts toward the span when every
    one of its construction's criteria not answered na is in {y, both}, and
    at least one is:

    Single-criterion constructions (e.g. aspiration_prominence, or applies
    for a process whose answers say only whether an element is inside):
      aspirated (or applies) ∈ {y, both} → element counts toward the span.

    Multi-criterion chain constructions (e.g. flapping):
      every one of flapping_left, flapping_internal, flapping_right not
      answered na is in {y, both} → element counts toward the span (the
      flapping chain is unbroken at this element). n at any criterion
      breaks the chain; na is no evidence and does not.

    both counts toward the span in all cases: it indicates variable application
    of the process.

    n and na (decisions.tsv, #347): n means the process does not continue
    past the element (opaque), so it makes a gap; na means the element
    cannot host the process and does not interrupt it (transparent), so it
    is no evidence. An element with every criterion na is left out of its
    position, and a position whose every element is so answered is passed
    over by the strict span.

    Complete: every element in the position with evidence counts toward the span.
    Partial: at least one element counts toward the span.
    Keystone-agnostic: the keystone is an ordinary position, and its own
    answers count like any other's (Chichewa hiatus resolution, root
    answered n: 6–8). Spans are read from the counting positions alone:
    the loose span runs from the leftmost to the rightmost, and the strict
    span is its pieces, more than one where a gap (a position that does
    not count and is not passed over) lies inside. Both are read over complete
    and partial positions. No span when no position counts.

    (Chichewa vowel harmony and hiatus resolution use applies.)
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, all_criteria_count,
                           "segmental", no_evidence_rule=no_evidence)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_segmental_domains result dict as a human-readable string."""
    return format_positive(result, "segmental")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_segmental_domains

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.positive_evidence import all_criteria_count, derive_positive, format_positive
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
    diagnostics_{lang_id}.yaml. An element counts toward the span when ALL of its
    construction's criteria are in {y, both}:

    Single-criterion constructions (e.g. aspiration_prominence, or applies
    for a process whose answers say only whether an element is inside):
      aspirated (or applies) ∈ {y, both} → element counts toward the span.

    Multi-criterion chain constructions (e.g. flapping):
      ALL of flapping_left, flapping_internal, flapping_right ∈ {y, both}
      → element counts toward the span (the flapping chain is unbroken at this
      element). n or na at any criterion breaks the chain.

    both counts toward the span in all cases: it indicates variable application
    of the process. Where a gap lies between a both element and the keystone,
    the strict span leaves it out and the loose span takes it in.

    Complete: ALL elements in the position count toward the span.
    Partial: at least one element counts toward the span.
    The keystone's own answers count.
    Returns six spans: strict, loose and local, each over complete and
    partial positions. The local span runs from the leftmost to the
    rightmost counting position and need not contain the keystone; its
    extended span is the loose span. When the keystone's own answers put
    it outside the domain (answered, and none counts), there is no strict
    or loose span (none) and the local span alone gives the domain.

    (Chichewa vowel harmony and hiatus resolution use applies; hiatus
    resolution's local span, 6-8, excludes the root.)
    """
    return derive_positive(tsv_path, strict, _data, _REQUIRED_CRITERIA, all_criteria_count)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_segmental_domains result dict as a human-readable string."""
    return format_positive(result, "segmental")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_segmental_domains

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.io import load_filled_tsv
from planars.positive_evidence import (all_criteria_count, any_criterion_counts, derive_positive,
                                       format_positive, no_evidence, target_na_not_trigger,
                                       trigger_target_requires)
from planars.schema_values import class_path_of, class_paths, required_criteria

_REQUIRED_CRITERIA = required_criteria("tonal")

# The class's paths (diagnostic_classes.yaml ``paths``): both the
# positive-evidence procedure, differing in what counts as evidence.
APPLIES_PATH = "applies"
TRIGGER_TARGET_PATH = "trigger-target"
if set(class_paths("tonal")) != {APPLIES_PATH, TRIGGER_TARGET_PATH}:
    raise RuntimeError("planars/tonal.py reads the paths applies and trigger-target; "
                       f"diagnostic_classes.yaml declares {sorted(class_paths('tonal'))}")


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

    Two paths, chosen by the tab's own criterion columns against the
    class's ``paths`` (planars.schema_values.class_path_of; a tab that fits
    none is an error). Both are the positive-evidence procedure; they differ
    in what counts as evidence (Jeff, 2026-12-30).

    Diagnostic criteria
    -------------------
    applies : y/n/both/na — applies path: whether the tonal process
              applies to this element. both = sometimes inside the domain.
    target  : y/n/both/na — trigger-target path, for a process that needs
              a tone to act on (Chichewa tone doubling, the enclitic tone
              shift, root-extension high tone): does the process reach
              this element?
    trigger : y/n/both — trigger-target path: does this element bring the
              process about (carry the high tone that doubles, the
              enclitic's high tone that shifts, or the extension's high
              tone forced rightward onto the FV)?

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    Applies path: an element counts toward the span if applies ∈ {y, both}
    (both: sometimes inside the domain). Trigger-target path (target and
    trigger, as tonosegmental's): an element counts if target or trigger ∈
    {y, both}; the domain is the union of the process's targets and the
    tones that bring it about, and a context's minimal form must contain
    a trigger. n: the process does not continue past the element (opaque),
    a gap; na: the element cannot host the process and does not interrupt
    it (transparent; decisions.tsv, #347). On the applies path an element
    answered na is no evidence and leaves its position's k of n. On the
    trigger-target path the transparent element is target na and not a
    trigger, and it still counts in the k of n, as one that does not
    count: its trigger n is evidence (Jeff, 2026-12-30). Complete
    position: every element with evidence counts. Partial position: at
    least one element counts. A position whose every element is
    transparent is passed over by the strict span.
    Keystone-agnostic: the keystone is an ordinary position whose own answer
    counts. The loose span runs from the leftmost to the rightmost counting
    position; the strict span is its pieces (more than one where a gap, a
    position that does not count and is not passed over, lies inside). Both
    are read over complete and partial positions. No span when no position counts.

    (The Chichewa enclitic tone shift, 19-21, does not include the root,
    and its trigger is the enclitic, so a context's minimal form holds one;
    tone doubling's strict span is in two pieces, 3-3 and 5-23, around a
    gap at 4.)

    The result also has ``path`` ("applies" or "trigger-target").
    """
    if _data is None:
        _data = load_filled_tsv(tsv_path, _REQUIRED_CRITERIA, strict=strict)
    path = class_path_of("tonal", _data[3])
    if path == APPLIES_PATH:
        result = derive_positive(None, strict, _data, _REQUIRED_CRITERIA, all_criteria_count,
                                 "tonal", no_evidence_rule=no_evidence)
    else:
        result = derive_positive(None, strict, _data, _REQUIRED_CRITERIA, any_criterion_counts,
                                 "tonal", no_evidence_rule=no_evidence,
                                 pass_over_rule=target_na_not_trigger,
                                 context_requires=trigger_target_requires(list(_data[3])))
    result["path"] = path
    return result


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonal_domains result dict as a human-readable string."""
    return format_positive(result, "tonal")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonal_domains

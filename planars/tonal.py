from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.io import load_filled_tsv
from planars.positive_evidence import check_paths, derive_by_path, format_positive
from planars.schema_values import class_path_of, required_criteria

_REQUIRED_CRITERIA = required_criteria("tonal")

# The class's paths (diagnostic_classes.yaml ``paths``): the two kinds of
# phonological rule (planars/positive_evidence.py RULE_KIND_READINGS) and
# the one whose answers do not separate conditioning from undergoing.
APPLIES_PATH = "applies"
COARSE_PATHS = (APPLIES_PATH,)
check_paths("tonal", COARSE_PATHS)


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

    Three paths, chosen by the tab's own criterion columns against the
    class's ``paths`` (planars.schema_values.class_path_of; a tab that fits
    none is an error). The columns come from the construction's rule kind,
    declared in the language's diagnostics file (``rule_kinds``; Jeff,
    2026-12-31), or from its criteria for the applies path. All three are
    the positive-evidence procedure; they differ in what counts as evidence.

    Diagnostic criteria
    -------------------
    applies     : y/n/both/na — does the element undergo the process? On
                  the applies path, whether the process applies to it at
                  all (the answers do not separate conditioning from
                  undergoing). both = sometimes.
    trigger     : y/n/both — trigger-target path, for a rule whose result
                  is stated in terms of a feature of the trigger (Chichewa
                  tone doubling, the enclitic tone shift, root-extension
                  high tone; Meeussen's Rule, unlike): does this element
                  bring the process about (carry the high tone that
                  doubles, the enclitic's high tone that shifts, the
                  extension's high tone forced onto the FV)?
    environment : y/n/both — environment-target path, for a rule whose
                  elements make up an environment that allows the change,
                  the result not depending on their features: is this
                  element part of that environment?

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    Applies path: an element counts toward the span if applies ∈ {y, both}
    (both: sometimes inside the domain); a context's form needs one counting
    position. Trigger-target and environment-target paths (the two kinds of
    phonological rule, as segmental's; Jeff, 2026-12-31): an element counts
    if it undergoes the process (applies ∈ {y, both}) or conditions it
    (trigger or environment ∈ {y, both}), and a context's minimal form is
    the smallest in which the process applies: it holds a conditioning
    element and an undergoing one, or, on an environment-target tab where no
    element undergoes the process, two environment elements. n: the process
    does not continue past the element (opaque), a gap; na: the element
    cannot host the process and does not interrupt it (transparent;
    decisions.tsv, #347). On the applies path an element answered na is no
    evidence and leaves its position's k of n. On the other two the
    transparent element is applies na and does not condition the process,
    and it still counts in the k of n, as one that does not count: its
    trigger or environment n is evidence (Jeff, 2026-12-30). Complete
    position: every element with evidence counts. Partial position: at least
    one element counts. A position whose every element is transparent is
    passed over by the strict span. Keystone-agnostic: the keystone is an
    ordinary position whose own answer counts. The loose span runs from the
    leftmost to the rightmost counting position; the strict span is its
    pieces (more than one where a gap, a position that does not count and is
    not passed over, lies inside). Both are read over complete and partial
    positions. No span when no position counts.

    (The Chichewa enclitic tone shift, 19-21, does not include the root,
    and its trigger is the enclitic, so a context's minimal form holds one;
    tone doubling's strict span is in two pieces, 3-3 and 5-23, around a
    gap at 4.)

    The result also has ``path``.
    """
    if _data is None:
        _data = load_filled_tsv(tsv_path, _REQUIRED_CRITERIA, strict=strict)
    return derive_by_path("tonal", class_path_of("tonal", _data[3]), COARSE_PATHS, strict,
                          _data, _REQUIRED_CRITERIA)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_tonal_domains result dict as a human-readable string."""
    return format_positive(result, "tonal")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_tonal_domains

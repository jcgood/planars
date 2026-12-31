from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from planars.io import load_filled_tsv
from planars.positive_evidence import check_paths, derive_by_path, format_positive
from planars.schema_values import class_path_of, required_criteria

# Empty in diagnostic_classes.yaml: each path has its own criteria, and the
# tab's own criterion columns are read.
_REQUIRED_CRITERIA = required_criteria("segmental")

# The class's paths (diagnostic_classes.yaml ``paths``): the two kinds of
# phonological rule (planars/positive_evidence.py RULE_KIND_READINGS) and
# those whose answers do not separate conditioning from undergoing.
APPLIES_PATH = "applies"
COARSE_PATHS = (APPLIES_PATH, "aspirated", "flapping")
check_paths("segmental", COARSE_PATHS)


def derive_segmental_domains(
    tsv_path: Optional[Path] = None,
    strict: bool = True,
    *,
    _data: Optional[Tuple] = None,
) -> Dict[str, object]:
    """Derive segmental phonological domains from a filled segmental TSV.

    Each segmental process is annotated in its own TSV (one construction per
    TSV). Multiple segmental processes in one language may identify different
    spans. The reading is planars/positive_evidence.py's, shared with tonal,
    tonosegmental and intonational.

    Paths, chosen by the tab's own criterion columns against the class's
    ``paths`` (planars.schema_values.class_path_of; a tab that fits none is
    an error). The columns come from the construction's rule kind, declared
    in the language's diagnostics file (``rule_kinds``; Jeff, 2026-12-31),
    or, on the other paths, from its criteria (``construction_criteria``):

    - trigger-target (``trigger``, ``applies``): the undergoer's result is
      stated in terms of a feature of the trigger, alike or unlike (Chichewa
      vowel harmony, whose trigger is the root, and the two assimilations).
    - environment-target (``environment``, ``applies``): elements make up an
      environment that allows the change, and the result does not depend on
      their features (Chichewa hiatus resolution, mu-contraction; glide
      insertion, a mutual environment: both sides environment, neither
      undergoes the change).
    - applies, aspirated, flapping: answers that do not separate
      conditioning from undergoing (``applies`` alone; English aspiration;
      English flapping's three-criterion chain).

    Span rule (mirrors diagnostic_classes.yaml)
    -------------------------------------------
    Positive-evidence procedure, by path.

      Trigger-target (trigger, applies) and environment-target (environment,
      applies), the two kinds of phonological rule (Jeff, 2026-12-31): an
      element counts toward the span if it undergoes the process (applies
      in {y, both}) or conditions it (trigger or environment in {y, both}).
      An element answered applies na that does not condition the process
      is transparent: passed over, and still in its position's k of n, as
      one that does not count (its trigger or environment n is evidence). A
      context's minimal form is the smallest in which the process applies:
      it holds a conditioning element and an undergoing one, or, on an
      environment-target tab where no element undergoes the process, two
      environment elements (mutual environment).

      Applies, aspirated and flapping (answers that do not separate
      conditioning from undergoing): an element counts toward the span
      when every one of its criteria not answered na is in {y, both}, and
      at least one is. One criterion: aspirated (or applies) in {y, both}.
      Flapping's chain: every one of flapping_left, flapping_internal,
      flapping_right not answered na is in {y, both}; n at any criterion
      breaks the chain, na is no evidence and does not. A context's form
      needs one counting position.

      both counts toward the span in all cases: it indicates variable application
      of the process.

      n and na (decisions.tsv, #347): n means the process does not continue
      past the element (opaque), so it makes a gap; na means the element
      cannot host the process and does not interrupt it (transparent), so it
      is no evidence. On the last three paths an element with every
      criterion na is left out of its position. A position whose every
      element is transparent is passed over by the strict span.

      Complete: every element in the position with evidence counts toward the span.
      Partial: at least one element counts toward the span.
      Keystone-agnostic: the keystone is an ordinary position, and its own
      answers count like any other's (Chichewa hiatus resolution, root
      answered n: 6–8). Spans are read from the counting positions alone:
      the loose span runs from the leftmost to the rightmost, and the strict
      span is its pieces, more than one where a gap (a position that does
      not count and is not passed over) lies inside. Both are read over complete
      and partial positions. No span when no position counts.

    The result also has ``path``.
    """
    if _data is None:
        _data = load_filled_tsv(tsv_path, _REQUIRED_CRITERIA, strict=strict)
    return derive_by_path("segmental", class_path_of("segmental", _data[3]), COARSE_PATHS,
                          strict, _data, _REQUIRED_CRITERIA)


def format_result(result: Dict[str, object]) -> str:
    """Format a derive_segmental_domains result dict as a human-readable string."""
    return format_positive(result, "segmental")


# Standard entry point used by generate_notebooks.py to call each module's main
# derive function without a per-module name mapping. New analysis modules must
# define this alias pointing to their primary derive function.
derive = derive_segmental_domains

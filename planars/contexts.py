"""A language's contexts, and the spans each gives a class read by
positive evidence.

A *context* is a kind of clause a language's verbs occur in whose form
fixes which planar positions can be filled and which must be (Chichewa: the
imperative can fill only the object marker, the root, the extensions, the
final vowel and the 2pl -ni; the root and the final vowel must be filled).
Contexts are declared once per language, at the top of its diagnostics
file (Jeff, 2026-12-29; generalising English phrasal_accent's
``obligatory_positions``)::

    contexts:
      imperative:
        possible: [v:om, v:verbstem, v:unprodext, ..., v:fv, v:2pl]
        obligatory: [v:verbstem, v:fv]
      declarative:
        possible: all
        obligatory: [v:sm, v:verbstem, v:fv]

Positions are written by name (so a renumbered planar changes nothing);
``possible: all`` is every position of the planar. Obligatory positions must
be possible, and the keystone must be possible in every context.

Why: one tab per phenomenon gives a class's maximum from its answers, but a
domain's minimum depends on the smallest form the context allows. Each
context gives two spans per tab, read from the tab's partial positions (at
least one element counts toward the span):

- **minimal**: from the keystone outward over the context's obligatory
  positions, the ones the context leaves out skipped (they are empty), up to
  the first obligatory position that does not count (Chichewa penultimate
  lengthening in the imperative: 10–19);
- **maximal**: the same over the context's possible positions (Chichewa
  tone doubling in the imperative: 9–19, the 2pl -ni not counting).

Which classes get them: ``schemas/terms.yaml``'s ``context_analyses``
(planars/reports.py adds the rows). The derive functions stay as they are:
this module is given their positions.

Where it is read from: ``coded_data/{lang}/lang_setup/diagnostics_{lang}.yaml``,
locally, and in Colab the copy sync-diagnostics-yaml puts on Drive, which
``planars/from_sheets.py`` downloads to the same place. A language whose
file is missing has contexts *unknown* (None), never "none".
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Mapping, Optional, Set, Tuple

import pandas as pd
import yaml

from planars.schema_values import KEYSTONE_NAME
from planars.spans import blocked_span

ALL = "all"

Contexts = Dict[str, Dict[str, Set[int]]]


def parse_contexts(raw, name_to_number: Mapping[str, int]) -> Contexts:
    """``{context: {"possible": {positions}, "obligatory": {positions}}}``
    from the diagnostics file's ``contexts`` value (None or absent: {}).
    Raises ValueError, saying what to fix, on anything it cannot place."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("'contexts' must map each context's name to its positions")
    keystone = name_to_number.get(KEYSTONE_NAME)
    out: Contexts = {}
    for context, spec in raw.items():
        where = f"contexts.{context}"
        if not isinstance(spec, dict) or set(spec) != {"possible", "obligatory"}:
            raise ValueError(f"{where} must have exactly 'possible' and 'obligatory'")
        sets = {}
        for part in ("possible", "obligatory"):
            value = spec[part]
            if value == ALL:
                sets[part] = set(name_to_number.values())
                continue
            if not isinstance(value, list) or not value:
                raise ValueError(f"{where}.{part} must be a list of position names or '{ALL}'")
            unknown = [v for v in value if str(v) not in name_to_number]
            if unknown:
                raise ValueError(f"{where}.{part} names positions not in the planar: {unknown}")
            sets[part] = {name_to_number[str(v)] for v in value}
        if not sets["obligatory"] <= sets["possible"]:
            raise ValueError(f"{where}: obligatory positions must also be possible")
        if keystone is not None and keystone not in sets["possible"]:
            raise ValueError(f"{where}: the keystone ({KEYSTONE_NAME}) must be possible")
        out[str(context)] = sets
    return out


def planar_names(planar_path: Path) -> Dict[str, int]:
    """``{Position_Name: Position}`` from a planar file."""
    df = pd.read_csv(planar_path, sep="\t", dtype=str, keep_default_na=False)
    return {r["Position_Name"]: int(r["Position"]) for _, r in df.iterrows()}


def load_contexts(lang_dir: Path) -> Optional[Contexts]:
    """The language's contexts, read from its diagnostics and planar files
    under ``lang_dir`` (a ``coded_data/{lang}`` folder). None when the
    diagnostics file is missing (unknown, e.g. a notebook before the first
    sync-diagnostics-yaml); {} when it declares none."""
    lang = Path(lang_dir).name
    setup = Path(lang_dir) / "lang_setup"
    diag = setup / f"diagnostics_{lang}.yaml"
    if not diag.exists():
        return None
    data = yaml.safe_load(diag.read_text(encoding="utf-8")) or {}
    if "contexts" not in data:
        return {}
    return parse_contexts(data["contexts"], planar_names(setup / f"planar_{lang}.tsv"))


def context_spans(contexts: Contexts, counting: Set[int],
                  keystone_pos: int) -> Dict[str, Dict[str, Tuple[int, int]]]:
    """``{context: {"context_minimal_span": span, "context_maximal_span":
    span}}``: from the keystone outward over the context's obligatory
    (minimal) or possible (maximal) positions, skipping the others, up to
    the first that does not count. ``counting`` is the tab's partial
    positions."""
    out = {}
    for name, sets in contexts.items():
        spans = {}
        for key, part in (("context_minimal_span", "obligatory"),
                          ("context_maximal_span", "possible")):
            positions = sets[part] - {keystone_pos}
            spans[key] = blocked_span(positions, positions - set(counting), keystone_pos)
        out[name] = spans
    return out

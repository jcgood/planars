"""A language's contexts, and the spans each gives a class read by
positive evidence.

A *context* is a kind of clause a language's verbs occur in whose form
fixes which planar positions can be filled and which must be (Chichewa: the
affirmative imperative can fill the object marker, the root, the
extensions, the final vowel and the 2pl -ni, and beyond the verb the
enclitics, objects and the zones before the subject and after the objects,
but not the subject marker, tense-aspect or the subject; the root and the
final vowel must be filled). Contexts are declared once per language, at
the top of its diagnostics file (Jeff, 2026-12-29; generalising English
phrasal_accent's ``obligatory_positions``)::

    contexts:
      aff_imperative_2pl:
        possible: [v:presubj, v:om, v:verbstem, ..., v:fv, v:2pl, v:enc, ...]
        obligatory: [v:verbstem, v:fv, v:2pl]
      nonimperative:
        possible: all
        obligatory: [v:sm, v:verbstem, v:fv]

Positions are written by name (so a renumbered planar changes nothing);
``possible: all`` is every position of the planar. Obligatory positions must
be possible, and the keystone must be possible in every context.

Why: one tab per phenomenon gives a class's maximum from its answers, but a
domain's minimum depends on the smallest form the context allows. A *form*
of a context is its obligatory positions plus some of its other possible
ones. Each context gives two spans per tab, read from the tab's partial
positions (at least one element counts toward the span):

- **minimal**: the span in the smallest form of the context in which the
  process applies (Jeff, 2026-12-30). On a conditioned reading
  (segmental's and tonal's trigger-target and environment-target tabs,
  tonosegmental; planars/positive_evidence.py) the process applies in a
  form that holds a conditioning element (trigger or environment) and an
  undergoing one, or, on an environment-target tab where nothing
  undergoes it, two environment elements (Jeff, 2026-12-31); on a tab
  whose answers do not separate the two, in a form that holds a counting
  position (``ContextEvidence.requires``). The smallest form adds the fewest
  positions to the obligatory ones; where several forms tie, each gives a
  minimal span (identical spans are given once, with every form that
  gives it). Chichewa penultimate lengthening in the imperative: root and
  final vowel, 10–19; tone doubling: it needs a high tone before the
  root, so the object marker is added, 9–19.
- **maximal**: the span in the context's largest form, every possible
  position (tone doubling in the imperative: 9–19, the 2pl -ni not
  counting).

How the span is read in a form follows the class's keystone_relation:
keystone-inherent, from the keystone outward over the form's positions (the
others are empty, so skipped) up to the first that does not count;
keystone-agnostic, from the process's own positions within the form, its
leftmost to its rightmost counting position (the root need not count). A
context in which the process cannot apply (no form holds what it needs)
gives no span.

Which classes get them: ``schemas/terms.yaml``'s ``context_analyses``
(planars/reports.py adds the rows). The derive functions stay as they are:
this module is given their positions.

Where it is read from: ``coded_data/{lang}/lang_setup/diagnostics_{lang}.yaml``,
locally, and in Colab the copy sync-diagnostics-yaml puts on Drive, which
``planars/from_sheets.py`` downloads to the same place. A language whose
file is missing has contexts *unknown* (None), never "none".
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Dict, FrozenSet, List, Mapping, Optional, Set, Tuple

import pandas as pd
import yaml

from planars.schema_values import KEYSTONE_AGNOSTIC, KEYSTONE_INHERENT, KEYSTONE_NAME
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


@dataclass(frozen=True)
class ContextEvidence:
    """What a tab gives its context spans: ``counting``, its partial
    positions; ``requires``, what a form must hold for the process to
    apply, as (a position set, how many of its positions the form must
    hold) pairs (two environment positions for a mutual environment, one
    otherwise); ``relation``, the class's keystone_relation; ``keystone``,
    the keystone's position."""
    counting: FrozenSet[int]
    requires: Tuple[Tuple[FrozenSet[int], int], ...]
    relation: str
    keystone: int


Span = Optional[Tuple[int, int]]


def smallest_forms(sets: Dict[str, Set[int]], evidence: ContextEvidence) -> List[FrozenSet[int]]:
    """The smallest forms of a context in which the process applies: its
    obligatory positions (and, in a keystone-inherent class, the keystone)
    plus the fewest possible positions that meet every requirement in
    ``evidence.requires`` (hold at least its count of its positions). Every
    tied form, in position order; [] when no form of the context meets
    them."""
    base = set(sets["obligatory"])
    if evidence.relation == KEYSTONE_INHERENT:
        base.add(evidence.keystone)
    optional = set(sets["possible"]) - base
    unmet = []
    for positions, count in evidence.requires:
        need = count - len(set(positions) & base)
        if need > 0:
            if len(set(positions) & optional) < need:
                return []
            unmet.append((set(positions), count))
    pool = sorted({p for r, _ in unmet for p in r if p in optional})
    most = sum(count for _, count in unmet)
    for size in range(most + 1):
        forms = [frozenset(base | set(added)) for added in combinations(pool, size)
                 if all(len(r & (base | set(added))) >= count for r, count in unmet)]
        if forms:
            return forms
    raise AssertionError("unreachable: its count of positions per unmet set always meets them")


def span_in_form(form: FrozenSet[int], evidence: ContextEvidence) -> Span:
    """The tab's span in one form of a context, read as its keystone_relation
    says (module docstring); None if no position of the form counts."""
    if evidence.relation == KEYSTONE_INHERENT:
        positions = set(form) - {evidence.keystone}
        return blocked_span(positions, positions - set(evidence.counting), evidence.keystone)
    if evidence.relation == KEYSTONE_AGNOSTIC:
        inside = set(form) & set(evidence.counting)
        return (min(inside), max(inside)) if inside else None
    raise ValueError(f"context spans: no reading for keystone_relation {evidence.relation!r}")


def context_spans(contexts: Contexts, evidence: ContextEvidence) -> Dict[str, Dict[str, list]]:
    """``{context: {"minimal": [(forms, span), ...], "maximal": span}}``.
    ``minimal`` holds one entry per distinct span of the smallest forms in
    which the process applies, with the forms that give it (tied forms);
    [] when it cannot apply in the context, and then ``maximal`` is None
    too."""
    out = {}
    for name, sets in contexts.items():
        minimal: Dict[Span, List[FrozenSet[int]]] = {}
        for form in smallest_forms(sets, evidence):
            span = span_in_form(form, evidence)
            if span is not None:
                minimal.setdefault(span, []).append(form)
        largest = frozenset(set(sets["possible"]) | ({evidence.keystone}
                                                     if evidence.relation == KEYSTONE_INHERENT else set()))
        out[name] = {
            "minimal": [(forms, span) for span, forms in minimal.items()],
            "maximal": span_in_form(largest, evidence) if minimal else None,
        }
    return out


def added_positions(form: FrozenSet[int], sets: Dict[str, Set[int]]) -> List[int]:
    """The positions a form adds to its context's obligatory ones."""
    return sorted(set(form) - set(sets["obligatory"]))

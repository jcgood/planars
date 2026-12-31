"""Author classifications: an author's grouping of a language's tabs beside
the framework's domain types, and the span table column each gives.

The classifications are defined once, in ``schemas/classifications.yaml``
(name, author, source, ``normative: false``, ordered categories with their
definitions, and optional named groups of categories). They never change a
class's own ``domain_type``: they record one author's analysis so that it
can be compared with the framework's, and borrowed (Jeff, 2026-12-30; the
first is ``jcgood_length``, the ms.'s "length" type).

A language assigns its tabs in its diagnostics file, at the top level::

    classifications:
      jcgood_length:
        free_occurrence: length            # every tab of the class
        metrical:                          # or one category per tab
          penultimate_lengthening: phonological
          disyllabic_minimality: length

A class's value is a category for all its tabs, or a mapping from each of
its constructions to a category. Explicit, never a default: a language
that uses a classification must assign every tab with spans of every class
it codes (a feeder tab takes none), and each name must be a class and
construction it codes and a
category of the classification (``parse_assignments`` raises otherwise;
validate-coding's diagnostics check and check-codebook read it). That the
author is in people.yaml is check-codebook's (people.yaml lives in
planars-data).

Each classification is one column of the span table, named for it
(planars/reports.py): the tab's category, "" for a language that does not
use it. The laminar groupings read a classification's categories and
groups (laminar/planars_groupings.py) rather than typing them.
"""
from __future__ import annotations

import functools
from importlib.resources import files as _res_files
from pathlib import Path
from typing import Dict, List, Mapping, Optional

import yaml

Assignments = Dict[str, Dict[tuple, str]]   # {classification: {(class, construction): category}}


@functools.lru_cache(maxsize=1)
def _definitions_text() -> str:
    return _res_files("schemas").joinpath("classifications.yaml").read_text(encoding="utf-8")


def definitions() -> Dict[str, dict]:
    """``{name: entry}`` from schemas/classifications.yaml, each entry
    checked: a name, a source, ``normative: false``, at least one category,
    each with a definition, and groups naming only its categories."""
    raw = (yaml.safe_load(_definitions_text()) or {}).get("classifications")
    if not isinstance(raw, list):
        raise ValueError("schemas/classifications.yaml: 'classifications' must be a list")
    out = {}
    for entry in raw:
        name = entry.get("name")
        where = f"schemas/classifications.yaml {name!r}"
        if not name or name in out:
            raise ValueError(f"{where}: every classification needs a name of its own")
        if entry.get("normative") is not False:
            raise ValueError(f"{where}: normative must be false (a classification never "
                             "changes a class's domain type)")
        if not entry.get("source"):
            raise ValueError(f"{where}: needs a source")
        cats = [c.get("name") for c in entry.get("categories") or []]
        if not cats or not all(cats) or len(set(cats)) != len(cats):
            raise ValueError(f"{where}: needs categories, each named once")
        if not all((c.get("definition") or "").strip() for c in entry["categories"]):
            raise ValueError(f"{where}: every category needs a definition")
        for group in entry.get("groups") or []:
            stray = sorted(set(group.get("categories") or []) - set(cats))
            if not group.get("name") or not group.get("label") or stray or not group.get("categories"):
                raise ValueError(f"{where}: group {group.get('name')!r} needs a name, a label and "
                                 f"categories of this classification (not {stray})")
        out[name] = entry
    return out


def names() -> List[str]:
    """Every classification's name, in file order: the span table's columns."""
    return list(definitions())


def categories(name: str) -> List[str]:
    """A classification's categories, in display order."""
    return [c["name"] for c in definitions()[name]["categories"]]


def groups(name: str) -> List[dict]:
    """A classification's groups: ``[{"name", "label", "categories"}]``."""
    return [dict(g) for g in definitions()[name].get("groups") or []]


def parse_assignments(raw, coded: Mapping[str, List[str]]) -> Assignments:
    """``{classification: {(class, construction): category}}`` from a
    diagnostics file's ``classifications`` value (None or absent: {}).
    ``coded`` is ``{class: [construction, ...]}``, what the language codes.
    Raises ValueError, saying what to fix, on anything it cannot place."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("'classifications' must map each classification to its assignments")
    defs = definitions()
    out: Assignments = {}
    for cname, by_class in raw.items():
        where = f"classifications.{cname}"
        if cname not in defs:
            raise ValueError(f"{where}: no such classification in schemas/classifications.yaml "
                             f"(known: {sorted(defs)})")
        if not isinstance(by_class, dict):
            raise ValueError(f"{where} must map each class to a category")
        allowed = set(categories(cname))
        got: Dict[tuple, str] = {}
        for cls, value in by_class.items():
            if cls not in coded:
                raise ValueError(f"{where}.{cls}: the language codes no class {cls!r}")
            per = value if isinstance(value, dict) else {con: value for con in coded[cls]}
            for con, cat in per.items():
                if con not in coded[cls]:
                    raise ValueError(f"{where}.{cls}.{con}: {cls} has no construction {con!r}")
                if cat not in allowed:
                    raise ValueError(f"{where}.{cls}.{con}: {cat!r} is not a category of "
                                     f"{cname} ({sorted(allowed)})")
                got[(cls, con)] = str(cat)
        missing = sorted(f"{cls}/{con}" for cls, cons in coded.items() for con in cons
                         if (cls, con) not in got)
        if missing:
            raise ValueError(f"{where}: every tab must be assigned; missing {missing}")
        out[str(cname)] = got
    return out


def coded_tabs(data: dict) -> Dict[str, List[str]]:
    """``{class: [construction, ...]}`` from a parsed diagnostics file: the
    tabs with spans, so a feeder tab (``produces_spans: false``,
    planars.reports.span_constructions) is neither required nor allowed."""
    from planars.reports import span_constructions
    out = {}
    for cls, entry in (data.get("classes") or {}).items():
        cons = list((entry or {}).get("constructions") or ["general"])
        spans = span_constructions(cls)
        out[cls] = [c for c in cons if spans is None or c in spans]
    return out


def load_assignments(lang_dir: Path) -> Optional[Assignments]:
    """The language's assignments, read from its diagnostics file under
    ``lang_dir``; None when the file is missing (unknown), {} when it uses
    no classification."""
    lang = Path(lang_dir).name
    diag = Path(lang_dir) / "lang_setup" / f"diagnostics_{lang}.yaml"
    if not diag.exists():
        return None
    data = yaml.safe_load(diag.read_text(encoding="utf-8")) or {}
    return parse_assignments(data.get("classifications"), coded_tabs(data))

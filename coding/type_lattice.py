"""type-lattice: the diagnostics' type lattice, drawn from what the schema
and the code already say (step 1 of the type hierarchy, Jeff, 2026-12-30).

Every diagnostic class, and each path of a class with more than one, is a
leaf typed along four dimensions, HPSG-style (each leaf inherits one value
from each dimension). Nothing here is declared: each value is read from its
one source, and a class the command cannot place is an error, never a
default.

- **KEYSTONE**: inherent or agnostic, the class's ``keystone_relation``
  (schemas/diagnostic_classes.yaml). "[NEEDS REVIEW]" is shown as such.
- **DOMAIN**: the class's ``domain_type`` (same file).
- **PROCEDURE**: how the spans are found, read from the analysis module
  itself (planars/reports.py ``_CLASS_HANDLERS`` names it): the shared
  span-building function its code calls (``PROCEDURE_OF``). A module that
  calls two (metrical) gives one leaf per procedure, its paths; one that
  calls none is an error. A class with no analysis module (no span rule
  yet) is a leaf with PROCEDURE "none".
- **EXTENT FROM**: where a leaf's minimal/maximal pair comes from:
  ``contexts`` (the class is in terms.yaml ``context_analyses`` and the
  leaf reads positive evidence, the positions contexts are read from),
  ``boundaries`` (the blocked-span procedure: two blocking conditions),
  ``edges-vs-dependents`` (the free-form-edges procedure), else ``none``.

The document also lists what the lattice shows, computed, not written:
classes that fit no cell, span keys that say minimal/maximal for a leaf
whose EXTENT FROM is none (another sense of the words), pairs of dimensions
where one value fixes the other, and criteria defined for a class that the
class does not declare. The dry run also prints the criteria a class
declares that no language codes (read from planars-data, so kept out of the
document).

Step 2 (``schemas/types.yaml`` as the source the code runs from) is Jeff's
call once he and Adam have seen this picture; until then this command only
draws.

Usage:
    python -m coding type-lattice           # print the document
    python -m coding type-lattice --apply   # write docs/type-lattice.md

tests/test_type_lattice.py fails when the committed document is out of
date, so a change to the schema or a module's procedure shows up there.
"""
from __future__ import annotations

import argparse
import ast
import inspect
import itertools
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "type-lattice.md"

# The procedure each shared span-building function stands for. The lens of
# the picture: a module is placed by the functions its code calls, so a
# renamed function, or a module that calls none of these, fails here.
PROCEDURE_OF = {
    "derive_positive":     "positive-evidence",
    "blocked_span":        "blocked-span",
    "strict_span":         "outward-from-keystone",
    "loose_span":          "outward-from-keystone",
    "classify_form":       "deviation",
    "bound_keystone_span": "free-form-edges",
}
PROCEDURES = ("positive-evidence", "blocked-span", "outward-from-keystone",
              "deviation", "free-form-edges", "none")
EXTENTS = ("contexts", "boundaries", "edges-vs-dependents", "none")
EXTENT_OF_PROCEDURE = {"blocked-span": "boundaries", "free-form-edges": "edges-vs-dependents"}
DIMENSIONS = ("KEYSTONE", "DOMAIN", "PROCEDURE", "EXTENT FROM")
_EXTENT_WORDS = ("minimal", "maximal", "maximum", "minimum")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m coding type-lattice",
                                description="Draw the diagnostics' type lattice into docs/type-lattice.md.")
    p.add_argument("--apply", action="store_true", help="write docs/type-lattice.md")
    return p


def _yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def module_procedures(derive_fn) -> List[str]:
    """The procedures a class's analysis module calls, in PROCEDURES order.
    Raises ValueError for a module that calls none."""
    source = Path(inspect.getsourcefile(derive_fn))
    called = set()
    for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            f = node.func
            called.add(f.id if isinstance(f, ast.Name) else getattr(f, "attr", None))
    found = {PROCEDURE_OF[name] for name in called if name in PROCEDURE_OF}
    if not found:
        raise ValueError(f"{source.name}: calls none of {sorted(PROCEDURE_OF)}; "
                         "add its procedure to coding/type_lattice.py PROCEDURE_OF")
    return [p for p in PROCEDURES if p in found]


def _span_keys(label_map: dict, class_name: str) -> List[str]:
    """The result keys terms.yaml's span_label_map names for the class: its
    own entry and one per declared path ({class}_{path}, hyphens as
    underscores); a nested entry, such as subspanrepetition's categories, by
    its inner keys."""
    from planars.schema_values import class_paths
    keys = []
    entries = [class_name] + [f"{class_name}_{p.replace('-', '_')}" for p in class_paths(class_name)]
    for entry_name in entries:
        for k, v in (label_map.get(entry_name) or {}).items():
            keys.extend(v if isinstance(v, dict) else [k])
    return keys


def leaves(root: Path = ROOT) -> List[Dict[str, str]]:
    """One dict per leaf: Class, Path, the four dimensions, and Span_Keys."""
    from planars.reports import _CLASS_HANDLERS
    classes = _yaml(root / "schemas" / "diagnostic_classes.yaml")["classes"]
    terms = _yaml(root / "schemas" / "terms.yaml")
    label_map = terms["span_label_map"]
    context_classes = set(label_map["context_analyses"])
    out = []
    for cls in classes:
        name = cls["name"]
        for field in ("keystone_relation", "domain_type"):
            if field not in cls:
                raise ValueError(f"diagnostic_classes.yaml: {name} has no {field}")
        procedures = (module_procedures(_CLASS_HANDLERS[name][0])
                      if name in _CLASS_HANDLERS else ["none"])
        for proc in procedures:
            if proc == "positive-evidence" and name in context_classes:
                extent = "contexts"
            else:
                extent = EXTENT_OF_PROCEDURE.get(proc, "none")
            out.append({
                "Class": name,
                "Path": proc if len(procedures) > 1 else "",
                "KEYSTONE": str(cls["keystone_relation"]),
                "DOMAIN": str(cls["domain_type"]),
                "PROCEDURE": proc,
                "EXTENT FROM": extent,
                "Span_Keys": ", ".join(_span_keys(label_map, name)),
            })
    return out


def _leaf_name(leaf: dict) -> str:
    return f"{leaf['Class']} ({leaf['Path']} path)" if leaf["Path"] else leaf["Class"]


def _criteria_in_use(root: Path) -> Dict[str, set]:
    """{class: criteria some real language codes} (synth* languages left out)."""
    used: Dict[str, set] = defaultdict(set)
    for path in sorted((root / "coded_data").glob("*/lang_setup/diagnostics_*.yaml")):
        if path.parent.parent.name.startswith("synth"):
            continue
        for class_name, entry in (_yaml(path).get("classes") or {}).items():
            entry = entry or {}
            used[class_name].update(entry.get("criteria") or {})
            for crit in (entry.get("construction_criteria") or {}).values():
                used[class_name].update(crit or {})
    return used


def findings(leaf_list: List[Dict[str, str]], root: Path = ROOT) -> List[str]:
    """What the lattice shows, as sentences."""
    out = []
    for leaf in leaf_list:
        if leaf["KEYSTONE"] not in ("inherent", "agnostic"):
            out.append(f"**Fits no KEYSTONE cell:** {_leaf_name(leaf)} is "
                       f"{leaf['KEYSTONE']} (no spans derived until decided).")
        if leaf["PROCEDURE"] == "none":
            out.append(f"**Fits no PROCEDURE cell:** {_leaf_name(leaf)} has no analysis "
                       "module, so no span rule.")
        named = [k for k in leaf["Span_Keys"].split(", ") if any(w in k for w in _EXTENT_WORDS)]
        if leaf["EXTENT FROM"] == "none" and named:
            out.append(f"**Another sense of minimal/maximal:** {_leaf_name(leaf)} reports "
                       f"{', '.join(named)}, but takes its extent from none of contexts, "
                       "boundaries or edges-vs-dependents.")
    out.append("**EXTENT FROM is not independent of PROCEDURE:** boundaries is the "
               "blocked-span procedure's alone and edges-vs-dependents the free-form-edges "
               "procedure's (this command reads them so); only contexts crosses procedures "
               "in principle, and so far only positive-evidence leaves take it.")
    for a, b in itertools.permutations(DIMENSIONS, 2):
        if {a, b} == {"PROCEDURE", "EXTENT FROM"}:
            continue  # read partly from each other (above)
        mapping = defaultdict(set)
        for leaf in leaf_list:
            mapping[leaf[a]].add(leaf[b])
        if len(mapping) > 1 and all(len(v) == 1 for v in mapping.values()):
            pairs = "; ".join(f"{k} → {next(iter(v))}" for k, v in sorted(mapping.items()))
            out.append(f"**{a} fixes {b}:** every leaf with the same {a} has the same "
                       f"{b} ({pairs}). Either the two are one dimension here, or the "
                       "languages so far do not separate them.")
    classes = {c["name"]: c for c in _yaml(root / "schemas" / "diagnostic_classes.yaml")["classes"]}
    criteria = _yaml(root / "schemas" / "diagnostic_criteria.yaml")
    for analysis in criteria.get("analyses", []):
        cls = classes.get(analysis["name"])
        if cls is None:
            continue
        declared = set(cls.get("required_criteria") or []) | set(cls.get("optional_criteria") or [])
        stray = sorted({c["name"] for c in analysis.get("diagnostic_criteria") or []} - declared)
        if stray:
            out.append(f"**Defined but not appropriate to its class:** {analysis['name']}: "
                       f"{', '.join(stray)} (in diagnostic_criteria.yaml, not in the class's "
                       "required or optional criteria).")
    return out


def language_findings(root: Path = ROOT) -> List[str]:
    """Criteria a class declares that no real language codes. Read from
    planars-data, so printed by the command, not written into the document
    (which would then change with every language's data)."""
    classes = {c["name"]: c for c in _yaml(root / "schemas" / "diagnostic_classes.yaml")["classes"]}
    used = _criteria_in_use(root)
    out = []
    for name, cls in classes.items():
        if name not in used:
            continue
        declared = set(cls.get("required_criteria") or []) | set(cls.get("optional_criteria") or [])
        unused = sorted(declared - used[name])
        if unused:
            out.append(f"Declared but coded by no language: {name}: {', '.join(unused)}.")
    return out


def _grid(leaf_list, row_dim, col_dim, row_values, col_values) -> List[str]:
    cells = defaultdict(list)
    for leaf in leaf_list:
        cells[(leaf[row_dim], leaf[col_dim])].append(_leaf_name(leaf))
    rows = [v for v in row_values if any(leaf[row_dim] == v for leaf in leaf_list)]
    rows += sorted({leaf[row_dim] for leaf in leaf_list} - set(rows))
    lines = [f"| {row_dim} \\ {col_dim} | " + " | ".join(col_values) + " |",
             "|---|" + "---|" * len(col_values)]
    for r in rows:
        lines.append(f"| {r} | " + " | ".join(", ".join(cells[(r, c)]) or "·"
                                             for c in col_values) + " |")
    return lines


def _mermaid(leaf_list) -> List[str]:
    lines = ["```mermaid", "graph LR"]
    ids = {}
    for dim in DIMENSIONS:
        values = sorted({leaf[dim] for leaf in leaf_list})
        did = dim.replace(" ", "_")
        lines.append(f'  {did}["{dim}"]')
        for v in values:
            vid = f"{did}_{''.join(ch if ch.isalnum() else '_' for ch in v)}"
            ids[(dim, v)] = vid
            lines.append(f'  {did} --> {vid}["{v}"]')
    for i, leaf in enumerate(leaf_list):
        lid = f"leaf{i}"
        lines.append(f'  {lid}(["{_leaf_name(leaf)}"])')
        for dim in DIMENSIONS:
            lines.append(f"  {ids[(dim, leaf[dim])]} --- {lid}")
    lines.append("```")
    return lines


def render(root: Path = ROOT) -> str:
    leaf_list = leaves(root)
    out = [
        "# The diagnostics' type lattice",
        "",
        "_Generated by `python -m coding type-lattice --apply` from "
        "`schemas/diagnostic_classes.yaml`, `schemas/terms.yaml` and the analysis "
        "modules; do not edit by hand. How each value is read: the module docstring "
        "of `coding/type_lattice.py`._",
        "",
        "Each class, or each path of a class with more than one, is a leaf; it takes "
        "one value from each of four dimensions. This is a picture of what is already "
        "there (step 1); nothing in it is declared, and whether the dimensions become "
        "a declared hierarchy (`schemas/types.yaml`, step 2) is still to be decided.",
        "",
        "## Leaves",
        "",
        "| Leaf | " + " | ".join(DIMENSIONS) + " |",
        "|---|" + "---|" * len(DIMENSIONS),
    ]
    for leaf in leaf_list:
        out.append(f"| {_leaf_name(leaf)} | " + " | ".join(leaf[d] for d in DIMENSIONS) + " |")
    out += ["", "## KEYSTONE × PROCEDURE", ""]
    out += _grid(leaf_list, "KEYSTONE", "PROCEDURE", ("inherent", "agnostic"), PROCEDURES)
    out += ["", "## PROCEDURE × EXTENT FROM", ""]
    out += _grid(leaf_list, "PROCEDURE", "EXTENT FROM", PROCEDURES, EXTENTS)
    out += ["", "## The lattice", ""]
    out += _mermaid(leaf_list)
    out += ["", "## What it shows", ""]
    out += [f"- {f}" for f in findings(leaf_list, root)] or ["- Nothing out of place."]
    return "\n".join(out) + "\n"


def main(args=None) -> None:
    if args is None:
        args = build_parser().parse_args()
    text = render()
    if not args.apply:
        print(text)
        for line in language_findings():
            print(line)
        print("Dry run: add --apply to write docs/type-lattice.md.")
        return
    old = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else None
    if old == text:
        print("docs/type-lattice.md is up to date.")
        return
    OUTPUT.write_text(text, encoding="utf-8")
    print("Wrote docs/type-lattice.md.")


if __name__ == "__main__":
    main()
    sys.exit(0)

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
  calls none is an error. A class with no analysis module is a leaf whose
  PROCEDURE (and EXTENT FROM) is the marker ``[NO SPAN RULE]``.
- **EXTENT FROM**: where a leaf's minimal/maximal pair comes from, by its
  procedure (``EXTENT_RULE``, one entry per procedure; an unregistered one
  is an error): ``contexts`` (positive evidence, for a class in terms.yaml
  ``context_analyses``; positive evidence outside it is an error),
  ``boundaries`` (blocked-span: two blocking conditions),
  ``edges-vs-dependents`` (free-form-edges). Outward-from-keystone and
  deviation give no pair: the marker ``[UNPLACED]`` when the class's span
  keys still say minimal/maximal (a sense the lattice has no type for),
  else ``[NO TYPE YET]``.

**Markers, not types (Jeff, 2026-12-31).** A gap is never drawn as a type
such as "none": the picture is for seeing the system and where work is
needed. Each marker (``MARKERS``, with what it asks for) is bracketed and
drawn grey and dashed: ``[NEEDS REVIEW]`` (the schema's, a person must
decide), ``[NO SPAN RULE]``, ``[UNPLACED]``, ``[NO TYPE YET]``. The document
lists the leaves at each under "Where work is needed".

The document also lists what the lattice shows, computed, not written:
where work is needed, leaves the four dimensions cannot tell apart, pairs of
dimensions where one value fixes the other, and criteria defined for a
class that the class does not declare. The dry run also prints the criteria a class
declares that no language codes (read from planars-data, so kept out of the
document).

Step 2 (``schemas/types.yaml`` as the source the code runs from) is Jeff's
call once he and Adam have seen this picture; until then this command only
draws.

The picture is drawn HPSG-style (Jeff, 2026-12-31; the handbook's
conventions, ``hierarchy_tex``) into ``docs/diagnostics-type-hierarchy.tex``
and built into the PDF beside it with latexmk. Leaves with the same four
types are one leaf type there, and the document lists them.

Usage:
    python -m coding type-lattice           # print the document
    python -m coding type-lattice --apply   # write the document, the .tex and the PDF

tests/test_type_lattice.py fails when the committed document or .tex is out
of date, or the PDF was built from another .tex (its keywords carry the
source's fingerprint, read without TeX), so a change to the schema or a
module's procedure shows up there.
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

from planars.schema_values import construction_criteria_of

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "type-lattice.md"

# The procedure each shared span-building function stands for. The lens of
# the picture: a module is placed by the functions its code calls, so a
# renamed function, or a module that calls none of these, fails here.
PROCEDURE_OF = {
    "derive_positive":     "positive-evidence",
    "derive_conditioned":  "positive-evidence",
    "derive_by_path":      "positive-evidence",
    "blocked_span":      "blocked-span",
    "strict_span":         "outward-from-keystone",
    "loose_span":          "outward-from-keystone",
    "classify_form":       "deviation",
    "bound_keystone_span": "free-form-edges",
}
# Markers: where a leaf has no type yet, and what that asks for. Never a
# type: drawn grey and dashed, listed under "Where work is needed".
NEEDS_REVIEW = "[NEEDS REVIEW]"   # written so in diagnostic_classes.yaml
NO_SPAN_RULE = "[NO SPAN RULE]"
UNPLACED = "[UNPLACED]"
NO_TYPE_YET = "[NO TYPE YET]"
MARKERS = {
    NEEDS_REVIEW: "a value the schema marks for a person to decide",
    NO_SPAN_RULE: "no analysis module yet, so nothing to read a procedure or extent from",
    UNPLACED: "the class reports a minimal/maximal sense the lattice has no type for",
    NO_TYPE_YET: "no minimal/maximal pair; whether that is a type of its own is open",
}
KEYSTONE_VALUES = ("inherent", "agnostic", NEEDS_REVIEW)
PROCEDURES = ("positive-evidence", "blocked-span", "outward-from-keystone",
              "deviation", "free-form-edges", NO_SPAN_RULE)
EXTENTS = ("contexts", "boundaries", "edges-vs-dependents", UNPLACED, NO_TYPE_YET, NO_SPAN_RULE)
# Where each procedure's minimal/maximal pair comes from. Every procedure
# has an entry (an unregistered one is an error, never a default); None:
# it gives no pair, so the leaf gets UNPLACED or NO_TYPE_YET (leaves()).
EXTENT_RULE = {
    "positive-evidence":     "contexts",
    "blocked-span":          "boundaries",
    "free-form-edges":       "edges-vs-dependents",
    "outward-from-keystone": None,
    "deviation":             None,
    NO_SPAN_RULE:            NO_SPAN_RULE,
}
if set(EXTENT_RULE) != set(PROCEDURES):
    raise RuntimeError(f"EXTENT_RULE must cover exactly PROCEDURES {PROCEDURES}")


def is_marker(value: str) -> bool:
    return value in MARKERS
DIMENSIONS = ("KEYSTONE", "DOMAIN", "PROCEDURE", "EXTENT FROM")
_EXTENT_WORDS = ("minimal", "maximal", "maximum", "minimum")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m coding type-lattice",
                                description="Draw the diagnostics' type lattice into docs/type-lattice.md "
                                            "and the HPSG-style docs/diagnostics-type-hierarchy.pdf.")
    p.add_argument("--apply", action="store_true",
                   help="write docs/type-lattice.md, docs/diagnostics-type-hierarchy.tex and its PDF")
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
        if str(cls["keystone_relation"]) not in KEYSTONE_VALUES:
            raise ValueError(f"diagnostic_classes.yaml: {name}'s keystone_relation "
                             f"{cls['keystone_relation']!r} is none of {list(KEYSTONE_VALUES)}")
        procedures = (module_procedures(_CLASS_HANDLERS[name][0])
                      if name in _CLASS_HANDLERS else [NO_SPAN_RULE])
        keys = _span_keys(label_map, name)
        for proc in procedures:
            extent = EXTENT_RULE[proc]
            if extent == "contexts" and name not in context_classes:
                raise ValueError(f"{name}: reads positive evidence but is not in terms.yaml "
                                 "span_label_map.context_analyses, so its extent cannot be "
                                 "placed; add it there, or register its procedure")
            if extent is None:
                extent = (UNPLACED if any(w in k for k in keys for w in _EXTENT_WORDS)
                          else NO_TYPE_YET)
            out.append({
                "Class": name,
                "Path": proc if len(procedures) > 1 else "",
                "KEYSTONE": str(cls["keystone_relation"]),
                "DOMAIN": str(cls["domain_type"]),
                "PROCEDURE": proc,
                "EXTENT FROM": extent,
                "Span_Keys": ", ".join(keys),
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
            for crit in construction_criteria_of(class_name, entry).values():
                used[class_name].update(crit or {})
    return used


def findings(leaf_list: List[Dict[str, str]], root: Path = ROOT) -> List[str]:
    """What the lattice shows, as sentences."""
    out = []
    for s in species(leaf_list):
        if len(s["names"]) > 1:
            out.append(f"**The four dimensions cannot tell these apart:** {', '.join(s['names'])} "
                       f"(all {' / '.join(s['types'][d] for d in DIMENSIONS)}).")
    out.append("**EXTENT FROM is not independent of PROCEDURE:** each procedure has one "
               "extent source or none (EXTENT_RULE); contexts could cross procedures in "
               "principle, but so far only positive-evidence leaves take it.")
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


def work_needed(leaf_list: List[Dict[str, str]]) -> List[str]:
    """One line per marker in use: what it asks for, and in which dimension
    of which leaves (for UNPLACED, the span keys that say minimal/maximal)."""
    out = []
    for marker, meaning in MARKERS.items():
        parts = []
        for dim in DIMENSIONS:
            hit = [leaf for leaf in leaf_list if leaf[dim] == marker]
            if not hit:
                continue
            names = []
            for leaf in hit:
                named = [k for k in leaf["Span_Keys"].split(", ")
                         if any(w in k for w in _EXTENT_WORDS)]
                names.append(f"{_leaf_name(leaf)} ({', '.join(named)})"
                             if marker == UNPLACED and named else _leaf_name(leaf))
            parts.append(f"{dim} of {', '.join(names)}")
        if parts:
            out.append(f"**{marker}** ({meaning}): {'; '.join(parts)}.")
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


# ── The HPSG-style picture (Jeff, 2026-12-31) ───────────────────────────────
# Drawn the way type hierarchies are in the HPSG handbook (Müller et al.,
# langsci 259; its langsci-forest-setup.sty "type hierarchy" and
# "partition" styles): the top type; each dimension a partition, its name in
# small caps in a box; the partition's types in italics beneath it; and the
# leaf types at the bottom, each with a line to one type in every partition
# (multiple inheritance). Classes whose types are the same in every
# dimension are one leaf type, listed together: the picture cannot tell them
# apart, which is itself a finding.

TOP_TYPE = "diagnostic-class"
# One colour per partition, for its box and its lines, so the lines into a
# leaf can be told apart (the handbook's are black; with 36 lines, colour helps).
_DIMENSION_COLOURS = ("blue!60!black", "green!45!black", "red!60!black", "orange!80!black")
_CM_PER_CHAR = 0.19        # rough width of an italic character at \small
_GAP = 0.45                # between neighbouring nodes in a row, in cm
_DIMENSION_GAP = 1.2       # between one partition's types and the next's


def _tex(text: str) -> str:
    return (text.replace("\\", r"\textbackslash{}").replace("_", r"\_")
            .replace("&", r"\&").replace("#", r"\#").replace("%", r"\%"))


def species(leaf_list) -> List[Dict]:
    """The leaf types: one per distinct combination of the four dimensions,
    with every leaf (class or path) that has it, in leaf order."""
    groups: Dict[tuple, List[str]] = {}
    for leaf in leaf_list:
        groups.setdefault(tuple(leaf[d] for d in DIMENSIONS), []).append(_leaf_name(leaf))
    return [{"types": dict(zip(DIMENSIONS, key)), "names": names} for key, names in groups.items()]


def _width(lines: List[str]) -> float:
    return max(len(s) for s in lines) * _CM_PER_CHAR + 0.3


def _place(values_by_dim: Dict[str, List[str]]) -> tuple:
    """x (cm) of each type and partition, laying the partitions out left to
    right in DIMENSIONS order and each one's types in the order given."""
    type_x: Dict[tuple, float] = {}
    partition_x: Dict[str, float] = {}
    x = 0.0
    for dim in DIMENSIONS:
        values = values_by_dim[dim]
        for v in values:
            w = _width([v])
            x += w / 2
            type_x[(dim, v)] = x
            x += w / 2 + _GAP
        partition_x[dim] = (type_x[(dim, values[0])] + type_x[(dim, values[-1])]) / 2
        x += _DIMENSION_GAP - _GAP
    return type_x, partition_x, x - _DIMENSION_GAP


def _spread(kinds: List[Dict], span: float) -> float:
    """Lay the leaf types out in their order, centred under ``span``;
    returns the row's width."""
    widths = [_width(s["names"]) for s in kinds]
    total = sum(widths) + _GAP * (len(kinds) - 1)
    lx = (span - total) / 2 if total < span else 0.0
    for s, w in zip(kinds, widths):
        s["x"] = lx + w / 2
        lx += w + _GAP
    return total


SWEEPS = 6   # rounds of reordering; the layout settles in two or three


def hierarchy_layout(leaf_list) -> Dict:
    """Where everything goes: x (cm) for each partition, type and leaf type.
    The partitions stay in DIMENSIONS order. Within them the types, and the
    leaf types in their row, are ordered by the barycentre heuristic for
    layered drawings: each leaf type by the mean x of the types it inherits
    from, then each type by the mean x of its leaf types, a few rounds
    (``SWEEPS``), which keeps lines short and crossings few. Ties keep a
    fixed order (PROCEDURES and EXTENTS where the command has one, else
    alphabetical; leaves by name), so the same schema draws the same
    picture."""
    order = {"PROCEDURE": PROCEDURES, "EXTENT FROM": EXTENTS,
             "KEYSTONE": ("inherent", "agnostic")}
    values_by_dim = {}
    for dim in DIMENSIONS:
        used = {leaf[dim] for leaf in leaf_list}
        known = [v for v in order.get(dim, ()) if v in used]
        values_by_dim[dim] = known + sorted(used - set(known))
    rank = {dim: {v: i for i, v in enumerate(vs)} for dim, vs in values_by_dim.items()}
    kinds = species(leaf_list)
    for _ in range(SWEEPS):
        type_x, partition_x, span = _place(values_by_dim)
        for s in kinds:
            s["bary"] = sum(type_x[(d, s["types"][d])] for d in DIMENSIONS) / len(DIMENSIONS)
        kinds.sort(key=lambda s: (round(s["bary"], 6), s["names"]))
        _spread(kinds, span)
        for dim in DIMENSIONS:
            def centre(v, dim=dim):
                xs = [s["x"] for s in kinds if s["types"][dim] == v]
                return sum(xs) / len(xs)
            values_by_dim[dim] = sorted(values_by_dim[dim],
                                        key=lambda v, dim=dim: (round(centre(v), 6), rank[dim][v]))
    type_x, partition_x, span = _place(values_by_dim)
    for s in kinds:
        s["bary"] = sum(type_x[(d, s["types"][d])] for d in DIMENSIONS) / len(DIMENSIONS)
    kinds.sort(key=lambda s: (round(s["bary"], 6), s["names"]))
    total = _spread(kinds, span)
    return {"type_x": type_x, "partition_x": partition_x, "species": kinds,
            "width": max(span, total)}


def hierarchy_tex(root: Path = ROOT) -> str:
    """The standalone LaTeX (TikZ) source of the picture. The last line of
    its preamble carries a fingerprint of the rest, which the build puts in
    the PDF's keywords, so a test can tell a stale PDF without TeX."""
    leaf_list = leaves(root)
    lay = hierarchy_layout(leaf_list)
    ids = {}
    body = [r"\begin{tikzpicture}[",
            r"  type/.style={font=\small\itshape, inner sep=2pt},",
            r"  partition/.style={font=\small\scshape, draw, inner sep=3pt},",
            r"  leaf/.style={font=\small\itshape, align=center, inner sep=2pt, anchor=north},",
            r"  marker/.style={font=\small\upshape, text=black!55, draw=black!40, dashed, inner sep=2pt},",
            r"  inherit/.style={line width=.45pt}]"]
    body.append(f"\\node[type] (top) at ({lay['width'] / 2:.2f},0) {{{TOP_TYPE}}};")
    for i, dim in enumerate(DIMENSIONS):
        colour = _DIMENSION_COLOURS[i]
        pid = f"p{i}"
        body.append(f"\\node[partition, draw={colour}, text={colour}] ({pid}) at "
                    f"({lay['partition_x'][dim]:.2f},-1.4) {{{dim.lower()}}};")
        body.append(f"\\draw[inherit] (top.south) -- ({pid}.north);")
        for j, ((d, v), x) in enumerate(t for t in lay["type_x"].items() if t[0][0] == dim):
            tid = f"t{i}x{j}"
            ids[(d, v)] = (tid, "black!40, dashed" if is_marker(v) else colour)
            style, edge = ("marker", "black!40, dashed") if is_marker(v) else ("type", colour)
            body.append(f"\\node[{style}] ({tid}) at ({x:.2f},-2.6) {{{_tex(v)}}};")
            body.append(f"\\draw[inherit, {edge}] ({pid}.south) -- ({tid}.north);")
    for k, s in enumerate(lay["species"]):
        lid = f"l{k}"
        names = r" \\ ".join(_tex(n) for n in s["names"])
        body.append(f"\\node[leaf] ({lid}) at ({s['x']:.2f},-8.5) {{{names}}};")
        for dim in DIMENSIONS:
            tid, colour = ids[(dim, s["types"][dim])]
            body.append(f"\\draw[inherit, {colour}, opacity=.75] ({tid}.south) -- ({lid}.north);")
    body.append(r"\end{tikzpicture}")
    body_text = "\n".join(body) + "\n"
    from coding import file_door
    stamp = file_door.fingerprint(body_text)
    head = [
        "% Generated by `python -m coding type-lattice --apply` (coding/type_lattice.py) from",
        "% schemas/diagnostic_classes.yaml, schemas/terms.yaml and the analysis modules.",
        "% Do not edit by hand. The picture: docs/diagnostics-type-hierarchy.pdf.",
        r"\documentclass[border=8pt]{standalone}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{tikz}",
        f"\\usepackage[pdfkeywords={{{stamp}}}]{{hyperref}}",
        r"\begin{document}",
    ]
    return "\n".join(head) + "\n" + body_text + r"\end{document}" + "\n"


def hierarchy_stamp(tex: str) -> str:
    """The fingerprint a hierarchy source carries (its pdfkeywords)."""
    import re
    found = re.search(r"pdfkeywords=\{([^}]*)\}", tex)
    if not found:
        raise ValueError("the hierarchy source carries no pdfkeywords fingerprint")
    return found.group(1)


def pdf_stamp(pdf: Path) -> str:
    """The fingerprint in a built PDF's keywords ("" if none)."""
    from pypdf import PdfReader
    return str((PdfReader(str(pdf)).metadata or {}).get("/Keywords", "") or "")


def build_pdf(tex: str, out: Path) -> None:
    """Build the PDF with latexmk in a temporary folder (no aux files in
    docs/) and copy it to ``out``. Raises when TeX is missing or fails."""
    import shutil
    import subprocess
    import tempfile
    if shutil.which("latexmk") is None:
        raise RuntimeError("latexmk is not installed, so the PDF cannot be built here; "
                           "run this on a machine with TeX")
    with tempfile.TemporaryDirectory() as work:
        src = Path(work) / HIERARCHY_TEX.name
        src.write_text(tex, encoding="utf-8")
        done = subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error",
                               src.name], cwd=work, capture_output=True, text=True)
        built = src.with_suffix(".pdf")
        if done.returncode != 0 or not built.exists():
            raise RuntimeError(f"latexmk failed:\n{done.stdout[-2000:]}")
        shutil.copyfile(built, out)


HIERARCHY_TEX = ROOT / "docs" / "diagnostics-type-hierarchy.tex"
HIERARCHY_PDF = ROOT / "docs" / "diagnostics-type-hierarchy.pdf"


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
    out += ["", "## The hierarchy", "",
            "[diagnostics-type-hierarchy.pdf](diagnostics-type-hierarchy.pdf), drawn as HPSG "
            "type hierarchies are (Müller et al., langsci 259): the top type, each dimension a "
            "partition (boxed, small caps), its types beneath it, and the leaf types at the "
            "bottom, each inheriting one type from every partition. Classes whose types are "
            "the same in all four dimensions are one leaf type, listed together. Source: "
            "[diagnostics-type-hierarchy.tex](diagnostics-type-hierarchy.tex)."]
    out += ["", "## Where work is needed", "",
            "Bracketed values are markers, not types: each says what the leaf still needs. "
            "In the picture they are grey and dashed.", ""]
    out += [f"- {line}" for line in work_needed(leaf_list)] or ["- Nowhere: every leaf is typed."]
    out += ["", "## What it shows", ""]
    out += [f"- {f}" for f in findings(leaf_list, root)] or ["- Nothing out of place."]
    return "\n".join(out) + "\n"


def main(args=None) -> None:
    if args is None:
        args = build_parser().parse_args()
    text, tex = render(), hierarchy_tex()
    if not args.apply:
        print(text)
        for line in language_findings():
            print(line)
        print("Dry run: add --apply to write docs/type-lattice.md, "
              "docs/diagnostics-type-hierarchy.tex and its PDF.")
        return
    for path, new in ((OUTPUT, text), (HIERARCHY_TEX, tex)):
        if path.exists() and path.read_text(encoding="utf-8") == new:
            print(f"{path.relative_to(ROOT)} is up to date.")
        else:
            path.write_text(new, encoding="utf-8")
            print(f"Wrote {path.relative_to(ROOT)}.")
    if HIERARCHY_PDF.exists() and pdf_stamp(HIERARCHY_PDF) == hierarchy_stamp(tex):
        print(f"{HIERARCHY_PDF.relative_to(ROOT)} is up to date.")
        return
    try:
        build_pdf(tex, HIERARCHY_PDF)
    except RuntimeError as exc:
        sys.exit(f"{HIERARCHY_PDF.relative_to(ROOT)} not built: {exc}")
    print(f"Built {HIERARCHY_PDF.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
    sys.exit(0)

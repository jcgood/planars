"""A language's contributor charts: two PDFs, by class and by domain type.

docs/laminar-analysis-plan.md decision 6 and Phase 4b. Charts for
contributors checking their own data, drawn after the daily refresh and put
on Drive by ``python -m coding laminar-charts`` (coding/laminar_charts.py,
which decides when to draw and does the uploading; this module only draws).

**What is drawn.** For a planars language, the two datasets with every span
(``CONTRIBUTOR_DATASETS``: ``<lang>_classes_all`` and ``<lang>_types_all``),
exported **without** the permutation tests (they are for the analysis,
run weekly, and take nearly all the time) and rendered with every chart the
renderer draws from such a bundle. Built from the annotation in a folder the
caller gives (a temporary one): derived and redrawn, so nothing is stored.

**One PDF per dataset.** The renderer writes one file per chart (about 300
for English); a contributor gets them as one PDF instead: a first page
saying what it is and listing the chapters, then the chapters in ``PARTS``
order, each opened by a divider page saying what its charts show and
listing them with their page numbers, and a bookmark for each chapter and
chart. Which chapter a chart is in and its title are the renderer's, set
where it adds the chart (``render_planarsviz.R``'s chart_table(), the
manifest's ``part`` and ``title`` columns); a part ``PARTS`` doesn't list
fails. Each page gets a strip added above it with the chart's title, and
the dataset, the date it was drawn, how complete the annotation was and
what it was drawn from (the code version and the language's change-log
position; the first page has the whole stamp, ``coding.versions.stamp_text``,
Phase 10 unit 18), so a page printed or shared alone still says what it is. The strip is added to
the page, not drawn into the chart, so the charts themselves are the same
as everywhere else (Chichewa's and CCDB's reference images are unaffected).

**The weekly analysis** (Phase 4d, ``python -m coding laminar-analysis``)
draws its PDFs here too, one dataset at a time (``draw_dataset`` with
``permutations``): the same PDF, with the tests' charts, a title naming
the selection, and a first page saying it is the analysis.

**A chapter's figures** (chapters/build.py, the results chapter) are a few
charts drawn alone from a committed bundle: ``draw_charts``.

**When to redraw** is ``fingerprint()``: the two domains files (the spans,
which is all a chart is drawn from apart from the planar file) plus the
planar file and the chart code (git's record of the code the charts are
drawn by: ``chart_code_files()``, the laminar modules the chart commands
import, read from their imports, with the renderer and ``planarsviz/``;
documentation is left out; in a copy with no git history, the same record
worked out from the files, ``code_version()``). Completeness and the planars-data commit are
left out, so annotation that changes no span redraws nothing, and nor does
a change to a laminar module the charts never import.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from laminar.charts import export_command, render_command
from laminar.datasets import REPO, dataset_settings
from laminar.planars_language import (
    dataset_name, input_texts, parse_dataset, planar_file, span_table, write_inputs,
)
from planars.languages import get_display_name

# grouping -> selection: the two datasets a contributor gets.
CONTRIBUTOR_DATASETS = {"classes": "all", "types": "all"}
GROUPING_WORDS = {"classes": "by class", "types": "by domain type"}

# The renderer's parts (render_planarsviz.R's chart_table()), in the order
# the PDF shows them: (chapter title, what its charts show). A part not
# listed here fails rather than being left out or put at the end unnamed.
# The combined forest comes first: it is the one chart that shows every
# test at once. Every family on its own comes last: there can be hundreds.
PARTS = {
    "overview": ("The combined forest",
                 "Every family of every test drawn as one stacked forest (darker where more "
                 "families share a branch, thicker where more tests give the span), the same "
                 "coloured by domain type, and the single trees that sum it up."),
    "spans": ("Spans",
              "Each test's span over the planar structure: all tests together, grouped, "
              "and one group at a time."),
    "boundaries": ("Boundaries",
                   "Where spans start and stop, and how strongly each position is an edge."),
    "forests": ("Forests by group",
                "The families of one group of tests at a time (a domain type, a class or a "
                "bundle of them), each forest stacked like the combined one."),
    "exemplary": ("Exemplary trees",
                  "A handful of families chosen to differ from each other, each with the "
                  "tests behind its spans."),
    "counts": ("Counts",
               "How many families the tests allow, by group and in all."),
    "tests": ("Statistical tests",
              "Whether the patterns could come about by chance."),
    "families": ("Every family on its own",
                 "Each family of each forest drawn by itself, in the order of the forests above."),
}

STRIP_POINTS = 34          # height of the strip added above a page up to...
STRIP_BASE_WIDTH = 600     # ...this wide (points); wider pages scale it up
DIVIDER_LIST_MAX = 40      # a divider lists at most this many lines
# What the charts are drawn by (code_version()): these modules and every
# laminar module they import, followed to the end; the renderer; the R
# package. Only the starting points are named: the rest is read from the
# import statements, so a module added to the exporter is counted without
# anyone listing it, and one the charts never run (a standalone analysis
# script) changes nothing.
_ENTRY_MODULES = ("laminar.charts", "laminar.contributor_charts", "laminar.planars_language")
_RENDER_CODE = ("laminar/render_planarsviz.R", "planarsviz")


class DrawingFailed(RuntimeError):
    """The exporter or the renderer failed; the message has the end of its
    output."""


@dataclass
class Drawn:
    """One dataset drawn: its PDF and how many charts are in it."""
    grouping: str
    dataset: str
    pdf: bytes
    n_charts: int


def contributor_datasets(lang_id: str) -> dict[str, str]:
    """grouping -> dataset name."""
    return {g: dataset_name(lang_id, g, s) for g, s in CONTRIBUTOR_DATASETS.items()}


def _laminar_imports(path: Path) -> set[str]:
    """The laminar modules a module imports, anywhere in it (a function's
    own imports too), as dotted names."""
    import ast
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names if a.name.split(".")[0] == "laminar"}
        elif isinstance(node, ast.ImportFrom):
            base = "laminar" if node.level else (node.module or "")
            if node.level and node.module:
                base = f"laminar.{node.module}"
            if base.split(".")[0] != "laminar":
                continue
            names.add(base)
            # `from laminar import charts` names a module, not an attribute.
            names |= {f"{base}.{a.name}" for a in node.names
                      if (REPO / f"{base}.{a.name}".replace(".", "/")).with_suffix(".py").exists()}
    return names


def chart_code_files() -> list[str]:
    """The repository paths of the code the charts are drawn by
    (``_ENTRY_MODULES`` and every laminar module they import, the renderer,
    planarsviz/), sorted."""
    seen: set[str] = set()
    todo = list(_ENTRY_MODULES)
    while todo:
        module = todo.pop()
        if module in seen:
            continue
        seen.add(module)
        path = REPO / (module.replace(".", "/") + ".py")
        if not path.exists():
            path = REPO / module.replace(".", "/") / "__init__.py"
        if not path.exists():
            raise DrawingFailed(f"The chart code imports {module}, which has no file.")
        todo += sorted(_laminar_imports(path) - seen)
    files = {str((REPO / (m.replace(".", "/") + ".py")).relative_to(REPO)) for m in seen
             if (REPO / (m.replace(".", "/") + ".py")).exists()}
    return sorted(files | {"laminar/__init__.py"} | set(_RENDER_CODE))


def _tree_lines_from_files(paths: list[str]) -> list[str]:
    """What ``git ls-tree -r HEAD -- paths`` prints, worked out from the
    files themselves: for a copy with no git history, such as the software
    record on Zenodo (a ``git archive`` of the release tag), whose files are
    the tag's. Each line is the mode, ``blob``, the hash git gives the
    file's bytes and the path, in git's order (by path)."""
    files = []
    for rel in paths:
        path = REPO / rel
        files += ([p for p in path.rglob("*") if p.is_file() or p.is_symlink()] if path.is_dir()
                  else [path] if path.exists() or path.is_symlink() else [])
    lines = []
    for path in files:
        rel = path.relative_to(REPO).as_posix()
        if path.is_symlink():
            mode, data = "120000", os.readlink(path).encode("utf-8")
        else:
            mode = "100755" if os.access(path, os.X_OK) else "100644"
            data = path.read_bytes()
        blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        lines.append((rel.encode("utf-8"), f"{mode} blob {blob}\t{rel}"))
    return [line for _key, line in sorted(lines)]


def code_version() -> str:
    """git's record of the chart code as committed (``chart_code_files()``),
    as one hash: changes when one of those code files does, not when the
    documentation beside it does (``coding.versions.is_result_code``) and
    not when a laminar module the charts never import does. In a copy with
    no git history (the software record) the same record is worked out from
    the files (``_tree_lines_from_files``), so the value is the same."""
    from coding.versions import is_result_code
    if (REPO / ".git").exists():
        done = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "HEAD", "--",
                               *chart_code_files()], capture_output=True, text=True)
        if done.returncode != 0 or not done.stdout.strip():
            raise DrawingFailed("Could not read the chart code's version from git: "
                                + (done.stderr.strip() or done.stdout.strip() or "no files"))
        lines = done.stdout.splitlines()
    else:
        lines = _tree_lines_from_files(chart_code_files())
        if not lines:
            raise DrawingFailed(f"No chart code in {REPO} to read a version from.")
    code = [line for line in lines if is_result_code(line.split("\t", 1)[1])]
    return hashlib.sha256("\n".join(code).encode("utf-8")).hexdigest()


def fingerprint(lang_id: str, table) -> str:
    """What the contributor charts are drawn from, as one hash: the two
    domains files, the planar file and the chart code. `table` is the span
    table (planars_language.span_table)."""
    digest = hashlib.sha256()
    for grouping, selection in CONTRIBUTOR_DATASETS.items():
        domains_text, _record = input_texts(lang_id, table, grouping, selection)
        digest.update(domains_text.encode("utf-8"))
    digest.update(planar_file(lang_id).read_bytes())
    digest.update(code_version().encode("utf-8"))
    return digest.hexdigest()


def _run(cmd: list[str], what: str) -> None:
    done = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    if done.returncode != 0:
        tail = "\n".join((done.stdout + done.stderr).rstrip().splitlines()[-15:])
        raise DrawingFailed(f"{what} failed (exit code {done.returncode}):\n{tail}")


def draw(lang_id: str, work: Path, date: str, table=None) -> list[Drawn]:
    """Draw both contributor datasets in `work` and return their PDFs.
    `date` (YYYY-MM-DD) goes on every page."""
    table = span_table(lang_id) if table is None else table
    return [draw_dataset(lang_id, dataset, work, date, table)
            for dataset in contributor_datasets(lang_id).values()]


def export_dataset(lang_id: str, dataset: str, work: Path, table, permutations: int = 0) -> Path:
    """The analysis half of ``draw_dataset``: write the dataset's domains
    file in ``work / "domains"`` (returned) and export its bundle into
    ``work / "chart_data"``, without drawing. ``laminar-analysis --check``
    runs this alone, since drawing takes most of the time."""
    domains = work / "domains"
    write_inputs(lang_id, apply=True, out_dir=domains, datasets=[dataset], table=table)
    _run(export_command(dataset, dataset_settings(dataset), permutations,
                        domains=domains / f"domains_{dataset}.tsv", output_dir=work / "chart_data"),
         f"Exporting {dataset}")
    return domains


def draw_dataset(lang_id: str, dataset: str, work: Path, date: str, table,
                 permutations: int = 0) -> Drawn:
    """Export and draw one dataset in `work` and return its PDF. With
    `permutations`, every permutation test runs with that many draws each
    and the PDF is the weekly analysis's (its first page says so); the
    bundle is left in ``work / "chart_data" / dataset``
    (coding/laminar_analysis.py commits it)."""
    _lang, grouping, selection = parse_dataset(dataset)
    domains = export_dataset(lang_id, dataset, work, table, permutations)
    bundles, charts = work / "chart_data", work / "charts"
    _run(render_command(dataset, None, None, bundle_dir=bundles, output_dir=charts),
         f"Drawing {dataset}")
    source = (domains / f"source_{dataset}.json").read_text(encoding="utf-8")
    pdf, n = combine(charts / dataset, dataset, grouping, lang_id, date, source,
                     analysis=(selection, permutations) if permutations else None)
    return Drawn(grouping, dataset, pdf, n)


def draw_charts(bundle_data: Path, dataset: str, charts: list[str]) -> dict[str, tuple[bytes, str]]:
    """Draw only `charts` (the renderer's names, chart_table()) from the
    bundle whose data folder is `bundle_data` (``.../<dataset>/data``), into
    a temporary folder: {chart: (its PDF, its title)}. For a chapter's
    figures (chapters/build.py); the bundle is only read."""
    with tempfile.TemporaryDirectory(prefix="chapter_figures_") as tmp:
        out = Path(tmp)
        _run(render_command(dataset, "pdf", ",".join(charts), bundle_dir=bundle_data.parent.parent,
                            output_dir=out), f"Drawing {', '.join(charts)} for {dataset}")
        rows = {row["chart"]: row for row in _manifest(out / dataset, dataset)}
        missing = [c for c in charts if c not in rows]
        if missing:
            raise DrawingFailed(f"The renderer drew no {', '.join(missing)} for {dataset}.")
        return {c: ((out / dataset / rows[c]["file"]).read_bytes(), rows[c]["title"]) for c in charts}


# ── One PDF ─────────────────────────────────────────────────────────────────

def _completeness(source_json: str) -> str:
    import json
    record = json.loads(source_json)
    filled, total = record["annotation_cells_filled"], record["annotation_cells_total"]
    pct = f" ({100 * filled / total:.0f}%)" if total else ""
    return f"{filled} of {total} annotation cells filled{pct}"


def _drawn_from(source_json: str, lang_id: str) -> tuple[str, str]:
    """What the charts were drawn from (the source record's stamp, Phase 10
    unit 18): in full for the first page, and short for each page's strip
    (the code version and the language's change-log position), which must
    fit on the narrowest chart."""
    import json
    from coding import versions
    s = json.loads(source_json)["stamp"]
    short = f"code {s['code']['version']}, data line {s['languages'][lang_id]['position']}"
    return versions.stamp_text(s), short


def _html_pdf(body: str, width: float, height: float | None, css: str = "") -> bytes:
    from weasyprint import HTML
    size = f"{width:.2f}pt {height:.2f}pt" if height else "A4"
    page_css = (f"@page {{ size: {size}; margin: {'0' if height else '2cm'}; }} "
                "body { font-family: sans-serif; } " + css)
    return HTML(string=f"<html><head><style>{page_css}</style></head>"
                       f"<body>{body}</body></html>").write_pdf()


def _strip_scale(width: float) -> float:
    """Charts run from 7 to over 40 inches wide; the strip grows with the
    page so its title reads at the chart's own scale."""
    return max(1.0, width / STRIP_BASE_WIDTH)


def _strip(width: float, chart_title: str, stamp: str) -> bytes:
    """A strip `width` points wide: the chart's title, and under it the stamp."""
    s = _strip_scale(width)
    css = (f"p {{ margin: 0; padding: 0 {8 * s:.1f}pt; white-space: nowrap; overflow: hidden; }} "
           f"p.t {{ padding-top: {4 * s:.1f}pt; font-size: {11 * s:.1f}pt; font-weight: bold; color: #222; }} "
           f"p.s {{ font-size: {8 * s:.1f}pt; color: #666; }}")
    return _html_pdf(f'<p class="t">{html.escape(chart_title)}</p>'
                     f'<p class="s">{html.escape(stamp)}</p>', width, STRIP_POINTS * s, css)


_PAGE_CSS = ("h1 { font-size: 20pt; } h2 { font-size: 14pt; } p { font-size: 11pt; } "
             "table { border-collapse: collapse; font-size: 9.5pt; width: 100%; } "
             "td { padding: 1pt 4pt; vertical-align: top; } td.n { text-align: right; width: 4em; }")


def _contents(rows: list[tuple[str, int]]) -> str:
    return ("<table>" + "".join(f'<tr><td>{html.escape(text)}</td><td class="n">{page}</td></tr>'
                                for text, page in rows) + "</table>")


CONTRIBUTOR_COVER = (
    "These charts are drawn from the annotation by the project's tooling whenever the "
    "spans it gives change, to help you check your data: a span that looks wrong usually "
    "means a cell that needs another look. They leave out the statistical tests, which "
    "are run separately for the analysis.")

# What each selection keeps (planars_language.SELECTIONS), for the weekly
# analysis's titles and first page.
SELECTION_WORDS = {
    "all": "every span",
    "complete": "spans over complete positions",
    "partial": "spans over partial positions",
    "distinct": "every span, a construction's identical spans counted once",
}


def analysis_cover(selection: str, permutations: int) -> str:
    return (f"The weekly analysis of the annotation: {SELECTION_WORDS[selection]}, with the "
            f"statistical tests ({permutations} random draws each). Drawn by the "
            "project's tooling each week the spans change; the data behind them is kept in "
            "planars-data. Not for checking the annotation: the contributor charts in the "
            "language's folder are drawn daily for that.")


def _cover(title: str, stamp: str, parts: list[tuple[str, int, int]],
           text: str = CONTRIBUTOR_COVER) -> bytes:
    """parts: (chapter title, number of charts, first page)."""
    body = (f"<h1>{html.escape(title)}</h1><p>{html.escape(stamp)}</p>"
            f"<p>{html.escape(text)}</p>"
            "<p>Each chapter starts with a page listing its charts; the bookmarks go to any "
            "chapter or chart.</p><h2>Chapters</h2>"
            + _contents([(f"{i}. {name} ({n} chart{'s' if n != 1 else ''})", page)
                         for i, (name, n, page) in enumerate(parts, start=1)]))
    return _html_pdf(body, 0, None, _PAGE_CSS)


def _divider(number: int, part: str, charts: list[tuple[str, int, int]]) -> bytes:
    """A chapter's first page. charts: (title, first page, last page). Long
    lists (every family on its own) are shown one line per group of titles
    sharing what comes before their colon."""
    name, what = PARTS[part]
    lines = [(t, str(a)) for t, a, _b in charts]
    if len(lines) > DIVIDER_LIST_MAX:
        groups: dict[str, list[tuple[int, int]]] = {}
        for t, a, b in charts:
            groups.setdefault(t.split(":")[0], []).append((a, b))
        lines = [(f"{g} ({len(p)} chart{'s' if len(p) != 1 else ''})",
                  f"{p[0][0]}–{p[-1][1]}" if len(p) > 1 else str(p[0][0]))
                 for g, p in groups.items()]
    body = (f"<h1>{number}. {html.escape(name)}</h1><p>{html.escape(what)}</p>"
            + _contents(lines))
    return _html_pdf(body, 0, None, _PAGE_CSS)


def _manifest(chart_dir: Path, dataset: str) -> list[dict[str, str]]:
    path = chart_dir / f"{dataset}_planarsviz_manifest.tsv"
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def combine(chart_dir: Path, dataset: str, grouping: str, lang_id: str, date: str,
            source_json: str, analysis: tuple[str, int] | None = None) -> tuple[bytes, int]:
    """One PDF of every chart the renderer listed in its manifest: a first
    page, a divider opening each chapter, bookmarks, and a strip above each
    chart page. Returns the PDF and the number of charts. `analysis`
    (selection, permutations) makes it the weekly analysis's: its title
    names the selection and its first page says what it is."""
    from pypdf import PdfReader, PdfWriter, Transformation

    rows = _manifest(chart_dir, dataset)
    by_part: dict[str, list[dict[str, str]]] = {part: [] for part in PARTS}
    for row in rows:
        if not row.get("part") or not row.get("title"):
            raise DrawingFailed(f"The renderer's manifest gives {row['chart']} no part or title; "
                                "set both where render_planarsviz.R's chart_table() adds it.")
        if row["part"] not in PARTS:
            raise DrawingFailed(f"The renderer put {row['chart']} in part {row['part']!r}, which "
                                "laminar/contributor_charts.py's PARTS doesn't list; add it there.")
        by_part[row["part"]].append(row)
    parts = [p for p, r in by_part.items() if r]
    readers = {row["file"]: PdfReader(chart_dir / row["file"]) for row in rows}

    if analysis:
        title = (f"{get_display_name(lang_id)}: analysis {GROUPING_WORDS[grouping]}, "
                 f"{SELECTION_WORDS[analysis[0]]}")
        cover_text = analysis_cover(*analysis)
    else:
        title = f"{get_display_name(lang_id)}: charts {GROUPING_WORDS[grouping]}"
        cover_text = CONTRIBUTOR_COVER
    full, short = _drawn_from(source_json, lang_id)
    stamp = f"Drawn {date}; {_completeness(source_json)}; {short}"
    cover_stamp = f"Drawn {date}; {_completeness(source_json)}. Drawn from: {full}"

    # Page numbers depend on how long the first page and the dividers come
    # out, which depends on the numbers: lay out, measure, again until stable.
    lengths = {"cover": 1, **{p: 1 for p in parts}}
    for _ in range(5):
        page = 1 + lengths["cover"]
        part_start, ranges = {}, {}
        for p in parts:
            part_start[p] = page
            page += lengths[p]
            for row in by_part[p]:
                n = len(readers[row["file"]].pages)
                ranges[row["file"]] = (page, page + n - 1)
                page += n
        cover = _cover(title, cover_stamp, [(PARTS[p][0], len(by_part[p]), part_start[p]) for p in parts],
                       cover_text)
        dividers = {p: _divider(i, p, [(r["title"], *ranges[r["file"]]) for r in by_part[p]])
                    for i, p in enumerate(parts, start=1)}
        measured = {"cover": len(PdfReader(io.BytesIO(cover)).pages),
                    **{p: len(PdfReader(io.BytesIO(d)).pages) for p, d in dividers.items()}}
        if measured == lengths:
            break
        lengths = measured
    else:
        raise DrawingFailed("The contents pages' length would not settle.")

    writer = PdfWriter()
    # Without their own bookmarks: WeasyPrint makes one per heading.
    writer.append(PdfReader(io.BytesIO(cover)), import_outline=False)
    strips: dict[tuple[int, str], object] = {}
    for i, p in enumerate(parts, start=1):
        divider_page = len(writer.pages)
        writer.append(PdfReader(io.BytesIO(dividers[p])), import_outline=False)
        parent = writer.add_outline_item(title=f"{i}. {PARTS[p][0]}", page_number=divider_page)
        for row in by_part[p]:
            first = len(writer.pages)
            for chart_page in readers[row["file"]].pages:
                box = chart_page.mediabox
                width, top = float(box.width), float(box.top)
                key = (round(width), row["title"])
                if key not in strips:
                    strips[key] = PdfReader(io.BytesIO(_strip(width, row["title"], f"{title}  ·  {stamp}"))).pages[0]
                box.upper_right = (float(box.right), top + STRIP_POINTS * _strip_scale(width))
                chart_page.cropbox = box
                added = writer.add_page(chart_page)
                added.merge_transformed_page(strips[key],
                                             Transformation().translate(float(box.left), top))
            writer.add_outline_item(title=row["title"], page_number=first, parent=parent)
    writer.page_mode = "/UseOutlines"
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue(), len(rows)


def main(argv: list[str] | None = None) -> None:
    """Draw a language's contributor charts locally, to look at them:
    ``python -m laminar.contributor_charts stan1293 OUT_DIR``. Writes the two
    PDFs into OUT_DIR; puts nothing on Drive (that is
    ``python -m coding laminar-charts``)."""
    import argparse
    from datetime import date
    parser = argparse.ArgumentParser(prog="python -m laminar.contributor_charts",
                                     description=main.__doc__)
    parser.add_argument("lang_id")
    parser.add_argument("out_dir", type=Path)
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        for d in draw(args.lang_id, Path(work), date.today().isoformat()):
            path = args.out_dir / f"{d.dataset}.pdf"
            path.write_bytes(d.pdf)
            print(f"{path} ({d.n_charts} charts)")


if __name__ == "__main__":
    main()

"""Export validated laminar-analysis data for the ``planarsviz`` R package.

This is an adapter, not a second family-enumeration implementation.  The
validated functions in ``laminar_analysis.py`` remain responsible for loading
spans, detecting conflicts, and enumerating maximal laminar families.  This
script serializes those results into a small, inspectable data bundle for R.

Usually run through ``python -m laminar charts <dataset>``, which passes
the dataset's settings. On its own, from anywhere:
    python -m laminar.export_planarsviz_data \
        --domain-file NonCollaborative/domains/domains_nyan1308.tsv
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import multiprocessing
import os
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from typing import Callable, NamedTuple
from pathlib import Path

import numpy as np
import pandas as pd

from laminar.laminar_analysis import (
    OVERLAY_GROUPS,
    Span,
    build_parent_map,
    enumerate_maximal_laminar_families,
    find_conflicts,
    get_children,
    load_spans,
    select_representative_families,
    span_to_newick,
)
from laminar.planars_groupings import CLASS_COLORS, GROUPINGS, observed_groups, permutation_groups
from laminar.datasets import NC, planar_position_count, repo_relative
from laminar.datasets import bundle_root, planar_file as dataset_planar_file
from laminar.laminar_tree_counts import collect_bundle_counts, collect_counts
from laminar.boundary_strength import compute_boundary_strength
from laminar.class_fragmentation_test import run_test as run_fragmentation_test
from laminar.boundary_strength_test import run_test as run_boundary_strength_test
from laminar.span_placement_test import run_test as run_span_placement_test
from laminar.arbitrary_layers_test import run_test as run_arbitrary_layers_test
from laminar.domain_support import FIELDS as DOMAIN_SUPPORT_FIELDS, N_BOOTSTRAP, run_support
from laminar.resolution_test import (
    DEFAULT_REGION_ID, region_in_highlights, run_test as run_resolution_test,
    tally_rows as resolution_tally_rows, tree_rows as resolution_tree_rows,
)
from laminar.resolution_profile import run_profile


class Style(NamedTuple):
    """How a grouping's domain types are drawn: `rows` are domain_types.tsv's
    rows (colour, alt_colour, orders), `overlay` the per-type groups
    (domain types, colour, forest id) for the per-type forests and overlays."""
    rows: list
    overlay: list


def grouping_style(groupings: str) -> Style:
    """The style a grouping draws its domain types in: its own "styles" in
    planars_groupings.GROUPINGS when it has them (a planars language's), else
    this module's DOMAIN_TYPE_STYLE and laminar_analysis.OVERLAY_GROUPS (the
    nyan1308 and CCDB types), so those bundles are unchanged."""
    own = GROUPINGS[groupings].get("styles")
    if own is None:
        return Style(DOMAIN_TYPE_STYLE, OVERLAY_GROUPS)
    return Style([{k: v for k, v in row.items() if k != "short"} for row in own],
                 [([row["domain_type"]], row["colour"], row["short"]) for row in own])


def _palette(style: Style | None) -> dict[str, str]:
    return {row["domain_type"]: row["colour"] for row in (style or Style(DOMAIN_TYPE_STYLE, [])).rows}


def readable_type(domain_type: str) -> str:
    """A domain type or class name as a person reads it: ``phonological-prosodic``
    -> ``Phonological (prosodic)``, ``free_occurrence`` -> ``Free occurrence``."""
    head, _, sub = domain_type.replace("_", " ").partition("-")
    return head.capitalize() + (f" ({sub})" if sub else "")


def forest_variants(bundles: list, style: Style | None = None) -> list[tuple[str, list[str], str, str]]:
    """(forest id, domain types, colour, label) for every per-class forest chart.

    The per-domain-type groups come from the grouping's style (by default
    laminar_analysis.OVERLAY_GROUPS) and the bundles from the dataset's
    chosen grouping set (--groupings; see planars_groupings.GROUPINGS), so
    ids and colours match the charts that were previously drawn from
    nyan1308_{id}_laminar_forest.r. The label, what a chart's title calls
    the forest, is the bundle's display label, or the one type made readable.
    """
    overlay = style.overlay if style else OVERLAY_GROUPS
    variants = [(short, list(types), colour, readable_type(types[0]) if len(types) == 1
                 else " + ".join(readable_type(t) for t in types))
                for types, colour, short in overlay]
    variants += [(name, list(types), colour, label) for name, types, colour, label in bundles]
    return variants


def export_forests(domain_file: Path, domains_dir: Path, data_dir: Path, bundles: list,
                   n_positions_override: int | None = None, style: Style | None = None) -> None:
    """Write the trees of every per-class forest chart, exactly as drawn.

    For each variant, the same inputs the archived per-class forest scripts
    were written from: the subset's own spans and position count (the
    largest right edge *within the subset* -- e.g. [1-18] for length, not the
    dataset's 22; the analysis subsets in data/subsets/ use the full count
    instead, which would draw different trees), its maximal families, and for
    each family the Newick string, the spans in groupOTU order (by left edge,
    larger first on ties), and each span's thickness sqrt(family count)
    rounded to 4 places. R then draws these without building any topology.

    ``n_positions_override`` (--forest-axis planar) gives every forest the
    whole planar structure instead, so a type whose tests stop short of the
    last position still draws 1..n, like every other chart. CCDB bundles use
    it (Jeff, 2026-09-23); nyan1308's forests keep the subset's own count,
    which is what its reference images show.
    """
    forest_dir = data_dir / "forests"
    forest_dir.mkdir(parents=True, exist_ok=True)
    observed = set(
        pd.read_csv(domain_file, sep="\t", dtype=str, comment="#")["Domain_Type"].dropna().str.strip()
    )
    index = []
    for forest_id, types, colour, label in forest_variants(bundles, style):
        # Skip a forest none of whose domain types occur in this dataset:
        # load_spans() fails on an empty subset rather than returning nothing.
        # Found by the shifted test dataset, where tonosegmental is renamed.
        if not set(types) & observed:
            continue
        spans, n_positions = load_spans(domain_file.name, str(domains_dir), subset=types,
                                        n_positions=n_positions_override)
        if not spans:
            continue
        families, truncated = enumerate_maximal_laminar_families(
            spans, find_conflicts(spans), n_positions
        )
        if truncated:
            raise RuntimeError(f"Family enumeration was truncated for forest {forest_id!r}.")
        span_family_count: dict[Span, int] = {}
        for family in families:
            for span in family:
                span_family_count[span] = span_family_count.get(span, 0) + 1
        rows = []
        for tree_number, family_set in enumerate(families, start=1):
            family_list = sorted(family_set, key=lambda s: s.size, reverse=True)
            children = get_children(build_parent_map(family_list))
            root = max(family_list, key=lambda s: s.size)
            ordered = sorted(family_list, key=lambda s: s.left)
            rows.append({
                "tree_number": tree_number,
                "newick": span_to_newick(root, children) + ";",
                "group_spans": ";".join(f"{s.left}-{s.right}" for s in ordered),
                "strengths": ";".join(
                    str(round(span_family_count.get(s, 1) ** 0.5, 4)) for s in ordered
                ),
            })
        write_tsv(forest_dir / f"{forest_id}.tsv",
                  ["tree_number", "newick", "group_spans", "strengths"], rows)
        index.append({
            "forest_id": forest_id,
            "label": label,
            "domain_types": types,
            "colour": colour,
            "n_positions": n_positions,
            "n_trees": len(families),
            "alpha": round(1 - 0.01 ** (1 / len(families)), 6),
        })
    (data_dir / "forests.json").write_text(
        json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def tree_rows(families) -> list[dict]:
    """Per-family Newick, groupOTU span order, and each span's convergence.

    Same construction as the archived overlay scripts: spans sorted by size
    (descending) to build the tree, then by left edge for groupOTU. Thickness
    isn't stored -- the overlay charts raise convergence to a drawing-choice
    exponent, so R does that.
    """
    rows = []
    for tree_number, family_set in enumerate(families, start=1):
        family_list = sorted(family_set, key=lambda s: s.size, reverse=True)
        children = get_children(build_parent_map(family_list))
        root = max(family_list, key=lambda s: s.size)
        ordered = sorted(family_list, key=lambda s: s.left)
        rows.append({
            "tree_number": tree_number,
            "newick": span_to_newick(root, children) + ";",
            "group_spans": ";".join(f"{s.left}-{s.right}" for s in ordered),
            "group_convergence": ";".join(str(s.convergence) for s in ordered),
        })
    return rows


def export_overlay_groups(domain_file: Path, domains_dir: Path, data_dir: Path,
                          n_positions: int | None = None, style: Style | None = None) -> None:
    """Write the trees of every group the overlay charts can stack.

    One group per per-type entry of the grouping's style (by default
    laminar_analysis.OVERLAY_GROUPS;
    the subset's families, but using the FULL dataset's position count,
    unlike the per-class forests), plus group "all" (every family of the full
    dataset, drawn in black by nyan1308_all_families_labeled.r). Groups whose
    domain types don't occur in the data are skipped.
    """
    group_dir = data_dir / "overlay_groups"
    group_dir.mkdir(parents=True, exist_ok=True)
    observed = set(
        pd.read_csv(domain_file, sep="\t", dtype=str, comment="#")["Domain_Type"].dropna().str.strip()
    )
    _, n_positions = load_spans(domain_file.name, str(domains_dir), n_positions=n_positions)
    overlay = style.overlay if style else OVERLAY_GROUPS
    groups = [(short, list(types), colour) for types, colour, short in overlay]
    groups.append(("all", None, "black"))
    index = []
    for group_id, types, colour in groups:
        if types is not None and not set(types) & observed:
            continue
        spans, _ = load_spans(domain_file.name, str(domains_dir), subset=types)
        if not spans:
            continue
        families, truncated = enumerate_maximal_laminar_families(
            spans, find_conflicts(spans), n_positions
        )
        if truncated:
            raise RuntimeError(f"Family enumeration was truncated for overlay group {group_id!r}.")
        write_tsv(group_dir / f"{group_id}.tsv",
                  ["tree_number", "newick", "group_spans", "group_convergence"], tree_rows(families))
        index.append({
            "group_id": group_id,
            "domain_types": types,
            "colour": colour,
            "n_trees": len(families),
        })
    (data_dir / "overlay_groups.json").write_text(
        json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def highlights_path(dataset: str, highlights_file: Path | None) -> Path | None:
    """The dataset's highlights file: `highlights_file` when given, else
    planar_tables/highlights_<dataset>.tsv when it exists, else None."""
    if highlights_file is not None:
        return highlights_file
    candidate = NC / "planar_tables" / f"highlights_{dataset}.tsv"
    return candidate if candidate.exists() else None


def export_highlights(dataset: str, data_dir: Path, highlights_file: Path | None) -> None:
    """Copy a dataset's named position highlights into the bundle.

    Highlights (e.g. nyan1308's orthographic word, positions 5-19, with the
    final vowel at 17 called out) are facts about the language, so they are
    data: planar_tables/highlights_<dataset>.tsv, columns highlight_id, name,
    left, right, colour (a default the chart may override), layer (later
    layers win where ranges overlap). Absent file = no highlights.
    """
    highlights_file = highlights_path(dataset, highlights_file)
    fields = ["highlight_id", "name", "left", "right", "colour", "layer"]
    rows = []
    if highlights_file is not None:
        with highlights_file.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
    write_tsv(data_dir / "highlights.tsv", fields, rows)


def export_tree_counts(domain_file: Path, domains_dir: Path, data_dir: Path, bundles: list,
                       style: Style | None = None) -> None:
    """Write tree_counts.tsv: the numbers behind the tree-count bar charts.

    Calls laminar_tree_counts.collect_counts() and collect_bundle_counts()
    unchanged (NonCollaborative/docs/PLAN_planarsviz_library.md section 4.3), so the four
    count columns equal that script's <dataset>_tree_counts.tsv. Types and
    bundles are planars_groupings.observed_groups()'s, as everywhere. Added
    columns: kind (all / class / bundle), label (the bar label: the type
    title-cased as that script does, or the bundle's display name) and colour
    (the type's colour from the grouping's style or the fallback grey, or the
    bundle's colour); empty for the all-tests rows, whose bar colours are a
    chart choice.

    `bundles` is the dataset's chosen grouping set (--groupings).
    """
    classes, bundles = observed_groups(domain_file, bundles)
    palette = _palette(style)
    bundle_style = {name: (display, colour) for name, _types, colour, display in bundles}

    rows = []
    for row in collect_counts(domain_file.name, domains_dir, classes):
        kind = "all" if row["class"] == "all" else "class"
        rows.append(dict(row, kind=kind,
                         label="" if kind == "all" else row["class"].title(),
                         colour="" if kind == "all" else palette.get(row["class"], FALLBACK_COLOUR)))
    for row in collect_bundle_counts(domain_file.name, domains_dir, bundles):
        display, colour = bundle_style[row["class"]]
        rows.append(dict(row, kind="bundle", label=display, colour=colour))
    write_tsv(data_dir / "tree_counts.tsv",
              ["condition", "class", "n_unique_spans", "n_maximal_laminar_families",
               "kind", "label", "colour"], rows)


class PermutationInputs(NamedTuple):
    """What every permutation test's export reads: one dataset's domains
    file and folder, the bundle's data folder, its grouping set's bundles and
    style, the structure's length and its highlights file (None when it has
    none)."""
    domain_file: Path
    domains_dir: Path
    data_dir: Path
    bundles: list
    n_positions: int
    style: Style
    highlights_file: Path | None


def export_fragmentation_test(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write fragmentation_test.tsv and fragmentation_null.tsv.

    Calls class_fragmentation_test.run_test() unchanged, so the numbers equal
    that script's own committed TSVs. Groups are built from the domain types
    the data actually has, the way export_tree_counts() does, rather than from
    a fixed list -- a dataset with a type this project doesn't know still gets
    a row, with the fallback colour. `bundles` is the dataset's chosen
    grouping set (--groupings); only its entries with an observed type run.

    The null draws go in as a tally (one row per distinct family count per
    group) rather than one row per draw. That is lossless for everything the
    chart and the p-value need -- only draw order is dropped, and the seed
    reproduces that -- and it is the difference between 227 rows and
    n_permutations x groups, which for nyan1308 at 5000 draws would be 40,000
    rows and a file nearly twice the size of the whole rest of the bundle.
    Decision recorded in NonCollaborative/docs/PLANARSVIZ_LIBRARY_PROGRESS.md, 2026-09-20.

    Not run unless asked: at 5000 draws this takes about four minutes against
    the 1.6 seconds the rest of the export costs, so it sits behind
    --fragmentation-permutations rather than on the default path.
    """
    domain_file, domains_dir, data_dir, bundles, n_positions, style, _ = inputs
    _classes, bundles = observed_groups(domain_file, bundles)
    palette = _palette(style)

    groups = permutation_groups(domain_file, bundles, pooled=False)
    summary, null_counts = run_fragmentation_test(
        domain_file.name, domains_dir, groups=groups,
        n_permutations=n_permutations, seed=seed, n_positions=n_positions,
    )

    bundle_style = {name: (display, colour) for name, _types, colour, display in bundles}
    rows = []
    for row in summary:
        name = row["group"]
        if name in bundle_style:
            label, colour = bundle_style[name]
            kind = "bundle"
        else:
            label, colour = name.title(), palette.get(name, FALLBACK_COLOUR)
            kind = "class"
        rows.append({k: v for k, v in row.items() if k != "color"}
                    | {"kind": kind, "label": label, "colour": colour,
                       "n_permutations": n_permutations, "seed": seed})
    kind_of = {r["group"]: r["kind"] for r in rows}
    write_tsv(data_dir / "fragmentation_test.tsv",
              ["group", "kind", "label", "colour", "n_tests", "observed_families",
               "null_mean", "null_p05", "null_p95", "p_value_le_observed",
               "n_permutations", "seed"], rows)

    tally = []
    for name, counts in null_counts.items():
        for family_count, n in sorted(collections.Counter(counts).items()):
            tally.append({"group": name, "kind": kind_of[name],
                          "family_count": family_count, "n": n})
    write_tsv(data_dir / "fragmentation_null.tsv",
              ["group", "kind", "family_count", "n"], tally)
    return {"fragmentation_permutations": n_permutations, "fragmentation_seed": seed}


def export_span_placement_test(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write span_placement_test.tsv and span_placement_null.tsv: does the
    real arrangement of a group's spans produce fewer laminar families than
    the same span *lengths* placed at random would?

    Calls span_placement_test.run_test() unchanged, so the numbers equal that
    script's own <dataset>_span_placement_test.tsv. Groups come from
    planars_groupings.permutation_groups(), as they do when that script runs
    on its own -- "all" first, then the domain types, then the bundles
    (`bundles` is the dataset's chosen grouping set, --groupings) -- and
    their label/colour follow export_boundary_strength_test()'s convention.
    The order is load-bearing,
    not cosmetic: run_test() advances one shared random stream across the
    groups in the order given, so a different order would give different
    (still valid, but no longer comparable) null draws.

    The pooled row is labelled "All (pooled)" rather than
    export_boundary_strength_test()'s "All tests", because this test pools
    spans and that one pools tests. Each table carries its own label column
    for exactly this reason.

    Null counts go in as a tally, for the same reason and in the same shape
    as export_fragmentation_test()'s.

    Not run unless asked, for the same reason as --fragmentation-permutations:
    one family enumeration per replicate costs minutes.
    """
    domain_file, domains_dir, data_dir, bundles, n_positions, style, _ = inputs
    _classes, bundles = observed_groups(domain_file, bundles)
    palette = _palette(style)
    bundle_style = {name: (display, colour) for name, _types, colour, display in bundles}

    groups = permutation_groups(domain_file, bundles, pooled=True)
    summary, null_tallies = run_span_placement_test(
        domain_file.name, domains_dir, groups=groups,
        n_permutations=n_permutations, seed=seed, n_positions=n_positions,
    )

    rows = []
    for row in summary:
        name = row["group"]
        if name == "all":
            kind, label, colour = "all", "All (pooled)", "#0072B2"
        elif name in bundle_style:
            label, colour = bundle_style[name]
            kind = "bundle"
        else:
            label, colour = name.title(), palette.get(name, FALLBACK_COLOUR)
            kind = "class"
        rows.append(dict(row) | {"kind": kind, "label": label, "colour": colour})
    write_tsv(data_dir / "span_placement_test.tsv",
              ["group", "kind", "label", "colour", "n_spans", "n_positions",
               "observed_families", "null_mean", "null_p05", "null_p50", "null_p95",
               "p_value_le_observed", "n_truncated", "n_permutations", "seed"], rows)

    kind_of = {r["group"]: r["kind"] for r in rows}
    tally = []
    for name, counts in null_tallies.items():
        for family_count in sorted(counts):
            tally.append({"group": name, "kind": kind_of[name],
                          "family_count": family_count, "n": counts[family_count]})
    write_tsv(data_dir / "span_placement_null.tsv",
              ["group", "kind", "family_count", "n"], tally)
    return {"span_placement_permutations": n_permutations, "span_placement_seed": seed}


def export_arbitrary_layers_test(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write arbitrary_layers_test.tsv and arbitrary_layers_null.tsv: is a
    group's family count remarkable for that many spans of arbitrary size at
    arbitrary positions?

    The most naive of the three permutation nulls -- see
    arbitrary_layers_test.py's module docstring for how the three differ and
    why the weakest one is the one a raw family count is usually read against.

    Calls arbitrary_layers_test.run_test() unchanged, so the numbers equal
    that script's own committed TSVs. Group order, labels and colours follow
    export_span_placement_test() exactly, including its pooled row, and for
    the same reason: run_test() advances one shared random stream across the
    groups in the order given. `bundles` is the dataset's chosen grouping set
    (--groupings).

    Not run unless asked, for the same reason as --fragmentation-permutations.
    """
    domain_file, domains_dir, data_dir, bundles, n_positions, style, _ = inputs
    _classes, bundles = observed_groups(domain_file, bundles)
    palette = _palette(style)
    bundle_style = {name: (display, colour) for name, _types, colour, display in bundles}

    groups = permutation_groups(domain_file, bundles, pooled=True)
    summary, null_tallies = run_arbitrary_layers_test(
        domain_file.name, domains_dir, groups=groups,
        n_permutations=n_permutations, seed=seed, n_positions=n_positions,
    )

    rows = []
    for row in summary:
        name = row["group"]
        if name == "all":
            kind, label, colour = "all", "All (pooled)", "#0072B2"
        elif name in bundle_style:
            label, colour = bundle_style[name]
            kind = "bundle"
        else:
            label, colour = name.title(), palette.get(name, FALLBACK_COLOUR)
            kind = "class"
        rows.append(dict(row) | {"kind": kind, "label": label, "colour": colour})
    write_tsv(data_dir / "arbitrary_layers_test.tsv",
              ["group", "kind", "label", "colour", "n_spans", "n_positions", "includes_root",
               "observed_families", "null_mean", "null_p05", "null_p50", "null_p95",
               "p_value_le_observed", "n_truncated", "n_permutations", "seed"], rows)

    kind_of = {r["group"]: r["kind"] for r in rows}
    tally = []
    for name, counts in null_tallies.items():
        for family_count in sorted(counts):
            tally.append({"group": name, "kind": kind_of[name],
                          "family_count": family_count, "n": counts[family_count]})
    write_tsv(data_dir / "arbitrary_layers_null.tsv",
              ["group", "kind", "family_count", "n"], tally)
    return {"arbitrary_layers_permutations": n_permutations, "arbitrary_layers_seed": seed}


def export_boundary_strength_test(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write boundary_strength_test.tsv: is the per-position boundary
    strength (and its jump from the previous position) higher than a
    same-length-profile random arrangement would produce?

    Calls boundary_strength_test.run_test() unchanged, so the numbers equal
    that script's own <dataset>_boundary_strength_test.tsv. Groups
    and their label/colour follow export_fragmentation_test()'s convention
    exactly (only domain types the data actually has, only entries of
    `bundles` -- the dataset's chosen grouping set, --groupings -- with a
    type in it).

    Not run unless asked, for the same reason as
    --fragmentation-permutations: the permutation itself (one family
    enumeration per replicate, same as span_placement_test.py) costs
    minutes, not the ~2 seconds the rest of the export takes.
    """
    domain_file, domains_dir, data_dir, bundles, n_positions, style, _ = inputs
    _classes, bundles = observed_groups(domain_file, bundles)
    palette = _palette(style)
    bundle_style = {name: (display, colour) for name, _types, colour, display in bundles}

    groups = permutation_groups(domain_file, bundles, pooled=True)
    rows = run_boundary_strength_test(
        domain_file.name, domains_dir, groups=groups,
        n_permutations=n_permutations, seed=seed, n_positions=n_positions,
    )
    for row in rows:
        name = row["group"]
        if name == "all":
            row["kind"], row["label"], row["colour"] = "all", "All tests", "#000000"
        elif name in bundle_style:
            row["label"], row["colour"] = bundle_style[name]
            row["kind"] = "bundle"
        else:
            row["label"], row["colour"] = name.title(), palette.get(name, FALLBACK_COLOUR)
            row["kind"] = "class"
    write_tsv(data_dir / "boundary_strength_test.tsv",
              ["group", "kind", "label", "colour", "side", "statistic", "position", "observed",
               "null_mean", "null_p05", "null_p95", "p_value_ge_observed",
               "n_permutations", "seed"], rows)
    return {"boundary_strength_test_permutations": n_permutations, "boundary_strength_test_seed": seed}


def export_domain_support(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write domain_support.tsv: for every observed span, the tests for and
    against it, a shuffle test (n_permutations shuffles) and a bootstrap
    (domain_support.N_BOOTSTRAP replicates) -- domain_support.py's
    docstring says what each column measures.

    Calls domain_support.run_support() unchanged, so the numbers equal that
    script's own <dataset>_domain_support.tsv at the same settings. Pooled
    only (every span of the dataset), as that script is: support is a
    property of a span, not of a group.
    """
    rows = run_support(inputs.domain_file.name, inputs.domains_dir, n_permutations=n_permutations,
                       n_bootstrap=N_BOOTSTRAP, seed=seed, n_positions=inputs.n_positions)
    write_tsv(inputs.data_dir / "domain_support.tsv", DOMAIN_SUPPORT_FIELDS, rows)
    return {"domain_support_permutations": n_permutations, "domain_support_seed": seed,
            "domain_support_bootstrap": N_BOOTSTRAP}


def export_resolution_test(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write resolution_test.tsv, resolution_trees.tsv and
    resolution_null.tsv: is the region flatter (less resolved) inside than
    the structure around it? resolution_test.py's docstring has the measure,
    the null and how to read it.

    The region is the dataset's word, read from the first row of its
    highlights file's resolution_test.DEFAULT_REGION_ID highlight (the
    highlights the bundle carries, export_highlights()). Where to put a
    language's word is a linguistic call, so there is no default: a dataset
    with no such highlight runs nothing, writes no table, and its metadata
    says why (resolution_test_skipped). On 2026-11-25 only nyan1308 has one;
    English's word is #335.

    Calls resolution_test.run_test() unchanged, so the numbers equal that
    script's own <dataset>_resolution_<L>-<R>_*.tsv at the same settings;
    the null tally is that script's _null_tally table.
    """
    metadata = {"resolution_test_permutations": n_permutations, "resolution_test_seed": seed}
    region = (region_in_highlights(inputs.highlights_file, DEFAULT_REGION_ID)
              if inputs.highlights_file is not None else None)
    if region is None:
        return metadata | {"resolution_test_region": None,
                           "resolution_test_skipped": f"no {DEFAULT_REGION_ID!r} highlight for this dataset"}
    summary, trees, tally = run_resolution_test(
        inputs.domain_file.name, inputs.domains_dir, region,
        n_permutations=n_permutations, seed=seed, n_positions=inputs.n_positions,
    )
    write_tsv(inputs.data_dir / "resolution_test.tsv", list(summary), [summary])
    trees_out = resolution_tree_rows(trees)
    write_tsv(inputs.data_dir / "resolution_trees.tsv", list(trees_out[0]), trees_out)
    write_tsv(inputs.data_dir / "resolution_null.tsv", ["difference", "n"],
              resolution_tally_rows(tally))
    return metadata | {"resolution_test_region": summary["region"],
                       "resolution_test_region_source": f"highlights: {DEFAULT_REGION_ID}"}


def export_resolution_profile(inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """Write the resolution profile's five tables: resolution_profile.tsv
    (every stretch), resolution_jumps.tsv (every one-position step),
    resolution_positions.tsv (steps by the position added),
    conflict_junctures.tsv (every juncture) and conflict_quantal.tsv (the
    largest change in conflict against chance's largest). Their columns are
    resolution_profile.py's docstring.

    Calls resolution_profile.run_profile() unchanged, so the numbers equal
    that script's own <dataset>_*.tsv at the same settings. It needs no
    region, so it runs on every dataset.
    """
    profile, jumps, positions, junctures, quantal = run_profile(
        inputs.domain_file.name, inputs.domains_dir, n_permutations=n_permutations,
        seed=seed, n_positions=inputs.n_positions)
    for name, rows in (("resolution_profile.tsv", profile), ("resolution_jumps.tsv", jumps),
                       ("resolution_positions.tsv", positions), ("conflict_junctures.tsv", junctures),
                       ("conflict_quantal.tsv", [quantal])):
        if not rows:
            raise RuntimeError(f"The resolution profile produced no rows for {name}; "
                               "the planar structure is too short for it.")
        write_tsv(inputs.data_dir / name, list(rows[0]), rows)
    return {"resolution_profile_permutations": n_permutations, "resolution_profile_seed": seed}


class PermutationTest(NamedTuple):
    """One permutation test a bundle can carry. `name` gives its exporter
    flags (--<name>-permutations N and --<name>-seed S, with - for _) and
    its metadata keys (<name>_permutations, <name>_seed); `tables` are the
    files it can write in data/; `help` is its flag's help."""
    name: str
    export: Callable[[PermutationInputs, int, int], dict]
    tables: tuple[str, ...]
    help: str

    @property
    def flag(self) -> str:
        return f"--{self.name.replace('_', '-')}-permutations"


# Every permutation test, in the order their flags are listed. The exporter's
# flags, the tables a re-export clears, laminar/charts.py's flags and the
# tests' list of tables are all read from here.
PERMUTATION_TESTS: tuple[PermutationTest, ...] = (
    PermutationTest(
        "fragmentation", export_fragmentation_test,
        ("fragmentation_test.tsv", "fragmentation_null.tsv"),
        "the class-fragmentation test (is a domain type's family count lower than a "
        "same-sized random sample of tests gives?)"),
    PermutationTest(
        "boundary_strength_test", export_boundary_strength_test,
        ("boundary_strength_test.tsv",),
        "the boundary-strength test (is the per-position strength, and its jump from the "
        "previous position, higher than a same-length-profile random arrangement gives?)"),
    PermutationTest(
        "span_placement", export_span_placement_test,
        ("span_placement_test.tsv", "span_placement_null.tsv"),
        "the span-placement test (does the real arrangement of a group's spans give fewer "
        "laminar families than those same span lengths placed at random?)"),
    PermutationTest(
        "arbitrary_layers", export_arbitrary_layers_test,
        ("arbitrary_layers_test.tsv", "arbitrary_layers_null.tsv"),
        "the arbitrary-layers test (is a group's family count remarkable for that many spans "
        "of arbitrary size at arbitrary positions? The most naive of the nulls)"),
    PermutationTest(
        "domain_support", export_domain_support,
        ("domain_support.tsv",),
        "domain support (tests for and against each span, N shuffles, and a bootstrap of "
        f"{N_BOOTSTRAP} replicates)"),
    PermutationTest(
        "resolution_test", export_resolution_test,
        ("resolution_test.tsv", "resolution_trees.tsv", "resolution_null.tsv"),
        f"the resolution test (is the word, the dataset's {DEFAULT_REGION_ID!r} highlight, "
        "flatter than the structure around it? Skipped, saying so in the metadata, when "
        "there is no such highlight)"),
    PermutationTest(
        "resolution_profile", export_resolution_profile,
        ("resolution_profile.tsv", "resolution_jumps.tsv", "resolution_positions.tsv",
         "conflict_junctures.tsv", "conflict_quantal.tsv"),
        "the resolution profile (resolution, crossing and conflict for every stretch, and "
        "where conflict changes in a jump)"),
)
TESTS_BY_NAME = {test.name: test for test in PERMUTATION_TESTS}


def _run_one(name: str, inputs: PermutationInputs, n_permutations: int, seed: int) -> dict:
    """One test, by name, so that a worker process is sent only the name."""
    return TESTS_BY_NAME[name].export(inputs, n_permutations, seed)


def run_permutation_tests(inputs: PermutationInputs, permutations: dict[str, int],
                          seeds: dict[str, int]) -> dict:
    """Run every test with draws in `permutations`, side by side, one process
    each (up to one per processor core), and return their metadata merged.

    Side by side changes no number: each test seeds its own random stream
    from its own seed and shares nothing with the others (the arbitrary-
    layers test's raised family cap is set and restored inside its own
    process). It changes the time: the weekly run's slowest dataset took
    4 h 22 min with four tests run one after another (2026-11-22), under a
    5 h 30 min limit, and the resolution profile alone adds about as much
    as the slowest of them.
    """
    asked = [(test.name, permutations[test.name], seeds.get(test.name, 0))
             for test in PERMUTATION_TESTS if permutations.get(test.name)]
    if len(asked) <= 1:
        results = [_run_one(name, inputs, n, seed) for name, n, seed in asked]
    else:
        # "spawn" everywhere (the Mac's default, not Linux's), so the weekly
        # run on GitHub starts its workers exactly as a run here does; a
        # script calling export_bundle() needs the usual
        # `if __name__ == "__main__":` guard for it.
        with ProcessPoolExecutor(max_workers=min(len(asked), os.cpu_count() or 1),
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            futures = [pool.submit(_run_one, name, inputs, n, seed) for name, n, seed in asked]
            results = [future.result() for future in futures]
    merged: dict = {}
    for result in results:
        merged |= result
    return merged


def export_boundary_strength(domain_file: Path, domains_dir: Path, target_dir: Path,
                             subset: list[str] | None = None,
                             n_positions: int | None = None) -> None:
    """Write boundary_strength.tsv for the full data or one subset analysis.

    Calls boundary_strength.compute_boundary_strength() unchanged
    (NonCollaborative/docs/PLAN_planarsviz_library.md section 4.3), so the columns and values
    equal that script's nyan1308_boundary_strength.tsv -- and, for
    subsets/no_tono, the committed nyan1308_boundary_strength_no_tono.tsv,
    which is the same four domain types (checked 2026-09-15). One row per
    position up to the analysis's largest right edge, or up to n_positions
    when given (the full analysis passes the planar structure's count; subset
    analyses don't, which is what keeps no_tono equal to that file).
    """
    rows, _n_families = compute_boundary_strength(domain_file.name, domains_dir, subset=subset,
                                                  n_positions=n_positions)
    write_tsv(target_dir / "boundary_strength.tsv",
              ["position", "left_summed", "left_capped", "right_summed", "right_capped"], rows)

    # The distributions chart's curves: save_distribution_figure()'s
    # gaussian_kde(positions, weights=summed, bw_method=0.15) on its grid of
    # 400 points from the first position - 1 to the last + 1.
    positions = np.array([row["position"] for row in rows], dtype=float)
    grid = np.linspace(positions.min() - 1, positions.max() + 1, 400)
    density_rows = [{"x": repr(float(x))} for x in grid]
    for side in ("left", "right"):
        weights = np.array([row[f"{side}_summed"] for row in rows], dtype=float)
        values = weighted_gaussian_kde(positions, weights, grid, 0.15)
        for density_row, value in zip(density_rows, values):
            density_row[side] = "" if value is None else repr(float(value))
    write_tsv(target_dir / "boundary_strength_density.tsv", ["x", "left", "right"], density_rows)


def weighted_gaussian_kde(points, weights, grid, factor):
    """scipy.stats.gaussian_kde(points, weights=weights, bw_method=factor)(grid),
    rebuilt in numpy. It was written when scipy was missing from the
    project's environment; scipy is now a declared dependency, and
    scripts/planarsviz_checks/verify_boundary_density.py confirms this equals
    scipy's result (largest difference 1.3e-14), so the exporter keeps the
    numpy version and doesn't need scipy. scipy's rule for a numeric
    bw_method: normalise the weights to sum to 1; kernel variance = the
    weighted variance of the points (numpy.cov with aweights, bias=False)
    times factor squared; density = sum of weight x normal density centred on
    each point. Returns a list of None where scipy would refuse (no weight,
    or all weight on one point).
    """
    w = np.asarray(weights, dtype=float)
    if w.sum() <= 0 or np.count_nonzero(w) < 2:
        return [None] * len(grid)
    points = np.asarray(points, dtype=float)
    w = w / w.sum()
    variance = float(np.cov(points, aweights=w, bias=False)) * factor ** 2
    diff = grid[:, None] - points[None, :]
    kernel = np.exp(-diff ** 2 / (2 * variance)) / np.sqrt(2 * np.pi * variance)
    return list(kernel @ w)


def family_newick(family) -> str:
    """Newick string for one family, built the way every tree chart builds it:
    spans by size (largest first) for the parent map, the largest as root."""
    family_list = sorted(family, key=lambda s: s.size, reverse=True)
    root = max(family_list, key=lambda s: s.size)
    return span_to_newick(root, get_children(build_parent_map(family_list))) + ";"


def load_conflict_group_config(dataset: str, conflict_groups_file: Path | None):
    """(group_id, defining_span_id) pairs, and the file they came from.

    Which spans split the families into groups is a fact about the language
    (nyan1308's central conflict is [5-13] vs [6-17]), so it is data:
    planar_tables/conflict_groups_<dataset>.tsv, columns group_id and
    defining_span_id. One row may leave defining_span_id empty: that group
    gets every family not in another group. Absent file = no groups.
    """
    if conflict_groups_file is None:
        candidate = NC / "planar_tables" / f"conflict_groups_{dataset}.tsv"
        conflict_groups_file = candidate if candidate.exists() else None
    if conflict_groups_file is None:
        return [], None
    with conflict_groups_file.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    config = [(row["group_id"].strip(), (row.get("defining_span_id") or "").strip()) for row in rows]
    if sum(not span for _, span in config) > 1:
        raise ValueError(f"Only one group may have an empty defining_span_id: {conflict_groups_file}")
    return config, conflict_groups_file


def capped_draw_order(members: list[int], families, cap: int) -> list[int]:
    """Which members of a group the conflict-groups chart draws, in order.

    Recovered 2026-09-14 from laminar_conflict_groups.r (its generator was
    never committed; the script is archived in
    OlderFiles/planarsviz_superseded/results/, and
    NonCollaborative/docs/PLAN_planarsviz_library.md section 4.1 covers it). A group
    no larger than the cap is drawn whole, in family order. A larger group is
    seeded by greedy coverage -- repeatedly the member adding the most spans
    not yet shown, ties to the lower family number, until every span in the
    group is shown -- then filled up to the cap in family order.
    """
    if cap < 1:
        raise ValueError("The conflict-group cap must be at least 1.")
    if len(members) <= cap:
        return list(members)
    in_group = set().union(*(families[i] for i in members))
    covered: set = set()
    chosen: list[int] = []
    while covered != in_group and len(chosen) < cap:
        best = max((i for i in members if i not in chosen),
                   key=lambda i: (len(families[i] - covered), -i))
        chosen.append(best)
        covered |= families[best]
    chosen += [i for i in members if i not in chosen][: cap - len(chosen)]
    return chosen


def branching_profile(family, children) -> tuple[int, int]:
    """(binary nodes, children at the widest node) for one family's tree.

    A node's children are the spans directly inside it plus the positions it
    covers that no child span covers -- what the drawn tree actually shows.
    """
    counts = []
    for span in family:
        child_spans = children.get(span, [])
        covered = {p for child in child_spans for p in range(child.left, child.right + 1)}
        exposed = sum(1 for p in range(span.left, span.right + 1) if p not in covered)
        counts.append(len(child_spans) + exposed)
    return sum(1 for n in counts if n == 2), max(counts)


def most_binary_order(families) -> list[int]:
    """Family numbers ordered by how binary their branching is, best first.

    Every observed span rests on at least one test, so the most binary tree
    is simply the one that packs in the most compatible spans and spreads
    them best. Order: most strictly binary nodes, then most tests supporting
    the tree as a whole, then the narrowest widest node, then family order.
    """
    ranked = []
    for number, family in enumerate(families):
        family_list = sorted(family, key=lambda s: s.size, reverse=True)
        children = get_children(build_parent_map(family_list))
        binary, widest = branching_profile(family_list, children)
        support = sum(span.convergence for span in family_list)
        ranked.append((-binary, -support, widest, number))
    ranked.sort()
    return [number for _, _, _, number in ranked]


def export_selections(dataset: str, families, data_dir: Path,
                      conflict_groups_file: Path | None, cap: int,
                      exemplary_k: int = 6, include_sparsest: bool = True) -> dict:
    """Write conflict_groups.tsv and selections.tsv; return metadata fields.

    conflict_groups.tsv: every family's group (group_id, defining_span_id,
    family_id) and draw_rank (empty = not drawn under the cap). A family
    containing more than one defining span goes to the first group listed.

    selections.tsv (selection, rank, family_id):
    - consensus_all and consensus_<group_id>: the family with the highest
      consensus score, the sum over its spans of each span's family count
      across ALL families. Recovered from laminar_four_trees.r and
      laminar_freqtree.r (section 4.1; unique for nyan1308). Ties, never
      seen, go to the lower family number.
    - most_binary, rank 1: the family that branches most binarily -- for
      illustrating the structure with as much branching as the evidence
      allows. See most_binary_order(). Binarity is the secondary measure of
      structure; resolution is the main one (docs/laminar-analysis-plan.md
      decision 9, laminar/resolution_test.py).
    - exemplary, ranks 1..: select_representative_families(k=exemplary_k),
      then (include_sparsest) one more beyond those -- the family drawing on
      the fewest individual tests, ties broken by fewest distinct domain
      types, if it is not already among them. The greedy-coverage selection
      has no reason to pick the sparsest family on its own -- coverage and
      consensus favour families that explain a lot, and a sparse family by
      definition doesn't -- so this is a deliberate second axis (least
      evidence) alongside the first (most representative), not something
      k + 1 on the main selection would surface. For nyan1308 the two
      sparsity criteria agree exactly: family 67 in enumeration order is the
      unique minimum on both at once, 21 tests and 3 domain types.
    """
    family_ids = [f"family_{number:03d}" for number in range(1, len(families) + 1)]
    count: dict = {}
    for family in families:
        for span in family:
            count[span] = count.get(span, 0) + 1
    score = [sum(count[span] for span in family) for family in families]

    def consensus(members):
        return max(members, key=lambda i: (score[i], -i))

    config, source = load_conflict_group_config(dataset, conflict_groups_file)
    known = {span_id(span) for family in families for span in family}
    groups: dict[str, tuple[str, list[int]]] = {}
    assigned: set[int] = set()
    for group_id, defining in config:
        if not defining:
            continue
        if defining not in known:
            raise ValueError(f"Conflict group {group_id!r}: span {defining} is not in the data.")
        members = [i for i, family in enumerate(families)
                   if i not in assigned and any(span_id(s) == defining for s in family)]
        assigned.update(members)
        groups[group_id] = (defining, members)
    for group_id, defining in config:
        if not defining:
            groups[group_id] = ("", [i for i in range(len(families)) if i not in assigned])

    group_rows = []
    selection_rows = [{"selection": "consensus_all", "rank": 1,
                       "family_id": family_ids[consensus(range(len(families)))]}]
    for group_id, _ in config:
        defining, members = groups[group_id]
        draw_rank = {i: rank for rank, i in enumerate(capped_draw_order(members, families, cap), start=1)}
        for i in members:
            group_rows.append({"group_id": group_id, "defining_span_id": defining,
                               "family_id": family_ids[i], "draw_rank": draw_rank.get(i, "")})
        if members:
            selection_rows.append({"selection": f"consensus_{group_id}", "rank": 1,
                                   "family_id": family_ids[consensus(members)]})
    for rank, family_number in enumerate(most_binary_order(families)[:1], start=1):
        selection_rows.append({"selection": "most_binary", "rank": rank,
                               "family_id": family_ids[family_number]})

    selected = select_representative_families(families, count, k=exemplary_k)
    if include_sparsest:
        def sparsity(family):
            return (len({label for s in family for label in s.labels}),
                    len({t for s in family for t in s.domain_types}))
        sparsest = min(families, key=sparsity)
        if sparsest not in selected:
            selected = selected + [sparsest]
    for rank, family in enumerate(selected, start=1):
        selection_rows.append({"selection": "exemplary", "rank": rank,
                               "family_id": family_ids[families.index(family)]})

    write_tsv(data_dir / "conflict_groups.tsv",
              ["group_id", "defining_span_id", "family_id", "draw_rank"], group_rows)
    write_tsv(data_dir / "selections.tsv", ["selection", "rank", "family_id"], selection_rows)
    return {
        "exemplary_k": exemplary_k,
        "exemplary_include_sparsest": include_sparsest,
        "conflict_group_cap": cap,
        "source_conflict_groups_file": repo_relative(source) if source else None,
    }

# Domain-type display style: the order types are sorted in within a layer
# (df.plot()'s factor levels), the order they appear in a legend, and the order
# of per-type panels (facet_order, from nyan_boundary_skyline.r's facet levels
# -- a third, different order, kept as-is so that chart doesn't change). The
# first two orders are copied from domain_charts-cgpt.r (df.plot() levels,
# constituency.plot() breaks), archived under OlderFiles/planarsviz_superseded/.
# A domain type observed in the data but not listed here gets FALLBACK_COLOUR
# and sorts after the known types, alphabetically.
#
# The `colour` of each type is NOT written here: it is read from
# planars_groupings.CLASS_COLORS below, which is the one place in the project
# those five colours are written down. Everything R draws in them arrives
# through this table, so the bundle is where R gets them from, but the values
# themselves have a single owner.
#
# alt_colour / colour_priority: the second palette used by the span-frequency
# chart (the archived laminar_spanchart.r, Paul Tol's "bright" colours). A span
# with several domain types takes the alt_colour of its type with the lowest
# colour_priority. Recovered from that script's data: morphosyntactic,
# phonological, tonosegmental and intonational colours and the priority
# order are exactly reproduced; length never decides a colour there (every
# length span also has a higher-priority type), so its #AA3377 (Tol purple,
# matching visualizations.md's "length = purple") is inferred, not observed.
#
# `indeterminate` (CCDB's third domain type, absent from nyan1308) is
# appended after the five nyan1308 types rather than interleaved among them,
# so every existing sort/legend/facet order is unchanged. Its alt_colour,
# #66CCEE, is the one member of Tol's "bright" palette none of the five
# nyan1308 types already use.
_DOMAIN_TYPE_ORDERS: list[dict] = [
    {"domain_type": "morphosyntactic", "sort_order": 1, "legend_order": 1, "facet_order": 1,
     "alt_colour": "#EE6677", "colour_priority": 1},
    {"domain_type": "tonosegmental", "sort_order": 2, "legend_order": 5, "facet_order": 3,
     "alt_colour": "#228833", "colour_priority": 3},
    {"domain_type": "length", "sort_order": 3, "legend_order": 3, "facet_order": 5,
     "alt_colour": "#AA3377", "colour_priority": 5},
    {"domain_type": "phonological", "sort_order": 4, "legend_order": 2, "facet_order": 2,
     "alt_colour": "#4477AA", "colour_priority": 2},
    {"domain_type": "intonational", "sort_order": 5, "legend_order": 4, "facet_order": 4,
     "alt_colour": "#CCBB44", "colour_priority": 4},
    {"domain_type": "indeterminate", "sort_order": 6, "legend_order": 6, "facet_order": 6,
     "alt_colour": "#66CCEE", "colour_priority": 6},
]
DOMAIN_TYPE_STYLE: list[dict] = [
    dict(row, colour=CLASS_COLORS[row["domain_type"]]) for row in _DOMAIN_TYPE_ORDERS
]
FALLBACK_COLOUR = "#7F7F7F"


def domain_type_rows(observed: list[str], style: Style | None = None) -> list[dict]:
    """Style rows for every known domain type this dataset observes, plus any
    unknown observed one. Known means in the grouping's style (by default
    DOMAIN_TYPE_STYLE; grouping_style()).

    Filtered by `observed` on both sides (not just the unknown-type half, as
    before DOMAIN_TYPE_STYLE covered a sixth type -- `indeterminate` --
    outside nyan1308's five): CCDB datasets observe only a few of the known
    types (e.g. chac1251_verbal has no tonosegmental, length or intonational
    tests), and listing a style row for a type absent from this dataset's own
    tests.tsv is misleading, not merely unused.
    """
    table = style.rows if style else DOMAIN_TYPE_STYLE
    observed_set = set(observed)
    rows = [dict(row, known=True) for row in table if row["domain_type"] in observed_set]
    known = {row["domain_type"] for row in rows}
    extra = sorted(t for t in observed if t not in known)
    # Number unknown types after every known style, not after the rows kept:
    # the kept rows keep their own order numbers, gaps and all, so counting
    # only them would hand an unknown type a number a known type already has.
    base = len(table)
    for i, domain_type in enumerate(extra, start=1):
        rows.append({
            "domain_type": domain_type,
            "colour": FALLBACK_COLOUR,
            "sort_order": base + i,
            "legend_order": base + i,
            "facet_order": base + i,
            "alt_colour": FALLBACK_COLOUR,
            "colour_priority": base + i,
            "known": False,
        })
    return rows


def blend_colour(domain_types, style: Style | None = None) -> str:
    """One colour for a span with one or more domain types.

    Copied from scripts/make_forestspans_table.py mix_hex_colors() (the
    ForestSpans chart's colours): a plain per-channel average of the pure
    domain-type colours, rounded with Python's round(). A single type gives
    its own colour exactly. One change: that function skipped types missing
    from its palette; here an unknown observed type contributes the fallback
    grey, as it does in every other chart. The synthetic root has no type and
    gets black, as an empty list did there.
    """
    palette = _palette(style)
    cols = [palette.get(t, FALLBACK_COLOUR) for t in sorted(domain_types) if t != "(synthetic)"]
    if not cols:
        return "#000000"
    rs = [int(c[1:3], 16) for c in cols]
    gs = [int(c[3:5], 16) for c in cols]
    bs = [int(c[5:7], 16) for c in cols]
    r, g, b = (round(sum(vals) / len(vals)) for vals in (rs, gs, bs))
    return "#%02X%02X%02X" % (r, g, b)


def with_synthetic_root(spans: list[Span], n_positions: int) -> tuple[list[Span], bool]:
    """Add the synthetic full root [1..n_positions] when no observed span covers it.

    enumerate_maximal_laminar_families() puts that synthetic root into every
    family, so the span table must list it too or memberships would name a
    span the table doesn't have. It is flagged `synthetic` in spans.tsv and
    excluded from observed-span counts. Found by the shifted test dataset,
    whose data starts at position 3: nyan1308 never needed it because its
    [1-22] span is observed.
    """
    if any(span.left == 1 and span.right == n_positions for span in spans):
        return spans, False
    root = Span(1, n_positions, labels=("(root)",),
                domain_types=frozenset(["(synthetic)"]), convergence=0)
    return spans + [root], True


def load_root_position(planar_file: Path | None, root_element: str) -> int | None:
    """Position whose planar-table Elements value is `root_element`, if any."""
    if planar_file is None or not planar_file.exists():
        return None
    with planar_file.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    matches = [int(row["Position"]) for row in rows
               if (row.get("Elements") or "").strip() == root_element]
    if len(matches) > 1:
        raise ValueError(f"More than one {root_element!r} position in {planar_file}: {matches}")
    return matches[0] if matches else None


def sha256_file(path: Path) -> str:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_tsv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    """Write deterministic tab-separated rows."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fieldnames, delimiter="\t", extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)


def span_id(span: Span) -> str:
    return f"{span.left}-{span.right}"


def load_position_labels(planar_file: Path | None, n_positions: int,
                         labels_file: Path | None = None) -> list[dict]:
    """Load display labels for positions 1..n_positions.

    Priority: an explicit two-column labels file (position, label) — used when
    a dataset's chart labels differ from its planar table's short slot codes,
    as nyan1308's do; then the planar table's Position_Label column, or
    Position_Name for a planars language's planar file; then numeric labels
    — the last fallback, used both when there is no planar table and when the
    planar table has neither column (true of every CCDB planar table;
    nothing in CCDB corresponds to either).
    """
    if labels_file is not None:
        with labels_file.open(encoding="utf-8", newline="") as handle:
            labels = [
                {"position": int(row["position"]), "label": row["label"]}
                for row in csv.DictReader(handle, delimiter="\t")
            ]
        labels.sort(key=lambda row: row["position"])
        if [r["position"] for r in labels] != list(range(1, n_positions + 1)):
            raise ValueError(f"Labels file does not contain positions 1..{n_positions}: {labels_file}")
        return labels
    if planar_file is None or not planar_file.exists():
        return [
            {"position": position, "label": str(position)}
            for position in range(1, n_positions + 1)
        ]

    with planar_file.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    # A planars language's planar file names its positions in Position_Name
    # (v:verbstem); a hand-made table has Position_Label.
    label_column = next((c for c in ("Position_Label", "Position_Name") if rows and c in rows[0]), None)
    if label_column is None:
        # No label column at all -- true of every CCDB planar table
        # (chac1251_verbal's columns end at Elements) -- so there is nothing
        # to read; fall back to plain numbers rather than a KeyError.
        return [
            {"position": position, "label": str(position)}
            for position in range(1, n_positions + 1)
        ]
    labels = [
        {"position": int(row["Position"]), "label": row[label_column]}
        for row in rows
    ]
    labels.sort(key=lambda row: row["position"])
    if len(labels) != n_positions or [r["position"] for r in labels] != list(range(1, n_positions + 1)):
        raise ValueError(f"Planar file does not contain positions 1..{n_positions}: {planar_file}")
    return labels


def export_bundle(
    domain_file: Path,
    output_root: Path,
    planar_file: Path | None = None,
    labels_file: Path | None = None,
    root_element: str = "root",
    root_position_override: int | None = None,
    groupings: str = "chichewa",
    language_name: str | None = None,
    planar_type: str | None = None,
    forest_axis: str = "subset",
    highlights_file: Path | None = None,
    conflict_groups_file: Path | None = None,
    conflict_group_cap: int = 12,
    exemplary_k: int = 6,
    exemplary_include_sparsest: bool = True,
    permutations: dict[str, int] | None = None,
    seeds: dict[str, int] | None = None,
) -> Path:
    """Export one validated domain dataset and return its bundle directory.

    In addition to the all-domain bundle, export one nested bundle for each
    observed ``Domain_Type``.  All family results are produced by the same
    analysis functions; this file only serializes their results.

    ``groupings`` selects which named set of BUNDLES/FILTERS
    (planars_groupings.GROUPINGS) this dataset is analysed with: "chichewa"
    (default) for nyan1308's phonology-like/syntax-like bundles and no_tono
    filter, or "ccdb" for the single morphosyntactic + indeterminate bundle
    CCDB structures use. ``root_position_override`` overrides the planar table's
    ``Elements == root_element`` lookup with an explicit position number
    (validated against 1..n_positions), for planar tables -- like every CCDB
    one -- that don't mark a root position in ``Elements`` at all.
    ``forest_axis`` is "subset" (default: each per-type forest stops at its
    own last position, as nyan1308's always have) or "planar" (every forest
    runs over the whole planar structure; see export_forests()).
    ``permutations`` maps a test's name (PERMUTATION_TESTS) to its number
    of draws, and ``seeds`` to its seed (default 0); a test not given draws
    is not run, and its tables are not in the bundle.
    """
    permutations = dict(permutations or {})
    seeds = dict(seeds or {})
    unknown = sorted((set(permutations) | set(seeds)) - set(TESTS_BY_NAME))
    if unknown:
        raise ValueError(f"No such permutation test: {', '.join(unknown)} "
                         f"(known: {', '.join(TESTS_BY_NAME)})")
    if not domain_file.exists():
        raise FileNotFoundError(domain_file)
    if groupings not in GROUPINGS:
        raise ValueError(f"--groupings must be one of {sorted(GROUPINGS)}: {groupings!r}")
    if forest_axis not in ("subset", "planar"):
        raise ValueError(f"--forest-axis must be 'subset' or 'planar': {forest_axis!r}")

    dataset = domain_file.stem.removeprefix("domains_")
    domains_dir = domain_file.parent
    bundle_dir = output_root / dataset
    data_dir = bundle_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    bundles = GROUPINGS[groupings]["bundles"]
    filters = GROUPINGS[groupings]["filters"]
    style = grouping_style(groupings)

    tests = pd.read_csv(domain_file, sep="\t", dtype=str, comment="#")
    active_source_rows = [
        line_number
        for line_number, line in enumerate(domain_file.read_text(encoding="utf-8").splitlines(), start=1)
        if line_number > 1 and line.strip() and not line.startswith("#")
    ]
    if len(active_source_rows) != len(tests):
        raise ValueError("Could not align active tests with source TSV rows.")
    tests.insert(0, "source_row", active_source_rows)
    tests.to_csv(data_dir / "tests.tsv", sep="\t", index=False)

    if planar_file is None:
        candidate = dataset_planar_file(dataset)
        planar_file = candidate if candidate.exists() else None
    # What a planars language's domains file was built from (the
    # planars-data commit, how complete the annotation is), written beside it
    # by laminar/planars_language.py; carried into the metadata as it is.
    source_record = domain_file.with_name(f"source_{dataset}.json")
    planars_source = (json.loads(source_record.read_text(encoding="utf-8"))
                      if source_record.exists() else None)

    # Keep the full dataset's position count for every subset.  A subset may
    # stop before the final planar position but its trees still use the full
    # root coordinate system. With a planar table, that count is the table's:
    # the axis is the planar structure, not the data, and a structure's last
    # positions may be reached by no test. Without one, the largest right edge.
    planar_n = planar_position_count(planar_file)
    full_spans, n_positions = load_spans(domain_file.name, str(domains_dir),
                                         n_positions=planar_n)
    if not full_spans:
        raise ValueError(f"No usable spans found in {domain_file}.")

    def write_analysis_tables(target_dir, spans, families, adjacency, subset_tests):
        target_dir.mkdir(parents=True, exist_ok=True)
        span_lookup = {span_id(span): span for span in spans}
        span_family_count = {
            key: sum(span in family for family in families)
            for key, span in span_lookup.items()
        }
        # Row order of the span-frequency chart (laminar_spanchart.r, whose
        # generator was never committed; recovered 2026-09-15 by matching its
        # rows): every span except the full root, sorted by family count
        # ascending; ties keep the order in which the spans are first met
        # when iterating the families in order and each family's frozenset in
        # Python's iteration order -- how laminar_analysis.report_families()
        # builds its count dict. That tie order is deterministic but
        # arbitrary; it is kept only so the chart reproduces exactly.
        first_counted: dict[str, int] = {}
        for family in families:
            for span in family:
                first_counted.setdefault(span_id(span), len(first_counted))
        charted = [
            key for key, span in span_lookup.items()
            if not (span.left == 1 and span.right == n_positions)
        ]
        charted.sort(key=lambda key: first_counted.get(key, len(first_counted)))
        charted.sort(key=lambda key: span_family_count[key])
        span_chart_rank = {key: rank for rank, key in enumerate(charted, start=1)}
        span_rows = []
        for key in sorted(span_lookup, key=lambda value: tuple(map(int, value.split("-")))):
            span = span_lookup[key]
            span_rows.append({
                "span_id": key,
                "left": span.left,
                "right": span.right,
                "size": span.size,
                "convergence": span.convergence,
                "family_frequency": span_family_count[key],
                "labels": "|".join(span.labels),
                "domain_types": "|".join(sorted(span.domain_types)),
                "synthetic": span.domain_types == frozenset(["(synthetic)"]),
                "span_chart_rank": span_chart_rank.get(key, ""),
                "blend_colour": blend_colour(span.domain_types, style),
            })
        write_tsv(target_dir / "spans.tsv", [
            "span_id", "left", "right", "size", "convergence",
            "family_frequency", "labels", "domain_types", "synthetic",
            "span_chart_rank", "blend_colour"
        ], span_rows)

        family_rows = []
        membership_rows = []
        for family_number, family in enumerate(families, start=1):
            family_id = f"family_{family_number:03d}"
            family_rows.append({
                "family_id": family_id,
                "family_number": family_number,
                "n_spans": len(family),
                "newick": family_newick(family),
            })
            for span in sorted(family, key=lambda item: (item.left, item.right)):
                membership_rows.append({"family_id": family_id, "span_id": span_id(span)})
        write_tsv(target_dir / "families.tsv", ["family_id", "family_number", "n_spans", "newick"], family_rows)
        write_tsv(target_dir / "family_membership.tsv", ["family_id", "span_id"], membership_rows)

        conflict_rows = []
        for left, neighbors in adjacency.items():
            for right in neighbors:
                left_id, right_id = span_id(left), span_id(right)
                if left_id < right_id:
                    conflict_rows.append({"span_id_a": left_id, "span_id_b": right_id})
        conflict_rows.sort(key=lambda row: (row["span_id_a"], row["span_id_b"]))
        write_tsv(target_dir / "conflict_pairs.tsv", ["span_id_a", "span_id_b"], conflict_rows)
        subset_tests.to_csv(target_dir / "tests.tsv", sep="\t", index=False)
        return span_family_count, conflict_rows

    spans, _ = full_spans, n_positions
    adjacency = find_conflicts(spans)
    families, truncated = enumerate_maximal_laminar_families(spans, adjacency, n_positions)
    if truncated:
        raise RuntimeError("Family enumeration was truncated; refusing to export incomplete data.")
    table_spans, synthetic_root = with_synthetic_root(spans, n_positions)
    span_family_count, conflict_rows = write_analysis_tables(data_dir, table_spans, families, adjacency, tests)
    synthetic_id = f"1-{n_positions}" if synthetic_root else None
    selection_metadata = export_selections(dataset, families, data_dir,
                                           conflict_groups_file, conflict_group_cap,
                                           exemplary_k, exemplary_include_sparsest)

    # Display labels come from an explicit labels file when given (nyan1308's
    # chart labels differ from its planar table's slot codes); never from a
    # dataset-name special case.
    if labels_file is None:
        candidate = NC / "planar_tables" / f"display_labels_{dataset}.tsv"
        labels_file = candidate if candidate.exists() else None
    position_rows = load_position_labels(planar_file, n_positions, labels_file)
    write_tsv(data_dir / "position_labels.tsv", ["position", "label"], position_rows)

    # --root-position wins outright when given: some planar tables (every
    # CCDB one) have no Elements == root_element row at all. Otherwise fall
    # back to that lookup, as before.
    if root_position_override is not None:
        if not (1 <= root_position_override <= n_positions):
            raise ValueError(
                f"--root-position must be between 1 and {n_positions}: {root_position_override}"
            )
        root_position = root_position_override
        root_position_source = "--root-position"
    else:
        root_position = load_root_position(planar_file, root_element)
        root_position_source = "planar_table (Elements == root_element)" if root_position is not None else None

    observed_types = sorted(t.strip() for t in tests["Domain_Type"].dropna().unique())
    write_tsv(data_dir / "domain_types.tsv",
              ["domain_type", "colour", "sort_order", "legend_order", "facet_order",
               "alt_colour", "colour_priority", "known"],
              domain_type_rows(observed_types, style))

    # The permutation tests, off unless asked: they take minutes to hours,
    # the rest of the export seconds. Every test's tables from an earlier
    # export are removed first, so a test not run this time (or the
    # resolution test, skipped for want of a region) leaves none behind: the
    # renderer draws a test's chart whenever its table is there, so a
    # leftover table would be drawn as if it belonged to this data. A chart
    # function whose table is missing says so rather than failing obscurely.
    for test in PERMUTATION_TESTS:
        for name in test.tables:
            (data_dir / name).unlink(missing_ok=True)
    test_metadata = run_permutation_tests(
        PermutationInputs(domain_file, domains_dir, data_dir, bundles, n_positions, style,
                          highlights_path(dataset, highlights_file)),
        permutations, seeds)

    metadata = {
        "contract_version": "0.2.0",
        "dataset": dataset,
        # Joined into one character per accented letter (Unicode NFC): CCDB
        # stores some names' accents as separate combining marks ("Teotitlán",
        # "San Martín"), which R's PDF device draws as a period.
        "language_name": unicodedata.normalize("NFC", language_name) if language_name else language_name,
        "source_domain_file": repo_relative(domain_file),
        "source_domain_sha256": sha256_file(domain_file),
        "source_planar_file": repo_relative(planar_file) if planar_file else None,
        "source_planar_sha256": sha256_file(planar_file) if planar_file else None,
        "source_labels_file": repo_relative(labels_file) if labels_file else None,
        "root_element": root_element,
        "root_position": root_position,
        "root_position_source": root_position_source,
        "groupings": groupings,
        # Only when given, so a bundle exported without it (nyan1308's) is
        # byte-for-byte what it was; the charts then say "verbal".
        **({"planar_type": planar_type} if planar_type else {}),
        # Likewise only when not the default, for the same reason.
        **({"forest_axis": forest_axis} if forest_axis != "subset" else {}),
        "n_positions": n_positions,
        "n_active_tests": len(tests),
        "n_unique_spans": len(spans),
        "synthetic_root": synthetic_root,
        "n_conflict_pairs": len(conflict_rows),
        "n_maximal_families": len(families),
        "n_universal_spans": sum(
            frequency == len(families)
            for key, frequency in span_family_count.items() if key != synthetic_id
        ),
        "enumeration_truncated": truncated,
        # Only for a planars language, so every other bundle is unchanged.
        **({"planars_source": planars_source} if planars_source else {}),
        **selection_metadata,
        **test_metadata,
        "producer": "laminar/export_planarsviz_data.py",
        "analysis_source": "laminar/laminar_analysis.py",
    }
    (data_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # Fresh analyses of part of the data: one per observed domain type
    # (kind "domain_type"), and one per entry of the dataset's chosen
    # grouping set's filters (planars_groupings.GROUPINGS[groupings]
    # ["filters"]) that leaves out a type this dataset actually has (kind
    # "filter"; e.g. no_tono, the ForestSpans no-tonosegmental chart -- ccdb
    # has no filters, so this loop is a no-op for CCDB datasets).
    domain_types = sorted(t.strip() for t in tests["Domain_Type"].dropna().unique())
    subset_specs = [
        (domain_type.lower().replace(" ", "_").replace("-", "_"), "domain_type", [domain_type])
        for domain_type in domain_types
    ]
    for filter_id, excluded in filters:
        if set(excluded) & set(domain_types):
            subset_specs.append((filter_id, "filter", [t for t in domain_types if t not in excluded]))
    subset_index = []
    for subset_slug, subset_kind, subset_types in subset_specs:
        subset_tests = tests[tests["Domain_Type"].str.strip().isin(subset_types)].copy()
        subset_spans, _ = load_spans(
            domain_file.name, str(domains_dir), subset=subset_types
        )
        if not subset_spans:
            continue
        subset_adjacency = find_conflicts(subset_spans)
        subset_families, subset_truncated = enumerate_maximal_laminar_families(
            subset_spans, subset_adjacency, n_positions
        )
        if subset_truncated:
            raise RuntimeError(
                f"Family enumeration was truncated for subset {subset_slug!r}."
            )
        # Subset analyses use the full dataset's coordinate system.  When a
        # subset has no observed full-span root, the analysis adds a synthetic
        # root to every family; export it as a span too so memberships remain
        # self-contained and directly readable by R.
        n_observed_subset_spans = len(subset_spans)
        subset_spans, subset_synthetic = with_synthetic_root(subset_spans, n_positions)
        subset_synthetic_id = f"1-{n_positions}" if subset_synthetic else None
        subset_dir = data_dir / "subsets" / subset_slug
        subset_frequency, subset_conflicts = write_analysis_tables(
            subset_dir, subset_spans, subset_families, subset_adjacency, subset_tests
        )
        subset_metadata = {
            "contract_version": "0.2.0",
            "dataset": dataset,
            "subset_id": subset_slug,
            "kind": subset_kind,
            "domain_type": subset_types[0] if subset_kind == "domain_type" else None,
            "source_domain_file": repo_relative(domain_file),
            "source_domain_sha256": sha256_file(domain_file),
            "n_positions": n_positions,
            "n_active_tests": len(subset_tests),
            "n_unique_spans": n_observed_subset_spans,
            "synthetic_root": subset_synthetic,
            "n_conflict_pairs": len(subset_conflicts),
            "n_maximal_families": len(subset_families),
            "n_universal_spans": sum(
                frequency == len(subset_families)
                for key, frequency in subset_frequency.items() if key != subset_synthetic_id
            ),
            "enumeration_truncated": subset_truncated,
            "domain_types": subset_types,
        }
        (subset_dir / "metadata.json").write_text(
            json.dumps(subset_metadata, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        export_boundary_strength(domain_file, domains_dir, subset_dir, subset_types)
        subset_index.append({
            "subset_id": subset_slug,
            "kind": subset_kind,
            "domain_type": subset_types[0] if subset_kind == "domain_type" else None,
            "domain_types": subset_types,
            "path": f"subsets/{subset_slug}",
            "n_active_tests": len(subset_tests),
            "n_unique_spans": n_observed_subset_spans,
            "n_maximal_families": len(subset_families),
        })
    (data_dir / "subsets.json").write_text(
        json.dumps(subset_index, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    export_forests(domain_file, domains_dir, data_dir, bundles,
                   n_positions_override=n_positions if forest_axis == "planar" else None,
                   style=style)
    export_overlay_groups(domain_file, domains_dir, data_dir, n_positions, style=style)
    export_highlights(dataset, data_dir, highlights_file)
    export_tree_counts(domain_file, domains_dir, data_dir, bundles, style=style)
    export_boundary_strength(domain_file, domains_dir, data_dir, n_positions=n_positions)
    return bundle_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain-file", type=Path, required=True)
    parser.add_argument(
        "--output-dir", type=Path, default=None,
        help="Folder the bundle folder goes in. Default: the dataset's (datasets.bundle_root(): "
             "planars-data for a planars language, else NonCollaborative/results/chart_data)",
    )
    parser.add_argument("--planar-file", type=Path, default=None)
    parser.add_argument(
        "--labels-file", type=Path, default=None,
        help="TSV with position and label columns; default planar_tables/display_labels_<dataset>.tsv if present",
    )
    parser.add_argument(
        "--root-element", default="root",
        help="Elements value marking the root position in the planar table (default: root)",
    )
    parser.add_argument(
        "--root-position", type=int, default=None, metavar="N",
        help="Position number that is the root, overriding the planar table's "
             "Elements == root_element lookup (validated against 1..n_positions). "
             "Needed for planar tables -- every CCDB one -- that don't mark a root "
             "position in Elements at all.",
    )
    parser.add_argument(
        "--groupings", choices=sorted(GROUPINGS), default="chichewa",
        help="Named set of domain-type bundles/filters this dataset is analysed "
             "with (planars_groupings.GROUPINGS): 'chichewa' (default) for "
             "nyan1308's phonology-like/syntax-like bundles and no_tono filter, "
             "or 'ccdb' for the single morphosyntactic + indeterminate bundle "
             "CCDB structures use.",
    )
    parser.add_argument(
        "--language-name", default=None,
        help="Human-readable language name for chart titles, e.g. Chichewa (titles fall back to the dataset id)",
    )
    parser.add_argument(
        "--planar-type", default=None,
        help="What the planar structure is of, for axis titles such as 'Positions on the "
             "nominal planar structure' (default: the charts say 'verbal')",
    )
    parser.add_argument(
        "--forest-axis", choices=["subset", "planar"], default="subset",
        help="Where each per-domain-type forest's axis stops: 'subset' (default) at that "
             "type's last position, as nyan1308's forests always have; 'planar' at the "
             "planar structure's last position, like every other chart (CCDB bundles)",
    )
    parser.add_argument(
        "--highlights-file", type=Path, default=None,
        help="TSV of named position highlights; default planar_tables/highlights_<dataset>.tsv if present",
    )
    parser.add_argument(
        "--conflict-groups-file", type=Path, default=None,
        help="TSV of group_id, defining_span_id; default planar_tables/conflict_groups_<dataset>.tsv if present",
    )
    parser.add_argument(
        "--conflict-group-cap", type=int, default=12,
        help="Most trees the conflict-groups chart draws per group (default: 12)",
    )
    parser.add_argument(
        "--exemplary-k", type=int, default=6,
        help="Representative families the exemplary-trees charts pick by coverage (default: 6)",
    )
    parser.add_argument(
        "--no-exemplary-sparsest", action="store_true",
        help="Don't add the family with the least evidence to the exemplary selection",
    )
    # One pair of flags per permutation test, from PERMUTATION_TESTS. Each is
    # off by default because it is slow (one family enumeration per draw:
    # minutes to hours, against the rest of the export's seconds); 5000 draws,
    # seed 0, is what made the committed files and what the weekly run uses.
    # Tests asked for together run side by side (run_permutation_tests()).
    for test in PERMUTATION_TESTS:
        parser.add_argument(
            test.flag, type=int, default=0, metavar="N", dest=f"{test.name}_permutations",
            help=f"Also run {test.help} with N draws and put its tables in the bundle.",
        )
        parser.add_argument(
            test.flag.removesuffix("-permutations") + "-seed", type=int, default=0,
            dest=f"{test.name}_seed",
            help=f"Seed for {test.flag} (default: 0, what made the committed files)",
        )
    args = parser.parse_args()

    output_dir = args.output_dir or bundle_root(args.domain_file.stem.removeprefix("domains_"))
    bundle_dir = export_bundle(args.domain_file, output_dir, args.planar_file,
                               # By name, not position, from here down: this is
                               # the tail of a long signature and each new
                               # option (--root-position, --groupings) adds
                               # another. Passed positionally, an addition that
                               # misses this call silently leaves the new option
                               # at its default rather than failing -- which is
                               # what happened when --arbitrary-layers-permutations
                               # was added (the tests now come from
                               # PERMUTATION_TESTS, so a new one can't miss it).
                               labels_file=args.labels_file,
                               root_element=args.root_element,
                               root_position_override=args.root_position,
                               groupings=args.groupings,
                               language_name=args.language_name,
                               planar_type=args.planar_type,
                               forest_axis=args.forest_axis,
                               highlights_file=args.highlights_file,
                               conflict_groups_file=args.conflict_groups_file,
                               conflict_group_cap=args.conflict_group_cap,
                               exemplary_k=args.exemplary_k,
                               exemplary_include_sparsest=not args.no_exemplary_sparsest,
                               permutations={t.name: getattr(args, f"{t.name}_permutations")
                                             for t in PERMUTATION_TESTS},
                               seeds={t.name: getattr(args, f"{t.name}_seed")
                                      for t in PERMUTATION_TESTS})
    print(f"Exported planarsviz bundle: {bundle_dir}")


if __name__ == "__main__":
    main()

"""Migration aid: from a span-coded language to element coding.

What it does: helps move a language coded the older way (one row per
diagnostic, with its span's left and right edge, as in
NonCollaborative/domains/domains_<lang>.tsv) to planars' element coding (a
planar listing every element, and a tab per class and construction answered
element by element). Read-only; it writes nothing.

  check-planar   runs the tooling's own planar validator on a draft
                 planar_<lang>.tsv and lists every element that is not an
                 ordinary formative (category labels, the keystone), so a
                 misspelt or unregistered label shows before any sheet is made.
  map-spans      renumbers the old spans onto the new planar's positions
                 (the element planar may add positions, e.g. for a suffix that
                 reorders) from a two-column position map (old, new), and
                 prints each diagnostic with its old and new edges and the
                 new positions' names.

Why: Chichewa (nyan1308) was coded with spans in Jeff's draft ms. and is the
first language moved to element coding (2026-12-29). The CCDB structures
(NonCollaborative/domains/domains_<Planar_ID>.tsv) are coded the same way,
so the same steps apply to them.

Run: first used 2026-12-29 for nyan1308.

Usage (the draft planar sits in coded_data/.drafts/<lang>/ until the
language is onboarded, then in coded_data/<lang>/lang_setup/):
    python migrations/span_coding_to_elements.py check-planar coded_data/.drafts/nyan1308/planar_nyan1308.tsv
    python migrations/span_coding_to_elements.py map-spans \\
        NonCollaborative/domains/domains_nyan1308.tsv \\
        coded_data/.drafts/nyan1308/position_map.tsv \\
        coded_data/.drafts/nyan1308/planar_nyan1308.tsv

Post-run checks: none (read-only). Once the language's diagnostics file
exists: python -m coding validate-coding --lang <lang> and check-codebook.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from coding.make_forms import classify_element  # noqa: E402
from coding.validate_planar import validate_planar_df  # noqa: E402
from planars.elements import split_elements  # noqa: E402


def _read_tsv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)


def check_planar(planar_path: Path) -> int:
    """Validate a draft planar; return the number of validation issues."""
    df = _read_tsv(planar_path)
    issues = validate_planar_df(df)
    for issue in issues:
        print(issue)
    print(f"{len(issues)} validation issue(s) in {planar_path.name}")
    print("\nElements that are not plain formatives:")
    for _, row in df.iterrows():
        odd = {e: kind for e in split_elements(row["Elements"])
               if (kind := classify_element(e)) != "formative"}
        if odd:
            print(f"  {row['Position']:>3} {row['Position_Name']}: {odd}")
    return len(issues)


def map_spans(domains_path: Path, map_path: Path, planar_path: Path) -> int:
    """Print each old diagnostic's span renumbered onto the new planar;
    return the number of edges the map does not cover."""
    domains = _read_tsv(domains_path)
    mapping = {int(r["old"]): int(r["new"]) for _, r in _read_tsv(map_path).iterrows()}
    names = {int(r["Position"]): r["Position_Name"] for _, r in _read_tsv(planar_path).iterrows()}
    unmapped = 0
    print("diagnostic\ttype\told\tnew\tnew positions")
    for _, row in domains.iterrows():
        label = row["Test_Labels"]
        if label.startswith("#"):
            continue  # commented out in the old coding
        left, right = int(row["Left_Edge"]), int(row["Right_Edge"])
        if left not in mapping or right not in mapping:
            print(f"{label}\t{row['Domain_Type']}\t{left}-{right}\tNOT IN MAP")
            unmapped += 1
            continue
        new_left, new_right = mapping[left], mapping[right]
        print(f"{label}\t{row['Domain_Type']}\t{left}-{right}\t{new_left}-{new_right}\t"
              f"{names.get(new_left, '?')} .. {names.get(new_right, '?')}")
    return unmapped


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="step", required=True)
    p = sub.add_parser("check-planar", help="validate a draft element planar")
    p.add_argument("planar", type=Path)
    p = sub.add_parser("map-spans", help="renumber old spans onto the new planar")
    p.add_argument("domains", type=Path)
    p.add_argument("position_map", type=Path)
    p.add_argument("planar", type=Path)
    args = parser.parse_args(argv)
    if args.step == "check-planar":
        return 1 if check_planar(args.planar) else 0
    return 1 if map_spans(args.domains, args.position_map, args.planar) else 0


if __name__ == "__main__":
    sys.exit(main())

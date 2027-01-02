"""One-time migration: rewrite co_exponents answers as co-exponent sets.

What it does: on a language's biuniqueness_deviations elements tab, replaces
each co_exponents answer written in the old notation (the partner's
positions, filled in from every side: "v:tamp, v:fv" on si-'s row, "v:neg1,
v:neg2, v:tamp" on -e's) with the new one (planars/co_exponent_sets.py): each
set once, on its leftmost piece's row, naming the other pieces as
form@position; the other pieces' cells blank.

Why: the old notation counted every extended-exponence domain twice (once
from each side), and a position holding several forms could not say which
one was meant, so Chichewa's three TAMP sets (si- na- -e, sa- -e, nga- -e)
came out as one lump (Jeff, 2027-01-01; #362).

The new values are written out below, per language, never guessed: which
pieces go together is a linguistic call. Every non-blank co_exponents cell on
the tab must have an entry, and every entry must read cleanly against the
planar, or nothing is written. English [stan1293] is added once #362 settles
its sets.

Run: 2027-01, after restructure-sheets renamed Chichewa's v:recp/v:pass to
v:recp2/v:pass2 (#361).

Usage:
    python migrations/co_exponents_as_sets.py --lang nyan1308           # dry run
    python migrations/co_exponents_as_sets.py --lang nyan1308 --apply   # write

Then:
    python -m coding import-sheets --apply
    python -m coding generate-sheets --lang LANG --regen-construction biuniqueness_deviations:morphemes --confirm-drop
    (import, then the same for :morphs), draft the new rows' answers
    (draft-answers), import, and check the derived spans.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
from gspread.utils import rowcol_to_a1  # noqa: E402

from coding import biuniqueness_rows as br  # noqa: E402
from coding import drive, drive_door, drive_ids  # noqa: E402
from coding.drive_doorway import get_doorway  # noqa: E402
from planars import co_exponent_sets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COLUMN = "co_exponents"

# {lang: {(Element as the sheet shows it, Position_Name): new co_exponents}}.
# "" empties the cell: that form is not the leftmost piece of any set.
NEW_VALUES: Dict[str, Dict[Tuple[str, str], str]] = {
    "nyan1308": {
        # Negative past si- ... na- ... -e (medium confidence, not in the ms.).
        ("[si-][NEG]", "v:neg1"): "na-@v:tamp, -e@v:fv",
        # Subordinate negative sa- ... -e.
        ("[sa-][NEG.SBRD]", "v:neg2"): "-e@v:fv",
        # Permissive nga- ... -e (the ms.'s Tone Pattern 1 tables).
        ("[nga-][PERM]", "v:tamp"): "-e@v:fv",
        # 2pl object ku- ... -ni.
        ("[ku-][2ndOBJ/15/17]", "v:om"): "-ni@v:2pl",
        # The doubled reciprocal -an ... -an.
        ("[-an]", "v:recp1"): "-an@v:recp2",
        ("[-an]", "v:recp2"): "",
        ("[-e]", "v:fv"): "",
        ("[-ni]", "v:2pl"): "",
    },
    # Settled by Jeff on #362 (2027-01-01). Sets across stacked auxiliaries
    # (has been destroyed) are left out: #364, tied to #298.
    "stan1293": {
        # Fronted progressive and fronted passive (Is he walking? Was it destroyed?).
        ("be", "v:frontedauxiliary"): "-ing@v:verbinflection; -ed@v:verbinflection",
        # Fronted perfect (Has he walked?); have vs ha at 3 is on #298.
        ("have", "v:frontedauxiliary"): "-ed@v:verbinflection",
        ("ha", "v:perfect"): "-ed@v:verbinflection",
        ("[be-]", "v:passive"): "-ed@v:verbinflection",
        ("be", "v:progressive"): "-ing@v:verbinflection",
        ("[-ed]", "v:verbinflection"): "",
        ("[-ing]", "v:verbinflection"): "",
    },
}


def plan(lang: str, rows: List[List[str]], planar_df: pd.DataFrame) -> Tuple[Dict[int, Tuple[str, str]], List[str]]:
    """{data row index: (old, new)} for the cells that change, and problems."""
    table = NEW_VALUES[lang]
    header = rows[0]
    e, p, c = header.index("Element"), header.index("Position_Name"), header.index(COLUMN)
    at, order = br.elements_at(planar_df, lang), br.position_order(planar_df, lang)
    changes: Dict[int, Tuple[str, str]] = {}
    problems: List[str] = []
    seen = set()
    for i, row in enumerate(rows[1:]):
        row = row + [""] * (len(header) - len(row))
        key = (row[e].strip(), row[p].strip())
        old = row[c].strip()
        if key not in table:
            if old:
                problems.append(f"{key[0]} at {key[1]} holds '{old}' and has no entry")
            continue
        seen.add(key)
        new = table[key]
        _, bad = co_exponent_sets.read_cell(new, key[0], key[1], at, order)
        problems += [f"{key[0]} at {key[1]}: {b}" for b in bad]
        if new != old:
            changes[i] = (old, new)
    problems += [f"{k[0]} at {k[1]}: no such row on the tab" for k in table if k not in seen]
    return changes, problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True, choices=sorted(NEW_VALUES))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    lang = args.lang

    planar_df = pd.read_csv(ROOT / "coded_data" / lang / "lang_setup" / f"planar_{lang}.tsv",
                            sep="\t", dtype=str, keep_default_na=False)
    sid = drive_ids.class_sheet_id(drive._load_drive_config(), lang, br.CLASS_NAME)
    ws = get_doorway().open_spreadsheet(sid).worksheet(br.ELEMENTS)
    rows = ws.get_all_values()
    changes, problems = plan(lang, rows, planar_df)
    for i, (old, new) in sorted(changes.items()):
        row = rows[i + 1]
        print(f"  row {i + 2} {row[0]} at {row[1]}: '{old}' -> '{new}'")
    if problems:
        print("\nNothing was written:")
        print("\n".join(f"  {x}" for x in problems))
        sys.exit(1)
    if not args.apply:
        print(f"\n{len(changes)} cell(s) would change. Dry run: pass --apply to write.")
        return
    c = rows[0].index(COLUMN) + 1
    with drive_door.replacing(ws, "co_exponents rewritten as co-exponent sets, each on its "
                                  "leftmost piece's row (Jeff, 2027-01-01, #362)"):
        for i, (_, new) in sorted(changes.items()):
            ws.update([[new]], rowcol_to_a1(i + 2, c))
    print(f"\nWrote {len(changes)} cell(s).")


if __name__ == "__main__":
    with drive_door.running("migration co_exponents_as_sets", may_write="--apply" in sys.argv):
        main()

"""One-time migration: blank the KEYSTONE cell that sync-params filled with
'NA' in each criterion column it added to Chichewa's tabs on 2026-12-31.

Motivation: sync-params --remove --apply (2026-12-31) gave 62 blank Chichewa
[nyan1308] tabs their new columns (segmental and tonal rule kinds: trigger,
environment, applies; tonosegmental associates and sponsors; intonational
associates). It filled every new column's keystone cell with 'NA', as if the
keystone took no part, but these classes are keystone-agnostic: the root is
answered like any position (generate-sheets leaves its cell blank). The bug
is fixed in coding/sync_params.py (keystone_na_for); this repairs the cells it
wrote.

A cell is blanked only when (a) its column is not in the tab as imported
before the sync (planars-data commit 71e9937, the log-change just before it),
so no annotator wrote it, (b) it holds 'NA', and (c) keystone_na_for says the
keystone cell of that column starts blank. Anything else is left alone.
Run: 2026-12-31, after sync-params and import-sheets.

Usage:
    python migrations/blank_keystone_na_in_new_columns.py           # dry run
    python migrations/blank_keystone_na_in_new_columns.py --apply   # write

Post-run checks:
    python -m coding import-sheets --apply --lang nyan1308   # no KEYSTONE 'na' warnings
"""
from __future__ import annotations

import csv
import io
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gspread.utils import rowcol_to_a1  # noqa: E402

from coding import drive_door, drive_ids  # noqa: E402
from coding.drive import _load_drive_config  # noqa: E402
from coding.drive_doorway import get_doorway  # noqa: E402
from coding.generate_sheets import CODED_DATA  # noqa: E402
from coding.sync_params import _get_current_params, keystone_na_for  # noqa: E402
from planars.schema_values import is_keystone  # noqa: E402

LANG = "nyan1308"
BEFORE = "71e9937"   # planars-data: log-change of the diagnostics file, before sync-params


def header_before(class_name: str, construction: str) -> list:
    done = subprocess.run(["git", "-C", str(CODED_DATA), "show",
                           f"{BEFORE}:{LANG}/{class_name}/{construction}.tsv"],
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f"{class_name}/{construction}: no TSV at {BEFORE}: {done.stderr.strip()}")
    return next(csv.reader(io.StringIO(done.stdout), delimiter="\t"))


def main() -> None:
    apply = "--apply" in sys.argv
    doorway = get_doorway()
    plans = []
    for class_name, spreadsheet_id in sorted(drive_ids.class_sheets(_load_drive_config(),
                                                                    LANG).items()):
        ss = doorway.open_spreadsheet(spreadsheet_id)
        for ws in ss.worksheets():
            rows = ws.get_all_values()
            if not rows:
                continue
            criteria, _ = _get_current_params(rows[0])
            if not (CODED_DATA / LANG / class_name / f"{ws.title}.tsv").exists():
                continue
            old = set(header_before(class_name, ws.title))
            new = [c for c in criteria if c not in old]
            if not new:
                continue
            ks = [i for i, r in enumerate(rows) if i and len(r) > 1 and is_keystone(r[1])]
            if len(ks) != 1:
                raise SystemExit(f"{class_name}/{ws.title}: {len(ks)} keystone rows")
            r = ks[0]
            starts_na = set(keystone_na_for(LANG, class_name, ws.title, criteria))
            cells = [(rows[0].index(c), c) for c in new
                     if c not in starts_na
                     and (rows[r] + [""] * len(rows[0]))[rows[0].index(c)].strip().lower() == "na"]
            if cells:
                plans.append((ws, class_name, r, cells))
    for ws, class_name, r, cells in plans:
        print(f"{class_name}/{ws.title}: blank KEYSTONE {', '.join(c for _, c in cells)}")
    print(f"\n{len(plans)} tab(s), {sum(len(c) for *_, c in plans)} cell(s).")
    if not apply:
        print("Dry run: pass --apply to write.")
        return
    for ws, class_name, r, cells in plans:
        with drive_door.replacing(ws, "KEYSTONE 'NA' that sync-params wrote in new columns "
                                      "blanked: the root is answered here (2026-12-31)"):
            for col, _ in cells:
                ws.update([[""]], rowcol_to_a1(r + 1, col + 1))
    print("Written.")


if __name__ == "__main__":
    with drive_door.running("migration blank_keystone_na_in_new_columns",
                            may_write="--apply" in sys.argv):
        main()

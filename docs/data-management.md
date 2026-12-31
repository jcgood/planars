# Data management

This document describes the two-repository architecture, the format of input files, and how annotation data is organized on disk.

---

## Two-repository architecture

The project uses two separate git repositories:

- **`planars`** (this repo) — the library and coordinator tooling. Public.
- **`planars-data`** — annotation data. Private; restricted to authorized coordinators.

Coordinators clone both and nest `planars-data` inside `planars` as `coded_data/`. The outer repo ignores `coded_data/` entirely (it is listed in `.gitignore`). All `coding/` scripts find data at `coded_data/` with no extra configuration.

Code and data are always committed and pushed separately — they go to different repositories. See the [Coordinator guide](coordinator-guide.md) for setup instructions and the daily git workflow.

---

## Repository structure

```
planars/                        Core library
  io.py                         Shared TSV/Sheets loader
  spans.py                      Span computation functions
  <class_name>.py               One analysis module per class in schemas/diagnostic_classes.yaml
  charts.py                     Span collection and domain chart
                                (every file: planars/CLAUDE.md)
coding/                         Google Sheets workflow tools (python -m coding <command>)
                                (every command: python -m coding registry;
                                every file: its module docstring;
                                rules: coding/CLAUDE.md)
coded_data/{lang_id}/           Annotation data per language (in planars-data repo)
  lang_setup/                 Planar structure TSV + diagnostics_{lang_id}.yaml
  {class_name}/                 Filled TSVs per analysis class
  archive/{class_name}/         Superseded TSVs (after import-sheets --overwrite-existing or retire-classes, which retires a class)
coded_data/synth0001/           Synthetic second-language dataset (not real data)
notebooks/
  templates/                    Boilerplate notebooks used by generate-notebooks
  archive/                      Superseded notebooks
tests/snapshots/                Regression test baselines
schemas/
  diagnostic_criteria.yaml      Diagnostic criterion definitions and allowed values
  diagnostic_classes.yaml       Analysis class schema (applicability, required criteria, span rules)
  diagnostic_classes_status.yaml  Process/tracking state for the same classes (status, collection_required, etc.)
  planar.yaml                   Planar structure ontology (structural columns, element conventions)
  terms.yaml                    Analytical vocabulary (strict/loose span, etc.) and chart labels
  languages.yaml                Per-language metadata (Glottolog fields, annotator, example style)
  issue_labels.yaml             The GitHub issue labels
  decisions.tsv                 The framework's decision log (written by record-decision)
docs/                           Documentation (this directory)
```

---

## Planar structure: lang_setup/

Each language has a `lang_setup/` directory containing:

- `planar_{lang_id}.tsv` — the planar structure (archived versions: `planar_{lang_id}_{date}.tsv`, date = when superseded)
- `diagnostics_{lang_id}.yaml` — which analyses to run and with which diagnostic criteria

The language ID is inferred from the planar filename: `planar_stan1293.tsv` → `stan1293`. Archived planar files carry a datestamp suffix; the inference handles both forms.

### Planar structure TSV

Defines the ordered sequence of positions and their elements. Required columns:

| Column | Contents |
|---|---|
| `Position_Number` | Sequential integer; positions must be contiguous |
| `Position_Name` | Unique name for the position; keystone must be named `v:verbstem` |
| `Element` | Element label (form or form-type within the position) |
| `Position_Type` | Type of position (see `schemas/planar.yaml`) |
| `Class_Type` | Class of element |

Elements with leading or trailing hyphens are wrapped in `[brackets]` to avoid spreadsheet parsing issues (e.g., `-suffix` → `[-suffix]`).

The **keystone position** (`v:verbstem`) is the anchor for all span computations. It must be present. In filled TSVs, keystone rows carry actual criterion values (not `NA`) so they can participate in blocking condition checks (stress, aspiration). They are excluded from span expansion — `load_filled_tsv` returns the keystone rows separately as `keystone_df`.

---

## diagnostics_{lang_id}.yaml

Controls which analyses and constructions are run for a language. It is the language's one diagnostics file: every command reads it (through `make_forms._read_diagnostics_for_language`), and the language's diagnostics Google Sheet is a read-only copy of it. (Until 2026-10-27 a `diagnostics_{lang_id}.tsv` copy sat beside it; `check-codebook` check 7 reports one that comes back.) The rules for writing it are in `schemas/__init__.py`. In outline:

```yaml
language: stan1293                 # must match the planar filename
classes:
  metrical:                        # the analysis module (and class sheet)
    constructions: [stress_domain] # the sheet's tabs
    criteria:                      # every criterion lists its allowed values
      accented: [y, n, both]
      independence: [y, n, na]
```

There is no `y/n` default: a criterion with no values is an error. A class whose constructions ask different questions lists them under `construction_criteria` instead, or, for segmental and tonal, names each construction's rule kind under `rule_kinds` (trigger-target, environment-target), whose criteria and values come from the schema. `coding/generate_sheets.py` applies per-column dropdown validation using these values. `coding/import-sheets` validates each cell against its allowed set (always also accepts `na` and `?`).

On the diagnostics Sheet and the proposal sheet the same file is shown as rows (`Class`, `Language`, `Constructions`, `Criteria`), criteria in brace syntax, e.g. `accented{y/n/both}, independence{y/n/na}`.

It is also what notebook generation reads — `generate-notebooks` takes each language's analysis classes from it. Adding a class there and running `generate-notebooks --apply` includes it in the notebooks; its section header is the class's `display_name` in `schemas/diagnostic_classes.yaml`.

---

## coded_data/ layout

```
coded_data/
  {lang_id}/
    lang_setup/
      planar_{lang_id}-{date}.tsv
      diagnostics_{lang_id}.yaml
    {class_name}/
      {construction}.tsv              ← imported from Google Sheets
      archive/                        ← old sheets archived to Drive (not local files)
  synth0001/                          ← synthetic test language (not real data)
```

Filled TSV filenames use the pattern `{construction}.tsv`. The language ID and analysis class are encoded in the directory path, not the filename.

### Where the Drive files are: the ID file

`coded_data/drive_config.json` (the ID file), in private planars-data, is the one record of where every Drive file the tooling made is; commands read and write it through `coding/drive_ids.py`. It holds:

- `_root_folder_id` — the `ConstituencyTypology` top-level Drive folder
- `_all_languages_notebook_file_id` — the coordinator notebook
- Per-language: `folder_id`, `planar_spreadsheet_id`, `diagnostics_spreadsheet_id`, `proposal_spreadsheet_id` (with the Sheets' URLs), `notes_doc_id`, `domains_notebook_file_id`, `report_notebook_file_id`, `report_file_id`, `class_sheets` (each class sheet's ID and version), `status_sheet_id`, `notification_issue`

Which constructions a sheet has is read from the sheet's labelled tabs; which it should have, from `diagnostics_{lang_id}.yaml`.

The Colab notebooks don't read the ID file: they find a language's sheets by the labels on them (`planars/from_sheets.py`). Until 2026-10-29 they read a copy of these IDs, the manifest (`manifest.json` on Drive), which went stale more than once and was deleted (Phase 10 unit 11c).

It contains no credentials, but its IDs point at unpublished data, so it belongs to planars-data, not the public planars repo (moved there 2026-10-12; earlier it was committed to planars, and this page wrongly called it gitignored). The daily refresh commits its changes along with the other planars-data files.

---

## Design principles

The planars data model was developed independently but shares fundamental design principles with [AUTOTYP](https://github.com/autotyp/autotyp-data) (see Witzlack-Makarevich et al., "Managing AUTOTYP Data: Design Principles and Implementation," ch. 56 in *The Open Handbook of Linguistic Data Management*, MIT Press). These principles explain architectural decisions that might otherwise seem arbitrary.

**Late aggregation**: Raw annotation data is stored exhaustively at the lowest level — y/n per element per position. All derived categories (spans, domain types, partial vs. complete distinctions) are computed algorithmically in the analysis modules, not stored. This means the same annotation files can answer different research questions as the theoretical framework evolves, without recoding. Never aggregate during data collection.

**Autotypology (dynamic schema)**: The diagnostic criterion definitions in `schemas/diagnostic_criteria.yaml` and analysis classes in `schemas/diagnostic_classes.yaml` are not a fixed a priori etic grid. They are updated throughout data collection as new languages reveal new phenomena. The `[PLACEHOLDER]` and `[NEEDS REVIEW]` markers in these files reflect genuine ongoing theoretical work, not incomplete implementation. This is by design; AUTOTYP observes that typologies typically stabilize after ~40–50 entries.

**Definition files vs. data files**: `schemas/` files are *definition files* — they list possible criterion values with linguistic definitions and are updated dynamically. Filled TSVs under `coded_data/` are *data files* — actual annotations for individual languages. Keep them clearly separate.

**Language reports**: Free-text documents containing paradigms, citation examples, and motivation for coding decisions serve as an audit trail connecting annotations to their empirical basis. Planars currently relies on source chapters in this role; a structured language report format for production onboarding is an open question (see issue #68).

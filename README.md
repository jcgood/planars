# planars

A Python toolkit for deriving morphosyntactic constituency spans from annotated planar structures, designed for cross-linguistic typological research.

Planar structures are ordered sequences of positions representing the morphosyntactic template of a language's verbal domain. Each position is filled by one or more elements (forms or form-types). Researchers annotate elements with diagnostic parameters, and this toolkit derives **spans** — ranges of positions identified as domains by various constituency tests.

This toolkit builds on the theoretical framework developed in:

> Tallman, Adam J. R., Sandra Auderset, and Hiroto Uchihara (eds.). 2024. *Constituency and convergence in the Americas*. Topics in Phonological Diversity 1. Berlin: Language Science Press. doi:[10.5281/zenodo.10559861](https://doi.org/10.5281/zenodo.10559861)

---

## Requirements

- Python 3.9+
- [pandas](https://pandas.pydata.org/)
- [gspread](https://docs.gspread.org/) + google-auth + google-api-python-client (Google Sheets workflow only)

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

---

## Documentation

| Guide | For whom | What you will find |
|---|---|---|
| [Collaborator guide](docs/collaborator-guide.md) | Annotators filling in Google Sheets | Opening your sheet, filling in values, viewing results in Colab, fixing validation errors |
| [Coordinator guide](docs/coordinator-guide.md) | Project coordinators managing data and sheets | Repository setup, daily git workflow, adding languages, all `coding/` commands |
| [Analyses](docs/analyses.md) | Researchers and library contributors | Span types, all 15 analysis modules, parameter reference, `[AUTO-DERIVED]` status notes |
| [Planar design principles](docs/planar-design-principles.md) | Researchers and coordinators building a planar | How a planar structure is built and why: positions, variably ordered elements, morpheme labels, position and class types, standard labels. Generated from `schemas/planar.yaml` (never edited by hand) |
| [Notebooks](docs/notebooks.md) | All users | Contributor, coordinator, and validation Colab notebooks — what they contain and how to use them |
| [Data management](docs/data-management.md) | Coordinators and developers | Two-repo architecture, planar input format, `diagnostics_{lang_id}.yaml` format, `coded_data/` layout |
| [Chapter generation](docs/chapter-generation-plan.md) | Researchers | Plan: generating the data-driven parts of the chapters (definitions, planar tables, span results, analysis) and keeping them current as the annotation changes. Phases 1–3 are built: the `chapters/` package gathers every value a language's chapter cites (`python -m chapters values --lang <glottocode>`), and `python -m coding build-chapters` writes the volume's chapters (outline, LaTeX fragments, prose slots) into planars-data's `.papers/` |
| [Laminar analysis](docs/laminar-analysis-plan.md) | Researchers | The `laminar/` package (laminar-family analysis and chart bundles for any dataset; `python -m laminar charts <dataset>`) and `planarsviz/` (the R chart package); guides in [laminar/README.md](laminar/README.md), [laminar/INDEX.md](laminar/INDEX.md) and [planarsviz/docs/](planarsviz/docs/guide.md) (guide, tutorial, chart catalogue); current state in [docs/laminar-analysis-progress.md](docs/laminar-analysis-progress.md). R package versions are pinned by `renv.lock` and `.Rprofile` at the repo root |
| [Testing](docs/testing.md) | Developers | Regression snapshot tests, synthetic test language (`synth0001`) |
| [References](docs/references.md) | All users | Full bibliography in ULSS and BibTeX; how to cite the toolkit and individual language analyses |

For diagnostic criterion definitions and span rules, see `schemas/diagnostic_criteria.yaml` and `schemas/diagnostic_classes.yaml`. For analytical term definitions, see `schemas/terms.yaml`.

---

## How to cite

**Citing the planars toolkit:**

> Good, Jeff & Adam J. R. Tallman. 2026. *planars*: A Python toolkit for deriving morphosyntactic constituency spans from annotated planar structures (version 0.1.0a87). Zenodo. doi:[10.5281/zenodo.24591736](https://doi.org/10.5281/zenodo.24591736)

Version 0.1.0a88 (doi:[10.5281/zenodo.25251177](https://doi.org/10.5281/zenodo.25251177)) fixes the English dataset's rebuild check for anyone without the project's private data; use it to rerun that check. To cite whichever version is newest, use the DOI for all versions, [10.5281/zenodo.24591735](https://doi.org/10.5281/zenodo.24591735). A `CITATION.cff` file is included in the repository root for citation manager import.

**Released with it (November 2026):**

> Good, Jeff & Adam J. R. Tallman. 2026. Report of the constituency typology project (November 2026). Zenodo. doi:[10.5281/zenodo.24591740](https://doi.org/10.5281/zenodo.24591740)

> Tallman, Adam J. R. & Jeff Good. 2026. English [stan1293]: planars constituency annotation (version 0.0.1). Zenodo. doi:[10.5281/zenodo.24591738](https://doi.org/10.5281/zenodo.24591738)

The archived copy of the software leaves out `NonCollaborative/` (Jeff's working area, including Chichewa results coded under an older system), so the tests that read it skip there.

**Citing the underlying theoretical framework:**

> Tallman, Adam J. R., Sandra Auderset & Hiroto Uchihara (eds.). 2024. *Constituency and convergence in the Americas* (Topics in Phonological Diversity 1). Berlin: Language Science Press. doi:10.5281/zenodo.10559861

**Citing specific language analyses:**

When reporting results for a specific language, please also cite the relevant chapter from Tallman, Auderset & Uchihara (2024). BibTeX entries and ULSS-formatted citations for all chapters that have informed this codebase are collected in [docs/references.md](docs/references.md).

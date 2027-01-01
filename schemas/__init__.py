"""schemas — YAML schema files for the planars project.

This directory is a Python package so that its YAML files are included
when planars is installed (e.g. via ``pip install`` in Colab).  The package
itself contains no executable code; it exists solely to make the schema
files accessible via ``importlib.resources``.

Each file's own header comments say what each of its keys means; this list
says which file owns what. After editing any of them, run
``python -m coding integrity-check`` and ``python -m coding check-codebook``.

Six of them are *sources* (``coding/source_log.py``, ``SCHEMA_SOURCES``:
diagnostic_classes, diagnostic_criteria, planar, terms, languages,
classifications): every
change to one gets a line in ``changes.tsv``, written by
``python -m coding log-change`` (coordinator guide, "Editing a source by
hand"); a commit holding an unlogged one is refused. The others are
listed in ``NOT_LOGGED`` there, with the reason.

Files
-----
changes.tsv
    The schemas' change log (Phase 10 unit 17): one line per change to a
    source above, with its change class, layer, the answers it broke and
    the spans it moved (measured), and the file's fingerprint. Written by
    ``log-change`` and ``lookup-lang``, never by hand; the schemas' version
    is counted from it (``coding/versions.py``). Each language's sources are
    logged in its own ``coded_data/{lang_id}/changes.tsv``. Not used in Colab.

diagnostic_classes.yaml
    Normative schema for the linguistic content of analysis classes: domain
    type (morphosyntactic / phonological / indeterminate), whether a class is
    universal or conditional, its constructions and their row shape
    (``row_type``: ``element``, ``pair_rows`` or ``keyed_rows``; feeder tabs
    say ``produces_spans: false``), required criteria, keystone settings
    (``keystone_active_default``, ``keystone_na_criteria``) and the
    ``span_rule``. A rule change must also reach the module's
    docstring and comments (coordinator guide, "Updating a span rule").

diagnostic_classes_status.yaml
    Process/tracking state for the same classes: status, criterion_set_status,
    collection_required, span_rule_hash, sheet_instructions,
    module_pending and include_planar_reference_tab. Split out from diagnostic_classes.yaml in
    Phase 3 of the data layer redesign (issue #271) because the two move at
    different rates. coding/schemas.py's load_diagnostic_classes() merges
    both files by class name at read time. ``status`` values are listed in
    the file's header; only a coordinator promotes a class to ``stable``
    (CLAUDE.md § Conventions, "Analysis status").

diagnostic_criteria.yaml
    Source of truth for diagnostic criterion definitions, valid values, and
    linguistic descriptions (``[PLACEHOLDER]`` marks a missing description,
    ``[NEEDS REVIEW]`` a provisional rule).  Key machine-readable entries:
      always_allowed_values: values every criterion accepts on top of its
        own list (currently [na, ?]). There is no default list for a
        criterion with no values. ``untestable`` is accepted only where a
        language's diagnostics file lists it.
      value_placeholders: allowed values that stand for an entry rather than
        a choice (``<free_text>``, ``<position_names>``,
        ``<co_exponent_sets>`` free entry: may be blank, kept as typed;
        ``<position_number>``). A criterion with one
        gets no dropdown (``coding/schemas.py``, ``dropdown_values``).

classifications.yaml
    Author classifications (Jeff, 2026-12-30): an author's grouping of a
    language's tabs beside the framework's domain types, never normative
    (``normative: false``), defined once so others can borrow it: name
    (``{author}_{name}``, the author a GitHub username in people.yaml),
    author, source, ordered categories with definitions, optional groups.
    A language assigns its tabs in its diagnostics file; each
    classification is one column of the span table. Read through
    ``planars/classifications.py`` (and so in Colab, from the package);
    the laminar groupings read its categories and groups. A source, logged
    with ``log-change``; check-codebook checks the author against
    people.yaml.

decisions.tsv
    The framework's decision log: one line per decision about a class,
    criterion, term, span rule or convention (date, issue, decided by,
    decision, scope), written by ``python -m coding record-decision``
    (``coding/decisions.py``), never by hand. A language's decisions are in
    its own log in planars-data, ``coded_data/{lang_id}/decisions.tsv``.
    Not used in Colab.

issue_labels.yaml
    The one definition of the project's GitHub issue labels (name, colour,
    short description, meaning, who files it, ``needs_decision``,
    ``for_annotator``). Read by ``coding/issues.py``,
    which refuses any label not listed; GitHub's labels and CLAUDE.md's
    Labels table are both rebuilt from it (see the file's header). Not used
    in Colab.

languages.yaml
    Source of truth for per-language metadata.  Glottolog fields
    (name, iso639_3, family, coordinates) are written and refreshed by
    ``python -m coding lookup-lang <glottocode>``.  Project metadata
    (source, author, annotator, annotation_status, examples, notes) is
    hand-edited by coordinators.  Valid annotation_status values: planned |
    in-progress | complete.  ``examples`` is how the language's examples are
    written, one of planar.yaml's ``example_styles`` (glossed, or unglossed
    for a language that is its own metalanguage, i.e. English); it decides
    which example columns its annotation tabs carry and how the chapters
    print its examples.  It has no copies to keep in step (the Colab
    notebooks read it from the installed package).  No email addresses
    here (this repo is public): the annotator's address lives in private
    planars-data, ``coded_data/people.yaml``, keyed by the ``annotator``
    name, and is read only through ``coding/people.py``.
    ``dataset_authors`` lists, in order, the authors of the language's
    released dataset (``coding/export_release.py``), each written as
    "given-names family-names" exactly as the repository's CITATION.cff
    has them, which supplies their ORCIDs and affiliations; a release of a
    language without it is refused.
    Key machine-readable entries:
      required_meta_fields: meta fields integrity-check warns about when blank
        (the list is in languages.yaml itself).

    Note: running ``lookup-lang`` uses PyYAML to rewrite this file, which
    strips YAML comments.  Keep essential documentation here rather than
    in the file header.

planar.yaml
    Source of truth for structural column definitions and element conventions:
    the planar file's columns, the keystone's name, each row shape's columns
    and key, the Status tab, the trailing columns appended to annotation
    tabs (``trailing_columns``, and per example style the ones a language's
    tabs leave out, ``example_styles``; to add one, edit it and run
    ``update-sheets --apply``), the locked tabs (``locked_tabs``) and the
    fixed sentences on Instructions tabs (``sheet_text``). Read in one
    place, ``planars/schema_values.py`` (locked tabs:
    ``coding/locked_tabs.py``; sheet text: ``coding.schemas.sheet_text``).

terms.yaml
    Source of truth for analytical terms (keystone, partial, complete,
    strict, loose), the chart label glossary and the retired terms (words
    the project no longer uses; ``tests/test_no_hidden_facts.py`` fails if
    one reappears). ``span_label_map`` is read by planars/reports.py.

diagnostics_{lang_id}.yaml  (per-language, lives in coded_data/{lang_id}/lang_setup/)
    Per-language source of truth for which analysis classes, constructions, and
    diagnostic criteria apply to a language: its one diagnostics file, read
    by every command (a TSV copy beside it was deleted 2026-10-27).  Format::

        language: stan1293
        classes:
          ciscategorial:
            constructions: [general]
            criteria:
              V-combines: [y, n]
              N-combines: [y, n]
            notes: "optional free-text notes"   # omit if not needed

    Rules:
      - ``constructions`` is a non-empty list of construction names.
      - ``general`` must be the only construction when used.
      - ``criteria`` is an ordered dict of criterion_name → allowed_values list.
        Every criterion lists its values; one without is an error.
      - ``construction_criteria`` (a dict of construction → criteria) replaces
        ``criteria`` when a class's constructions have different criteria;
        each tab then shows only its own.
      - ``rule_kinds`` (a dict of construction → kind) gives a construction of
        segmental or tonal one of the two kinds of phonological rule,
        ``trigger-target`` or ``environment-target``, instead of listing its
        criteria: the kind's path in ``diagnostic_classes.yaml`` makes the
        tab's columns (``trigger``/``environment`` and ``applies``), with
        their values from ``diagnostic_criteria.yaml``. A construction is in
        ``rule_kinds`` or ``construction_criteria``, never both; either
        overrides ``criteria`` for it. Expanded in one place,
        ``planars.schema_values.construction_criteria_of``.
      - Allowed values always include ``na`` and ``?`` implicitly; only list the
        domain-meaningful values (e.g. ``[y, n]`` or ``[y, n, both]``).
      - A criterion missing from the file means it doesn't apply to the
        language; present but blank on a sheet means not yet coded.
      - ``notes`` is an optional string (class-level).
      - ``contexts`` (optional, top level, beside ``classes``) declares the
        language's contexts once: each context's ``possible`` and
        ``obligatory`` positions, by planar position name (``possible: all``
        for every position). Format and spans: ``planars/contexts.py``.
      - ``classifications`` (optional, top level) assigns the language's tabs
        to the categories of author classifications defined in
        ``classifications.yaml``; every tab with spans must be assigned.
        Format: ``planars/classifications.py``.
    Workflow:
      - Coordinators edit this YAML directly, then log the edit with
        ``log-change --lang LANG_ID`` (coordinator guide, "Editing a source
        by hand"), which commits and pushes it with its change-log line in
        planars-data.
      - When the criterion columns change, ``sync-params --apply`` carries
        the change to existing sheets.
      - The diagnostics Sheet is a read-only copy of this file (the daily
        refresh rebuilds it); an annotator proposes a change on the
        language's proposal sheet, and ``accept-proposal`` writes it here.
        The file itself is also copied as it is to the language's Drive
        folder for the notebooks (sync-diagnostics-yaml).
    Validated by ``coding/validate_diagnostics.py:validate_diagnostics_yaml()``.
"""

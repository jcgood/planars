"""planars: span derivation for morphosyntactic and phonological domains.

Each analysis module (one per class in ``schemas/diagnostic_classes.yaml``)
exposes:

- ``derive_*()`` -- takes a filled TSV ``Path`` (or ``_data=`` already
  loaded, as Colab passes it) and returns a result dict. Result dicts use
  ``complete_positions`` / ``partial_positions`` and ``*_span`` keys, and
  each module with partial spans gives each position's *k of n*
  (``*position_counts``); ``reports._WEIGHTED_SPANS`` says which
  counts weigh which span.
- ``derive`` -- an alias for that function, which the snapshots, the
  generated notebooks and check-codebook call.
- ``format_result(result)`` -- the result as text.

``tests/test_smoke_modules.py`` fails on a module missing any of them. Path
resolution happens at the call site, never inside the library. Where a
module departs from this shape (``nonpermutability``, ``coreference``,
``biuniqueness_deviations``: pair rows or two tabs, and their own result
keys), its own docstring says how.

Shared pieces: ``io`` (loading a filled tab), ``spans`` (span arithmetic),
``positive_evidence`` (the reading segmental, tonal, tonosegmental,
intonational and metrical's positive-evidence path share, keystone-inherent or
keystone-agnostic by the class's keystone_relation), ``elements`` (reading a planar's Elements cell), ``position_cells`` (answers
that name positions, by number or name, and their renumbering), ``schema_values`` (values the
schemas own), ``contracts`` (DataFrame checks), ``reports`` (collecting spans
and completeness for every language), ``charts`` and ``html_report``
(rendering), ``contexts`` (a language's contexts and the spans each gives),
``span_keys`` (what a span key says), ``classifications`` (author
classifications of a language's tabs), ``languages`` (language metadata and
display names), ``layout`` (how a language's folder in planars-data is laid
out), ``from_sheets`` (reading a language's annotation from its Sheets),
``drive_labels`` (the labels written on Drive files and tabs) and
``google_retry`` (retrying a Google call told to try again later).
"""

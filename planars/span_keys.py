"""What a span key says, read by a strict grammar: the result columns
``Extent``, ``Gaps`` and ``Positions`` (Jeff, 2026-12-30).

Minimal/maximal is one intent across classes (schemas/terms.yaml "minimal
and maximal span"), and strict/loose and complete/partial are the toolkit's
two other distinctions; each class's procedure for finding them is its
span_rule. So that every distinction can be recovered from the results, not
only from prose, each span row carries them as columns, parsed here from
its ``Span_Key`` (the derive function's result key). Nothing new is
declared: the words are the keys' own.

The grammar. A key is ``{words}_span``, or ``{words}_span_piece{N}`` for a
piece of a keystone-agnostic strict span (terms.yaml
``strict_piece_suffix``). Its words, split on ``_``, are read left to
right; each must be one of:

- an extent word, ``minimal`` or ``maximal`` (column ``Extent``);
- a gaps word, ``strict`` or ``loose`` (``Gaps``): how the span treats a
  gap;
- a positions word, ``complete`` or ``partial`` (``Positions``): read
  from positions where every element counts, or at least one;
- a qualifier, which names something else about the span and has no
  column of its own: ``context`` (a context span; its context is the
  row's ``Context``), ``flexible`` (nonpermutability), ``no_free`` and
  ``single_free`` (noninterruption), ``binder`` and ``bindee``
  (coreference), ``deviation`` (biuniqueness deviations), and
  subspanrepetition's categories, read from terms.yaml
  (``span_label_map.subspanrepetition.categories``).

A word in none of these, a dimension named twice, or a key not ending in
``_span`` (or a piece suffix after a strict span) is an error, never a
blank: a new key has to be placed here first. A dimension a key does not
name is blank (""). tests/test_span_keys.py parses every key the modules
emit.
"""
from __future__ import annotations

import re
from importlib.resources import files as _res_files
from typing import Dict

import yaml

_LABEL_MAP = (yaml.safe_load(_res_files("schemas").joinpath("terms.yaml").read_text(encoding="utf-8"))
              or {})["span_label_map"]
_SUBSPAN_CATS = _LABEL_MAP["subspanrepetition"]["categories"]
_PIECE_SUFFIX = str(_LABEL_MAP["strict_piece_suffix"])

DIMENSIONS = {
    "Extent":    ("minimal", "maximal"),
    "Gaps":      ("strict", "loose"),
    "Positions": ("complete", "partial"),
}
# Qualifiers of more than one word come first, so they are matched whole.
QUALIFIERS = tuple(sorted({"context", "flexible", "no_free", "single_free",
                           "binder", "bindee", "deviation", *_SUBSPAN_CATS},
                          key=lambda q: -q.count("_")))
COLUMNS = tuple(DIMENSIONS)

_PIECE = re.compile(rf"^(.*_span)_{re.escape(_PIECE_SUFFIX)}(\d+)$")
_WORD_OF = {w: dim for dim, words in DIMENSIONS.items() for w in words}


def parse_span_key(key: str) -> Dict[str, str]:
    """``{"Extent": ..., "Gaps": ..., "Positions": ...}`` for one span key,
    "" for a dimension it does not name. Raises ValueError on anything the
    grammar (module docstring) cannot place."""
    body, piece = key, None
    m = _PIECE.match(key)
    if m:
        body, piece = m.group(1), m.group(2)
    if not body.endswith("_span"):
        raise ValueError(f"span key {key!r}: does not end in _span")
    rest = body[: -len("_span")]
    out = {col: "" for col in COLUMNS}
    while rest:
        for q in QUALIFIERS:
            if rest == q or rest.startswith(q + "_"):
                rest = rest[len(q) + 1:]
                break
        else:
            word, _, rest = rest.partition("_")
            dim = _WORD_OF.get(word)
            if dim is None:
                raise ValueError(f"span key {key!r}: unknown word {word!r}; place it in "
                                 "planars/span_keys.py's grammar first")
            if out[dim]:
                raise ValueError(f"span key {key!r}: names its {dim} twice")
            out[dim] = word
    if piece is not None and out["Gaps"] != "strict":
        raise ValueError(f"span key {key!r}: only a strict span comes in pieces")
    return out

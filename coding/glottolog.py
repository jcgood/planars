"""Glottolog lookup and caching utilities.

Fetches language metadata from the Glottolog REST API and caches it locally
at glottolog_cache.json in the repo root (gitignored).

Usage — command line:
    python -m coding lookup-lang arao1248           # fetch + display + cache
    python -m coding lookup-lang --refresh arao1248 # force re-fetch
    python -m coding lookup-lang --all              # list all cached languages

Usage — programmatic:
    from coding.glottolog import get_metadata
    meta = get_metadata("arao1248")   # returns cached entry; fetches if needed
    print(meta["name"])               # "Araona"

A fetch also writes (or refreshes) that language's Glottolog entry in
schemas/languages.yaml, the committed copy; the cache file is gitignored and
absent in CI. Other modules use ``is_valid_format()`` (Glottocode pattern;
synthetic ``synth...`` test IDs, ``is_synthetic()``, count as valid) and
``cached_entry()`` (the cached entry or None, never a fetch).

Cached fields per Glottocode:
    id             Glottocode (e.g., "arao1248")
    name           Human-readable name (e.g., "Araona")
    level          "language", "dialect", or "family"
    iso639_3       ISO 639-3 code if available (e.g., "aro")
    latitude       Decimal latitude or null
    longitude      Decimal longitude or null
    classification List of {name, id} dicts from top family to immediate parent
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "glottolog_cache.json"
# Not loaded via coding.schemas cached loader: this module *writes* to
# languages.yaml, so it must always read the current on-disk state.
_LANGUAGES_YAML = ROOT / "schemas" / "languages.yaml"
_API_URL = "https://glottolog.org/resource/languoid/id/{glottocode}.json"

# Glottocodes: exactly 4 lowercase ASCII letters followed by 4 digits.
_GLOTTOCODE_RE = re.compile(r"^[a-z]{4}\d{4}$")


# ---------------------------------------------------------------------------
# Cache I/O
# ---------------------------------------------------------------------------

def _load_cache() -> dict:
    if CACHE_PATH.exists():
        with open(CACHE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_cache(cache: dict) -> None:
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _update_languages_yaml(glottocode: str, meta: dict) -> None:
    """Write/refresh the entry for glottocode in schemas/languages.yaml.

    Always updates the glottolog block (name, iso639_3, family, coordinates).
    Scaffolds a meta block only if one does not already exist: ``language``
    is Glottolog's name, ``glottocode`` is set, ``annotation_status`` is
    "planned", and the rest (source, author, annotator, examples, notes) are
    blank. Hand-edited coordinator fields are therefore never overwritten.

    The file is edited in place with ruamel.yaml's round-trip mode, so its
    header comments, key order and quoting stay as they were and only the one
    entry changes. A new language is inserted in Glottocode order among the
    other languages; the non-language keys (``required_meta_fields``) keep
    their place. (Until 2026-12-29 this rewrote the whole file with PyYAML,
    which stripped the comments and re-sorted every entry.)

    languages.yaml is a source (coding/source_log.py), so a rewrite that
    changes it is logged in schemas/changes.tsv (an ``add`` for a new
    language, a ``change`` otherwise; layer ``shape``: the entry decides the
    sheets' example columns) and staged with the log.
    """
    import io

    from ruamel.yaml import YAML
    from ruamel.yaml.comments import CommentedMap

    from ruamel.yaml.scalarstring import DoubleQuotedScalarString

    rt = YAML()  # round-trip: keeps comments, order and quoting
    rt.preserve_quotes = True
    rt.indent(mapping=2, sequence=4, offset=2)
    blank = DoubleQuotedScalarString("")  # the file writes empty values as ""

    old = None
    if _LANGUAGES_YAML.exists():
        with open(_LANGUAGES_YAML, encoding="utf-8", newline="") as f:
            old = f.read()
    data = (rt.load(old) if old else None) or CommentedMap()
    new_language = glottocode not in data

    glottolog_block = CommentedMap([
        ("name",      meta["name"]),
        ("iso639_3",  meta["iso639_3"]),
        ("family",    meta["classification"][0]["name"] if meta["classification"] else None),
        ("latitude",  meta["latitude"]),
        ("longitude", meta["longitude"]),
    ])

    if new_language:
        entry = CommentedMap()
        # Insert before the first language whose Glottocode sorts after this
        # one; a key that is not a Glottocode (required_meta_fields) is
        # skipped over, never used as a landmark.
        keys = list(data.keys())
        later = [i for i, k in enumerate(keys) if is_valid_format(str(k)) and str(k) > glottocode]
        data.insert(later[0] if later else len(keys), glottocode, entry)
    else:
        entry = data[glottocode]

    if "glottolog" in entry:
        for key, value in glottolog_block.items():
            entry["glottolog"][key] = value
    else:
        entry.insert(0, "glottolog", glottolog_block)

    if "meta" not in entry:
        entry["meta"] = CommentedMap([
            ("language",          meta["name"]),
            ("glottocode",        glottocode),
            ("source",            blank),
            ("author",            blank),
            ("annotator",         blank),
            ("annotation_status", "planned"),
            # glossed or unglossed (schemas/planar.yaml example_styles), set
            # by the coordinator; the language's sheets can't be made until it is.
            ("examples",          blank),
            ("notes",             blank),
        ])

    buf = io.StringIO()
    rt.dump(data, buf)
    # One blank line before every top-level key that follows an entry, as the
    # file is laid out (ruamel carries no blank line over to a new entry). A
    # key right under a comment keeps the comment attached.
    lines: list = []
    for line in buf.getvalue().splitlines(keepends=True):
        if (re.match(r"[A-Za-z0-9_]+:", line) and lines
                and lines[-1].strip() and not lines[-1].startswith("#")):
            lines.append("\n")
        lines.append(line)
    text = "".join(lines)
    if text == old:
        return
    with open(_LANGUAGES_YAML, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    from . import source_log
    source_log.log_tool_edit(
        source_log.Source(source_log.SCHEMAS, _LANGUAGES_YAML.name, _LANGUAGES_YAML), old,
        by="lookup-lang", why=f"Glottolog entry for {glottocode}",
        changes=[("add" if new_language else "change", "shape")])


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

# Synthetic test language IDs (``synth...``): stated in planars.languages,
# re-exported here for the commands that already ask this module.
from planars.languages import SYNTHETIC_PREFIX, is_synthetic  # noqa: E402,F401


def is_valid_format(glottocode: str) -> bool:
    """Return True if glottocode matches the 4-letter + 4-digit Glottocode format.

    Synthetic test language IDs (is_synthetic) are considered valid even though
    they don't match the standard Glottocode pattern.
    """
    if is_synthetic(glottocode):
        return True
    return bool(_GLOTTOCODE_RE.match(glottocode))


def get_metadata(glottocode: str, *, refresh: bool = False) -> dict:
    """Return Glottolog metadata for glottocode, fetching from the API if needed.

    On first call (or with refresh=True) makes an HTTP request to the Glottolog
    REST API and writes the result to glottolog_cache.json. Subsequent calls for
    the same Glottocode are served from cache with no network access.

    Raises
    ------
    ValueError   if glottocode does not match the expected format.
    RuntimeError if the API request fails (404 = Glottocode not found).
    """
    if not is_valid_format(glottocode):
        raise ValueError(
            f"'{glottocode}' is not a valid Glottocode format "
            f"(expected 4 lowercase letters + 4 digits, e.g. 'arao1248')"
        )

    cache = _load_cache()
    if not refresh and glottocode in cache:
        return cache[glottocode]

    url = _API_URL.format(glottocode=glottocode)
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError(
                f"Glottocode '{glottocode}' was not found in Glottolog. "
                f"Check that it is a valid, current Glottocode."
            ) from e
        raise RuntimeError(
            f"Glottolog API returned HTTP {e.code} for '{glottocode}'"
        ) from e
    except Exception as e:
        raise RuntimeError(
            f"Failed to fetch Glottolog data for '{glottocode}': {e}"
        ) from e

    meta = {
        "id":             data["id"],
        "name":           data["name"],
        "level":          data["level"],
        "iso639_3":       data.get("iso639-3") or data.get("hid") or None,
        "latitude":       data.get("latitude"),
        "longitude":      data.get("longitude"),
        "classification": data.get("classification", []),
    }

    cache[glottocode] = meta
    _save_cache(cache)
    _update_languages_yaml(glottocode, meta)
    return meta


def cached_entry(glottocode: str) -> Optional[dict]:
    """Return the cached metadata for glottocode, or None if not cached."""
    return _load_cache().get(glottocode)


# ---------------------------------------------------------------------------
# CLI (lookup-lang command)
# ---------------------------------------------------------------------------

def _print_meta(meta: dict) -> None:
    family = meta["classification"][0]["name"] if meta["classification"] else "—"
    iso    = meta["iso639_3"] or "—"
    lat    = f"{meta['latitude']:.4f}" if meta["latitude"] is not None else "—"
    lon    = f"{meta['longitude']:.4f}" if meta["longitude"] is not None else "—"
    print(f"  Glottocode : {meta['id']}")
    print(f"  Name       : {meta['name']}")
    print(f"  Level      : {meta['level']}")
    print(f"  ISO 639-3  : {iso}")
    print(f"  Family     : {family}")
    print(f"  Coordinates: {lat}, {lon}")
    if meta["classification"]:
        path = " > ".join(c["name"] for c in meta["classification"])
        print(f"  Class. path: {path}")


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for `python -m coding lookup-lang`."""
    ap = argparse.ArgumentParser(
        description="Fetch and cache Glottolog metadata for a language ID."
    )
    ap.add_argument(
        "glottocode", nargs="?",
        help="Glottocode to look up, e.g. arao1248",
    )
    ap.add_argument(
        "--refresh", action="store_true",
        help="force re-fetch from Glottolog instead of using the cache",
    )
    ap.add_argument(
        "--all", action="store_true", dest="all_cached",
        help="list every cached language",
    )
    return ap


def main(args: argparse.Namespace | None = None) -> None:
    """Entry point for `python -m coding lookup-lang`."""
    if args is None:
        args = build_parser().parse_args()

    # --all (or no arguments at all): list every cached entry.
    if args.all_cached or (not args.glottocode and not args.refresh):
        cache = _load_cache()
        if not cache:
            print("No languages cached yet. Run: python -m coding lookup-lang <glottocode>")
            return
        print(f"{len(cache)} cached language(s):\n")
        for code, meta in sorted(cache.items()):
            family = meta["classification"][0]["name"] if meta["classification"] else "—"
            print(f"  {code}  {meta['name']}  ({meta['level']}, {family})")
        return

    if not args.glottocode:
        print("Usage: python -m coding lookup-lang [--refresh] <glottocode>")
        print("       python -m coding lookup-lang --all")
        sys.exit(1)

    glottocode = args.glottocode
    refresh = args.refresh

    was_cached = not refresh and cached_entry(glottocode) is not None
    try:
        meta = get_metadata(glottocode, refresh=refresh)
    except (ValueError, RuntimeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    action = "Cached" if was_cached else "Fetched"
    print(f"{action}: {glottocode}\n")
    _print_meta(meta)


if __name__ == "__main__":
    main()

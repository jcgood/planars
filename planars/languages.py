"""Language metadata helpers for planars.

Reads from schemas/languages.yaml, which ships with the package so this
module works both locally and in Colab after pip install.

Typical usage
-------------
    from planars.languages import get_display_name
    title = get_display_name("arao1248")  # "Araona [arao1248]"
"""
from __future__ import annotations

from importlib.resources import files
from typing import Optional

import yaml

_cache: Optional[dict] = None

# Language IDs with this prefix are synthetic test languages (CLAUDE.md): exempt
# from the Glottocode format and Glottolog verification, and with no
# languages.yaml entry. The one statement of the prefix; ask is_synthetic()
# rather than testing it (hidden-facts R-2).
SYNTHETIC_PREFIX = "synth"


def is_synthetic(lang_id: str) -> bool:
    """True for a synthetic test language's ID (not a real Glottocode)."""
    return lang_id.startswith(SYNTHETIC_PREFIX)


def load_languages() -> dict:
    """Return the full languages.yaml as a dict, cached after first read."""
    global _cache
    if _cache is None:
        try:
            text = files("schemas").joinpath("languages.yaml").read_text(encoding="utf-8")
            _cache = yaml.safe_load(text) or {}
        except Exception:
            _cache = {}
    return _cache


def get_entry(glottocode: str) -> Optional[dict]:
    """Return the full languages.yaml entry for glottocode, or None."""
    return load_languages().get(glottocode)


def name_of_entry(entry: Optional[dict]) -> Optional[str]:
    """The name a languages.yaml entry is shown by: its ``meta.language``,
    the name the author uses (Chichewa for Glottolog's Nyanja, nyan1308), or
    else Glottolog's name; None for no entry or no name. lookup-lang fills
    ``meta.language`` with Glottolog's name, so the two differ only when
    someone changes it (Jeff, 2026-12-30). The one statement of this rule:
    every name a person reads goes through here (get_display_name, and the
    callers that read languages.yaml fresh)."""
    if not entry:
        return None
    return (entry.get("meta") or {}).get("language") or (entry.get("glottolog") or {}).get("name") or None


def display_name_of_entry(glottocode: str, entry: Optional[dict]) -> str:
    """'Name [glottocode]' for a languages.yaml entry already read, or the
    bare glottocode when it has no name (name_of_entry)."""
    name = name_of_entry(entry)
    return f"{name} [{glottocode}]" if name else glottocode


def language_name(glottocode: str) -> Optional[str]:
    """The language's name as shown (name_of_entry), or None."""
    return name_of_entry(get_entry(glottocode))


def get_display_name(glottocode: str) -> str:
    """Return 'Name [glottocode]' (the name from name_of_entry), or the bare
    glottocode if languages.yaml has no name for it."""
    return display_name_of_entry(glottocode, get_entry(glottocode))

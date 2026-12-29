"""How a planar's Elements cell is read, for both planars/ and coding/.

``split_elements`` splits the cell on commas, ignoring commas inside braces;
``wrap_element`` brackets an element with a leading or trailing hyphen
(``-s`` -> ``[-s]``) so spreadsheets don't read it as a formula.

An element may end in a tag, the morpheme's conventional gloss: the same
form is then two elements, ``ku-[17.SM]`` and ``ku-[2SG.OM]``, where an
untagged form in two positions is one element that occurs in both (English
*not*). ``element_form`` and ``element_tag`` split a tagged element;
``wrap_element`` brackets the form and keeps the tag (``ku-[2SG.OM]`` ->
``[ku-][2SG.OM]``). The convention is planar.yaml's ``element_tags`` (Jeff,
2026-12-29, for Chichewa's subject, object and tense markers).
``coding.make_forms`` re-exports ``wrap_element`` (it uses
``split_elements`` privately, as ``_split_elements``).

Until 2026-10-16 the brace-aware split was written out in four files and the
bracket rule in five (found closing hidden-facts D2b/M0); a change to either
convention had to be made everywhere at once or the sheets and the analyses
would name elements differently.
"""
from __future__ import annotations

import re
from typing import List, Optional

# A final [TAG] after a non-empty form. "[-s]" (a bracketed form, no tag)
# does not match: its form would be empty.
_TAG_RE = re.compile(r"^(.+?)\[([^\[\]]+)\]$")


def split_elements(raw: str) -> List[str]:
    """Split a comma-separated Elements cell, ignoring commas inside braces,
    stripping each element and dropping empty ones.

    E.g. 'QWORDS, NP{S,A,P}' -> ['QWORDS', 'NP{S,A,P}']
    """
    parts: List[str] = []
    current: List[str] = []
    depth = 0
    for ch in raw or "":
        if ch == "{":
            depth += 1
            current.append(ch)
        elif ch == "}":
            depth -= 1
            current.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
    if current:
        parts.append("".join(current).strip())
    return [p for p in parts if p]


def element_tag(element: str) -> Optional[str]:
    """The element's tag (``ku-[2SG.OM]`` -> ``2SG.OM``), or None if it has none."""
    match = _TAG_RE.match(str(element).strip())
    return match.group(2).strip() if match else None


def element_form(element: str) -> str:
    """The element without its tag (``ku-[2SG.OM]`` -> ``ku-``)."""
    element = str(element).strip()
    match = _TAG_RE.match(element)
    return match.group(1).strip() if match else element


def wrap_element(element: str) -> str:
    """An element as every sheet shows it: stripped, and its form bracketed
    if it starts or ends with a hyphen (planar.yaml's Element convention;
    Sheets would otherwise read '-ing' as a formula), with any tag after
    it (``ku-[2SG.OM]`` -> ``[ku-][2SG.OM]``). Wrapping twice changes nothing."""
    element = str(element).strip()
    tag = element_tag(element)
    form = element_form(element)
    if form.startswith("-") or form.endswith("-"):
        form = f"[{form}]"
    return f"{form}[{tag}]" if tag else form

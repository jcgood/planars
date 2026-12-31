#!/usr/bin/env python3
"""Validation for planar structure TSVs (planar_*.tsv).

Called by generate-sheets, validate-coding, integrity-check and
accept-proposal to flag structural issues before sheets are created,
revalidated or a proposed planar is accepted.
"""
from __future__ import annotations

import re
from typing import Dict, List

from .validate import ValidationIssue
from .make_forms import classify_element
from planars.elements import element_form, morpheme_label, split_elements as _tokenize_elements
from planars.schema_values import (CLASS_TYPES, KEYSTONE_NAME, PLANAR_REQUIRED_COLUMNS,
                                   POSITION_TYPES, is_keystone)

# ---------------------------------------------------------------------------
# Constants (schemas/planar.yaml planar_columns)
# ---------------------------------------------------------------------------

_VALID_POSITION_TYPES = set(POSITION_TYPES)
_VALID_CLASS_TYPES    = set(CLASS_TYPES)
_KEYSTONE_NAME        = KEYSTONE_NAME

_BRACE_SUFFIX_RE = re.compile(r'\{[^}]*\}$')


def _is_all_caps_token(token: str) -> bool:
    """Unicode-aware ALL CAPS check (str.isupper(), not an ASCII [A-Z] test) —
    a brace-enclosed role suffix (e.g. the "{S,A}" in "NP{S,A}") is stripped
    first, and so is a morpheme label (ku-[PROG]). Must not assume Latin script: future
    formatives may be non-ASCII.
    """
    stripped = _BRACE_SUFFIX_RE.sub("", element_form(token))
    return bool(stripped) and stripped.isupper()


def _label_issues(df) -> List[ValidationIssue]:
    """Errors in morpheme labels (planar.yaml's morpheme_labels)."""
    issues: List[ValidationIssue] = []
    labelled: Dict[str, List[str]] = {}    # form -> positions where it is labelled
    unlabelled: Dict[str, List[str]] = {}  # form -> positions where it is not
    for i, row in df.iterrows():
        pos_name = str(row.get("Position_Name", "")).strip()
        for t in _tokenize_elements(str(row.get("Elements", "")).strip()):
            form = element_form(t)
            if "[" in form or "]" in form:
                issues.append(ValidationIssue(
                    "error", f"row {i + 2} '{pos_name}'",
                    f"Element '{t}' has square brackets that are not one morpheme label at "
                    f"its end (write a label as ku-[PROG]; see morpheme_labels in "
                    f"schemas/planar.yaml)"
                ))
                continue
            (labelled if morpheme_label(t) else unlabelled).setdefault(form, []).append(pos_name)
    for form in sorted(set(labelled) & set(unlabelled)):
        issues.append(ValidationIssue(
            "error", "planar structure",
            f"'{form}' has a morpheme label at {labelled[form]} but not at "
            f"{unlabelled[form]}: label it there too (the same label if it is the same "
            f"morpheme, another if not)"
        ))
    return issues


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_planar_df(df) -> List[ValidationIssue]:
    """Validate a planar structure DataFrame loaded from planar_*.tsv.

    Checks:
    - Position values are sequential integers 1..N
    - Position_Name values are unique
    - Exactly one v:verbstem (keystone) row exists
    - Position_Type is one of planar.yaml's values (Zone, Slot) for every row
    - Class_Type is one of planar.yaml's values (open, list, mixed) for every row
    - Morpheme labels (planar.yaml's morpheme_labels; ku-[PROG]): square
      brackets only as one final label, and a form labelled in one position
      is labelled in every position it appears in, so no unlabelled copy is
      left to read as the same element
    - Element convention consistency:
        list  → warn if ALL elements are ALL CAPS (probably should be open)
        open  → warn if ANY element is not ALL CAPS; distinguish between
                simple casing errors and collapses with existing labels
        mixed → no ALL-CAPS convention enforced (a genuine open category and
                an exhaustively-enumerated closed lexical set are both valid
                in the same row; see issue #270)
    """
    issues: List[ValidationIssue] = []

    missing = set(PLANAR_REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        issues.append(ValidationIssue(
            "error", "planar structure",
            f"Missing columns: {sorted(missing)}"
        ))
        return issues

    # Sequential position numbers
    try:
        pos_nums = [int(p) for p in df["Position"]]
    except (ValueError, TypeError):
        issues.append(ValidationIssue(
            "error", "Position",
            "Non-integer value(s) in Position column"
        ))
        pos_nums = []

    if pos_nums and pos_nums != list(range(1, len(pos_nums) + 1)):
        issues.append(ValidationIssue(
            "error", "Position",
            f"Position numbers are not sequential integers 1..{len(pos_nums)}: {pos_nums}"
        ))

    # Unique Position_Name
    seen: Dict[str, int] = {}
    for i, name in enumerate(df["Position_Name"]):
        name = str(name).strip()
        if name in seen:
            issues.append(ValidationIssue(
                "error", f"row {i + 2}",
                f"Duplicate Position_Name '{name}' (first at row {seen[name] + 2})"
            ))
        else:
            seen[name] = i

    # Exactly one v:verbstem
    keystone_rows = [
        i for i, n in enumerate(df["Position_Name"])
        if is_keystone(n)
    ]
    if len(keystone_rows) == 0:
        issues.append(ValidationIssue(
            "error", "planar structure",
            f"No keystone row found (Position_Name == '{_KEYSTONE_NAME}')"
        ))
    elif len(keystone_rows) > 1:
        bad_pos = [df["Position"].iloc[i] for i in keystone_rows]
        issues.append(ValidationIssue(
            "error", "planar structure",
            f"Multiple keystone rows at positions: {bad_pos}"
        ))

    issues.extend(_label_issues(df))

    # Pre-compute: ALL CAPS labels and where they appear (for collapse detection).
    caps_positions: Dict[str, List[str]] = {}  # ALL-CAPS label → [pos_names]
    for _, row in df.iterrows():
        pn = str(row.get("Position_Name", "")).strip()
        if is_keystone(pn):
            continue
        for t in _tokenize_elements(str(row.get("Elements", "")).strip()):
            if _is_all_caps_token(t):
                caps_positions.setdefault(t, []).append(pn)

    for i, row in df.iterrows():
        pos_name = str(row.get("Position_Name", "")).strip()
        keystone_row = is_keystone(pos_name)

        # Position_Type
        pt = str(row.get("Position_Type", "")).strip()
        if pt not in _VALID_POSITION_TYPES:
            issues.append(ValidationIssue(
                "error", f"row {i + 2} '{pos_name}'",
                f"Position_Type '{pt}' must be one of {sorted(_VALID_POSITION_TYPES)}"
            ))

        # Class_Type + element conventions
        ct = str(row.get("Class_Type", "")).strip().lower()
        elements_str = str(row.get("Elements", "")).strip()

        if keystone_row:
            continue  # KEYSTONE element is a special reserved value

        if ct not in _VALID_CLASS_TYPES:
            issues.append(ValidationIssue(
                "error", f"row {i + 2} '{pos_name}'",
                f"Class_Type '{ct}' must be one of {sorted(_VALID_CLASS_TYPES)}"
            ))
            continue

        tokens = _tokenize_elements(elements_str)
        if not tokens:
            continue

        # Element type classification: an ALL CAPS token with no registered
        # element_type is a real gap, not something to default silently —
        # see schemas/planar.yaml's element_type_conventions.
        for t in tokens:
            if classify_element(t) == "unknown":
                issues.append(ValidationIssue(
                    "error", f"row {i + 2} '{pos_name}'",
                    f"Element '{t}' looks like an ALL CAPS category label but has no "
                    f"element_type registered in schemas/planar.yaml's standard_labels — "
                    f"add it there (or, if it's an ordinary capitalized formative, add it "
                    f"to formative_capitalization_exceptions) before using it"
                ))

        if ct == "list":
            caps = [t for t in tokens if _is_all_caps_token(t)]
            if caps and len(caps) == len(tokens):
                issues.append(ValidationIssue(
                    "warning", f"row {i + 2} '{pos_name}'",
                    f"Type 'list' but all elements are ALL CAPS {caps} — "
                    f"consider type 'open' if these are category labels"
                ))
        elif ct == "open":
            not_caps = [t for t in tokens if not _is_all_caps_token(t)]
            for t in not_caps:
                normalized = t.upper()
                other_pos = [p for p in caps_positions.get(normalized, []) if p != pos_name]
                if other_pos:
                    issues.append(ValidationIssue(
                        "warning", f"row {i + 2} '{pos_name}'",
                        f"Type 'open' element '{t}' is not ALL CAPS — correcting to "
                        f"'{normalized}' would collapse it with the same label at: {other_pos}"
                    ))
                else:
                    issues.append(ValidationIssue(
                        "warning", f"row {i + 2} '{pos_name}'",
                        f"Type 'open' element '{t}' is not ALL CAPS — "
                        f"open positions should use ALL CAPS labels (e.g. '{normalized}')"
                    ))
        elif ct == "mixed":
            # A genuine open category (ALL CAPS) and an exhaustively-enumerated
            # closed lexical set (lowercase) are both legitimate alternatives in
            # the same row -- unlike 'open', where lowercase items are only
            # allowed as shorthand for a partial, unlisted sample. No ALL-CAPS
            # convention applies to either form here. See issue #270.
            pass

    return issues

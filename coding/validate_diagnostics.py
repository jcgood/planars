#!/usr/bin/env python3
"""Validation for diagnostics_{lang_id}.yaml, the one diagnostics file.

`validate_diagnostics_yaml` is called by sync-diagnostics-yaml, generate-sheets,
validate-coding, integrity-check and the commands that edit the YAML
(sync-params, rename-construction, accept-proposal), to flag issues before
sheets are created or revalidated. (Until 2026-10-27 a second validator,
``validate_diagnostics_df``, checked the TSV copy; the copy was deleted.)

Checks:
  - Structural      — 'language' matches lang_id, 'classes' is a mapping,
                      no top-level key outside TOP_LEVEL_KEYS
  - Criterion values — every criterion lists a non-empty list of values
  - Criterion names — base criterion names are defined in diagnostic_criteria.yaml
  - Class names     — class corresponds to a planars/ analysis module
  - Constructions   — 'general' must be alone (unless the class defines its
                      constructions in the schema); no duplicates within a class
  - keystone_active — if present, must be bool or a
                      {construction: bool} dict
  - contexts        — if present, each context's possible and obligatory
                      positions name positions of the language's planar
                      (planars/contexts.py, which says what else must hold)
  - classifications — if present, each assigns every tab with spans to a
                      category of a classification in
                      schemas/classifications.yaml (planars/classifications.py)
  - Glottocode     — lang_id matches Glottocode format; advisory if not
                      verified (in the local cache or schemas/languages.yaml)
  - Schema conform  — every criterion is in the allowed set for its class
                      (required_criteria ∪ optional_criteria in
                      diagnostic_classes.yaml)
  - Required classes — every class with collection_required: "y" in
                      diagnostic_classes_status.yaml must be present. Reported
                      as an error but with blocking=False: a class simply not
                      drafted yet is no reason to withhold the rest of a
                      valid file. Callers that gate a write on errors
                      (sync-diagnostics-yaml, the YAML-editing commands) gate
                      on ``.blocking``, not on ``level`` alone.
"""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Dict, List, Set

from .validate import ValidationIssue
from .glottolog import (is_valid_format as _is_valid_glottocode, cached_entry as _cached_glottocode,
                        is_synthetic as _is_synthetic)

ROOT = Path(__file__).resolve().parent.parent
CODED_DATA = ROOT / "coded_data"   # for the planar that contexts are checked against

# Every top-level key the file may hold (schemas/__init__.py describes each);
# anything else, e.g. a misspelled block, is an error, never ignored.
TOP_LEVEL_KEYS = ("language", "classes", "contexts", "classifications")
_LANGUAGES_YAML = ROOT / "schemas" / "languages.yaml"


def _is_glottolog_verified(lang_id: str) -> bool:
    """Return True if lang_id has Glottolog metadata in the local cache OR in languages.yaml.

    The local cache (glottolog_cache.json) is gitignored and absent in CI, so checking
    only the cache produces a spurious advisory on every CI run for fully-onboarded
    languages. languages.yaml is the committed source of truth for Glottolog metadata
    and is always present — if a language has a non-empty 'glottolog.name' there, it
    has been verified and the advisory should not fire.
    """
    if _cached_glottocode(lang_id) is not None:
        return True
    if _LANGUAGES_YAML.exists():
        import yaml as _yaml
        data = _yaml.safe_load(_LANGUAGES_YAML.read_text(encoding="utf-8")) or {}
        entry = data.get(lang_id, {})
        if isinstance(entry, dict) and entry.get("glottolog", {}).get("name"):
            return True
    return False


def _glottocode_issues(lang_id: str, location: str) -> List[ValidationIssue]:
    """The Glottocode format warning or the Glottolog-verification advisory,
    for the diagnostics YAML. Synthetic test languages are exempt."""
    if _is_synthetic(lang_id):
        return []
    if not _is_valid_glottocode(lang_id):
        return [ValidationIssue(
            "warning", location,
            f"Language ID '{lang_id}' does not match Glottocode format "
            f"(expected 4 lowercase letters + 4 digits, e.g. 'arao1248')")]
    if not _is_glottolog_verified(lang_id):
        return [ValidationIssue(
            "warning", location,
            f"Language ID '{lang_id}' has not been verified against Glottolog. "
            f"Run: python -m coding lookup-lang {lang_id}")]
    return []


from .schemas import load_diagnostic_classes, load_diagnostic_criteria  # noqa: E402
from planars.schema_values import RULE_KINDS_KEY, construction_criteria_of  # noqa: E402

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _known_analysis_classes() -> Set[str]:
    """Return the set of valid class names by inspecting planars/ modules.

    A module that fails to import raises: until 2026-10-17 it was skipped
    silently, so a broken analysis module showed up only as a misleading
    "has no corresponding module" warning.
    """
    classes = set()
    planars_dir = ROOT / "planars"
    for path in planars_dir.glob("*.py"):
        if path.stem.startswith("_"):
            continue
        mod = importlib.import_module(f"planars.{path.stem}")
        if hasattr(mod, "derive"):
            classes.add(path.stem)
    # A class collected before its module exists declares so in
    # diagnostic_classes_status.yaml (module_pending: "#issue"); check-codebook
    # errors if the declaration outlives the module's arrival.
    classes.update(module_pending_classes())
    return classes


def module_pending_classes() -> Set[str]:
    """Classes declared `module_pending` in diagnostic_classes_status.yaml."""
    return {cls["name"] for cls in load_diagnostic_classes().get("classes", [])
            if cls.get("name") and cls.get("module_pending")}


def _schema_defined_constructions() -> Dict[str, Set[str]]:
    """Return {class_name: set_of_construction_names} for classes with schema-defined constructions.

    Only includes classes where diagnostic_classes.yaml defines a structured constructions
    block (list of dicts). These classes control their own construction set at the schema
    level (e.g. nonpermutability's two-stage workflow), so per-language YAMLs may list
    multiple constructions without triggering the 'general must be alone' rule.
    """
    data = load_diagnostic_classes()
    result: Dict[str, Set[str]] = {}
    for cls in data.get("classes", []):
        name = cls.get("name", "")
        if not name:
            continue
        constructions = cls.get("constructions")
        if isinstance(constructions, list) and constructions and isinstance(constructions[0], dict):
            result[name] = {c.get("name", "") for c in constructions if isinstance(c, dict)}
    return result


def _diagnostic_class_allowed_criteria() -> Dict[str, Set[str]]:
    """Return {class_name: set_of_allowed_param_names} from diagnostic_classes.yaml.

    Allowed = required_criteria ∪ optional_criteria.
    Returns an empty dict if the schema file is missing.
    """
    data = load_diagnostic_classes()
    result: Dict[str, Set[str]] = {}
    for cls in data.get("classes", []):
        name = cls.get("name", "")
        if not name:
            continue
        allowed: Set[str] = set(cls.get("required_criteria", []))
        allowed.update(cls.get("optional_criteria", []))
        result[name] = allowed
    return result


def _required_collection_classes() -> Set[str]:
    """Return class names where collection_required: "y" in diagnostic_classes_status.yaml.

    Classes with collection_required: "n" or "[NEEDS COORDINATOR INPUT]" are excluded.
    Returns an empty set if the schema file is missing or no classes are marked "y".
    """
    data = load_diagnostic_classes()
    return {
        cls["name"]
        for cls in data.get("classes", [])
        if cls.get("name") and cls.get("collection_required") == "y"
    }


def _codebook_criterion_names() -> Set[str]:
    """Return all criterion names defined in diagnostic_criteria.yaml."""
    cb = load_diagnostic_criteria()
    names: Set[str] = set()
    for analysis in cb.get("analyses", []):
        for param in analysis.get("diagnostic_criteria", []):
            name = param.get("name", "").strip()
            if name:
                names.add(name)
    return names


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_diagnostics_yaml(data: dict, lang_id: str) -> List[ValidationIssue]:
    """Validate a diagnostics_{lang_id}.yaml dict for a given language.

    Parameters
    ----------
    data    : parsed YAML dict (top-level keys: language, classes, and
              optionally contexts and classifications)
    lang_id : expected language ID (from the planar filename)
    """
    issues: List[ValidationIssue] = []
    filename = f"diagnostics_{lang_id}.yaml"

    # ------------------------------------------------------------------
    # 1. Top-level structure
    # ------------------------------------------------------------------
    if not isinstance(data, dict):
        issues.append(ValidationIssue("error", filename, "YAML root must be a mapping"))
        return issues

    unknown_keys = sorted(set(data) - set(TOP_LEVEL_KEYS))
    if unknown_keys:
        issues.append(ValidationIssue(
            "error", filename,
            f"unknown top-level key(s) {unknown_keys}; the file holds only {list(TOP_LEVEL_KEYS)}"))

    yaml_lang = str(data.get("language", "")).strip()
    if yaml_lang != lang_id:
        issues.append(ValidationIssue(
            "error", filename,
            f"'language' value '{yaml_lang}' does not match expected lang_id '{lang_id}'"
        ))

    classes = data.get("classes")
    if not isinstance(classes, dict) or not classes:
        issues.append(ValidationIssue("error", filename, "Missing or empty 'classes' mapping"))
        return issues

    known_criteria        = _codebook_criterion_names()
    known_classes         = _known_analysis_classes()
    allowed_by_class      = _diagnostic_class_allowed_criteria()
    required_classes      = _required_collection_classes()
    schema_constructions  = _schema_defined_constructions()

    for class_name, class_data in classes.items():
        location = f"{filename} [{class_name}]"

        if not isinstance(class_data, dict):
            issues.append(ValidationIssue("error", location, "Class entry must be a mapping"))
            continue

        # ------------------------------------------------------------------
        # 2. constructions
        # ------------------------------------------------------------------
        constructions = class_data.get("constructions")
        if not isinstance(constructions, list) or not constructions:
            issues.append(ValidationIssue(
                "error", location, "'constructions' must be a non-empty list"
            ))
            constructions = []

        if class_name in schema_constructions:
            # Class has schema-defined constructions (e.g. nonpermutability's two-stage
            # workflow). Validate against the schema's list instead of the general rule.
            allowed = schema_constructions[class_name]
            unknown = [c for c in constructions if c not in allowed]
            if unknown:
                issues.append(ValidationIssue(
                    "error", location,
                    f"construction(s) {unknown} not defined for '{class_name}' in "
                    f"diagnostic_classes.yaml (allowed: {sorted(allowed)})"
                ))
        elif "general" in constructions and len(constructions) > 1:
            issues.append(ValidationIssue(
                "error", location,
                f"'general' must be the only construction when used, but found: {constructions}"
            ))

        seen: Dict[str, int] = {}
        for j, name in enumerate(constructions):
            if name in seen:
                issues.append(ValidationIssue(
                    "error", location, f"Duplicate construction name '{name}'"
                ))
            else:
                seen[name] = j

        # ------------------------------------------------------------------
        # 3. criteria / construction_criteria / rule_kinds
        # ------------------------------------------------------------------
        criteria = class_data.get("criteria")
        construction_criteria = class_data.get("construction_criteria")
        rule_kinds = class_data.get(RULE_KINDS_KEY)
        schema_requires_criteria = bool(allowed_by_class.get(class_name))

        if criteria is None:
            criteria = {}
        if not isinstance(criteria, dict):
            issues.append(ValidationIssue(
                "error", location, "'criteria' must be a mapping"
            ))
            criteria = {}
        elif (not criteria and not construction_criteria and not rule_kinds
              and schema_requires_criteria):
            # Neither shared nor per-construction criteria provided.
            issues.append(ValidationIssue(
                "error", location, "'criteria' must be a non-empty mapping (or use "
                "'construction_criteria' or 'rule_kinds')"
            ))

        def _validate_crit_dict(crit_dict: dict, loc: str) -> None:
            """Validate one criteria mapping (shared or per-construction)."""
            for crit_name, crit_values in crit_dict.items():
                if not isinstance(crit_values, list) or not crit_values:
                    issues.append(ValidationIssue(
                        "error", loc,
                        f"Criterion '{crit_name}' must have a non-empty list of allowed values"
                    ))
                if known_criteria and crit_name not in known_criteria:
                    issues.append(ValidationIssue(
                        "warning", loc,
                        f"Diagnostic criterion '{crit_name}' is not defined in diagnostic_criteria.yaml"
                    ))
                if allowed_by_class and class_name in allowed_by_class:
                    allowed = allowed_by_class[class_name]
                    if crit_name not in allowed:
                        issues.append(ValidationIssue(
                            "warning", loc,
                            f"Diagnostic criterion '{crit_name}' is not in the allowed set for "
                            f"class '{class_name}' in diagnostic_classes.yaml "
                            f"(allowed: {sorted(allowed)})"
                        ))

        _validate_crit_dict(criteria, location)

        # construction_criteria: optional dict mapping construction names to their
        # own criteria dicts.  Enables per-construction criteria when constructions
        # within a class use non-overlapping criterion sets (e.g. segmental classes
        # where aspiration_prominence uses 'aspirated' and flapping uses three
        # directional criteria).  Each construction's dict is validated identically
        # to the shared criteria dict.
        if construction_criteria is not None:
            if not isinstance(construction_criteria, dict):
                issues.append(ValidationIssue(
                    "error", location, "'construction_criteria' must be a mapping"
                ))
            else:
                for con_name, cc in construction_criteria.items():
                    cc_loc = f"{location} [construction_criteria.{con_name}]"
                    if not isinstance(cc, dict):
                        issues.append(ValidationIssue(
                            "error", cc_loc, "must be a mapping of criterion name → allowed values"
                        ))
                    else:
                        _validate_crit_dict(cc, cc_loc)

        # rule_kinds: {construction: kind}, a kind of phonological rule
        # (trigger-target, environment-target) whose path in
        # diagnostic_classes.yaml gives the tab its columns. Expanded, and
        # checked, by planars.schema_values.construction_criteria_of.
        if rule_kinds is not None:
            try:
                construction_criteria_of(class_name, class_data)
            except (ValueError, KeyError) as exc:
                issues.append(ValidationIssue("error", location, str(exc).strip("'\"")))

        # ------------------------------------------------------------------
        # 4. Class names vs. analysis modules
        # ------------------------------------------------------------------
        if known_classes and class_name not in known_classes:
            issues.append(ValidationIssue(
                "warning", location,
                f"Class '{class_name}' has no corresponding planars/ analysis module "
                f"(known: {sorted(known_classes)})"
            ))

        # ------------------------------------------------------------------
        # 5. keystone_active field type (optional field)
        # ------------------------------------------------------------------
        ka = class_data.get("keystone_active")
        if ka is not None:
            valid_ka = isinstance(ka, bool) or (
                isinstance(ka, dict)
                and all(isinstance(k, str) and isinstance(v, bool) for k, v in ka.items())
            )
            if not valid_ka:
                issues.append(ValidationIssue(
                    "error", location,
                    f"'keystone_active' must be a bool (true/false) or a dict mapping "
                    f"construction names to bool; got: {ka!r}"
                ))

    # ------------------------------------------------------------------
    # 5b. contexts (optional; planars/contexts.py), checked against the
    #     language's planar
    # ------------------------------------------------------------------
    if "contexts" in data:
        from planars.contexts import parse_contexts, planar_names
        planar = CODED_DATA / lang_id / "lang_setup" / f"planar_{lang_id}.tsv"
        if not planar.exists():
            issues.append(ValidationIssue(
                "error", f"{filename} [contexts]",
                f"contexts name planar positions, but {planar.name} is not beside the file"))
        else:
            try:
                parse_contexts(data["contexts"], planar_names(planar))
            except ValueError as exc:
                issues.append(ValidationIssue("error", f"{filename} [contexts]", str(exc)))

    # ------------------------------------------------------------------
    # 5c. classifications (optional; planars/classifications.py): every tab
    #     with spans assigned to a category of a defined classification
    # ------------------------------------------------------------------
    if "classifications" in data:
        from planars.classifications import coded_tabs, parse_assignments
        try:
            parse_assignments(data["classifications"], coded_tabs(data))
        except (ValueError, KeyError) as exc:
            issues.append(ValidationIssue("error", f"{filename} [classifications]", str(exc)))

    # ------------------------------------------------------------------
    # 6. Glottocode format + cache advisory (synthetic languages exempt)
    # ------------------------------------------------------------------
    issues.extend(_glottocode_issues(lang_id, filename))

    # ------------------------------------------------------------------
    # 7. Required classes must be present
    # ------------------------------------------------------------------
    if required_classes:
        present = set(classes.keys())
        for cls in sorted(required_classes):
            if cls not in present:
                issues.append(ValidationIssue(
                    "error", filename,
                    f"Required class '{cls}' (collection_required: \"y\") is missing",
                    blocking=False,
                ))

    return issues

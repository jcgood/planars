#!/usr/bin/env python3
"""Render schemas/planar.yaml's design principles and conventions as
docs/planar-design-principles.md.

The document is generated, never edited: every sentence in it is a value in
planar.yaml (design_principles, planar_columns' meanings, structural_columns,
morpheme_labels, element_conventions, element_type_conventions). The pre-commit
hook (regenerate_planar_principles_hook.py) rewrites it whenever planar.yaml
or this script changes, and tests/test_planar_principles.py fails if the
committed copy is out of date (a commit made without the hook).

Run from the repo root:
    python render_planar_principles.py           # print to stdout
    python render_planar_principles.py --write   # write the document
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
PLANAR = ROOT / "schemas" / "planar.yaml"
OUTPUT = ROOT / "docs" / "planar-design-principles.md"


def _text(value) -> str:
    """A YAML prose value as one paragraph."""
    return " ".join(str(value).split())


def _column(planar: dict, name: str) -> dict:
    for col in planar["planar_columns"]:
        if col["name"] == name:
            return col
    raise KeyError(f"schemas/planar.yaml planar_columns has no {name}")


def _items(group) -> list:
    return group.get("items", []) if isinstance(group, dict) else (group or [])


def render(planar: dict) -> str:
    out: list[str] = []
    add = out.append

    add("# Planar design principles\n")
    add("_Generated from `schemas/planar.yaml` by `render_planar_principles.py`; "
        "do not edit by hand. To change a sentence, change planar.yaml (and log it "
        "with `python -m coding log-change`)._\n")

    add("## Principles\n")
    for p in planar["design_principles"]:
        add(f"### {p['name']}\n")
        add(f"{_text(p['principle'])}\n")
        add(f"**Why:** {_text(p['why'])}\n")
        if p.get("costs"):
            add(f"**Costs:** {_text(p['costs'])}\n")
        add(f"**Status:** {_text(p['status'])}\n")

    add("## Positions\n")
    add(f"The keystone is the position named `{planar['keystone_position_name']}`.\n")
    for name in ("Position_Type", "Class_Type"):
        add(f"### {name}\n")
        for value, meaning in _column(planar, name)["meanings"].items():
            add(f"- **{value}:** {_text(meaning)}")
        add("")

    add("## Elements\n")
    add("### The columns every annotation tab starts with\n")
    for col in planar["structural_columns"]:
        add(f"- **{col['name']}:** {_text(col['description'])}")
    add("")

    labels = planar["morpheme_labels"]
    add("### Telling apart different morphemes with the same form\n")
    add(f"{_text(labels['rule'])}\n")
    add(f"**Why a gloss:** {_text(labels['why_a_gloss'])}\n")
    add(f"**How to write one:** {_text(labels['form'])}\n")
    add(f"**Consistency:** {_text(labels['consistency'])}\n")
    add(f"**Within a position:** {_text(labels['within_a_position'])}\n")
    add(f"**Gloss style:** {_text(labels['gloss_style'])}\n")
    add(f"**Mnemonic only:** {_text(labels['mnemonic_only'])}\n")
    add(f"**Status:** {_text(labels['status'])}\n")

    types = planar["element_type_conventions"]
    add("### Category labels and forms\n")
    add(f"{_text(types['typography_rule'])}\n")
    exceptions = types["formative_capitalization_exceptions"]
    add(f"{_text(exceptions['note'])}\n")
    for item in _items(exceptions):
        add(f"- `{item['form']}` ({item['language']}): {_text(item['gloss'])}")
    add("")

    labels = planar["element_conventions"]["standard_labels"]
    add("### Standard labels\n")
    add(f"{_text(labels['note'])}\n")
    for group, title in (("phrase_types", "Phrase types"),
                         ("adverb_scope_labels", "Adverb scope labels"),
                         ("other_labels", "Other labels"),
                         ("brace_role_labels", "Role labels (inside braces)")):
        add(f"#### {title}\n")
        if isinstance(labels[group], dict) and labels[group].get("note"):
            add(f"{_text(labels[group]['note'])}\n")
        add("| Label | Meaning |")
        add("|---|---|")
        for item in _items(labels[group]):
            add(f"| `{item['label']}` | {_text(item['gloss'])} |")
        add("")

    return "\n".join(out).rstrip() + "\n"


def current() -> str:
    """The document as planar.yaml says it should read now."""
    return render(yaml.safe_load(PLANAR.read_text(encoding="utf-8")))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = current()
    if "--write" in argv:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != text:
            OUTPUT.write_text(text, encoding="utf-8")
            print(f"Wrote {OUTPUT.relative_to(ROOT)}")
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

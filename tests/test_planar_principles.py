"""docs/planar-design-principles.md is generated from schemas/planar.yaml
(render_planar_principles.py); the committed copy must match."""
from __future__ import annotations

import render_planar_principles as rpp


def test_the_document_matches_planar_yaml():
    assert rpp.OUTPUT.read_text(encoding="utf-8") == rpp.current(), (
        "docs/planar-design-principles.md is out of date: run "
        "`python render_planar_principles.py --write` and commit it")


def test_every_principle_has_a_reason_and_a_status():
    import yaml
    planar = yaml.safe_load(rpp.PLANAR.read_text(encoding="utf-8"))
    for p in planar["design_principles"]:
        assert p.get("principle") and p.get("why") and p.get("status"), p.get("name")

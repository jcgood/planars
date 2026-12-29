"""Tests for coding/people.py's sharing lookups.

The owner of the Drive files has every file already, so no sharing rule may
list them, even as a language's annotator: Drive cannot grant its owner a
lesser role, and the sharing check would then report a missing grant on
every file (found when Jeff became Chichewa's annotator, 2026-12-29).
"""
from __future__ import annotations

import pytest

from coding import people


@pytest.fixture()
def two_languages(monkeypatch):
    """One language annotated by the owner, one by another annotator."""
    monkeypatch.setattr(people, "_load_people", lambda: {
        "Owner Person": {"email": "owner@example.org", "owner": True},
        "Annotator Person": {"email": "annotator@example.org"},
    })
    languages = {
        "aaaa1111": {"meta": {"annotator": "Owner Person"}},
        "bbbb2222": {"meta": {"annotator": "Annotator Person"}},
        "cccc3333": {"meta": {"annotator": ""}},
        "required_meta_fields": ["source"],
    }
    monkeypatch.setattr(people, "load_languages", lambda: languages)
    monkeypatch.setattr(people, "get_entry", languages.get)


def test_a_language_annotated_by_the_owner_is_shared_with_nobody_as_annotator(two_languages):
    assert people.annotator_email("aaaa1111") is None


def test_another_annotator_is_shared_with(two_languages):
    assert people.annotator_email("bbbb2222") == "annotator@example.org"


def test_no_annotator_named_is_shared_with_nobody(two_languages):
    assert people.annotator_email("cccc3333") is None


def test_the_all_annotators_list_leaves_out_the_owner(two_languages):
    assert people.every_annotator_email() == ["annotator@example.org"]


def test_an_annotator_with_no_address_is_still_an_error(two_languages, monkeypatch):
    monkeypatch.setattr(people, "_load_people", lambda: {"Annotator Person": {}})
    with pytest.raises(ValueError, match="No email address"):
        people.annotator_email("bbbb2222")

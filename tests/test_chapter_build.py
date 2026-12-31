"""The chapters' build (chapters/tex.py, chapters/build.py, the templates):
escaping, every cited value defined, the outline and its prose stubs, the
volume, rebuilds that change nothing, and the volume compiling under plain
LaTeX. Builds go into the temporary .papers/ that tests/conftest.py points
the door at."""

import re
import shutil
import subprocess
import unicodedata

import pytest

from chapters import build, tex
from chapters.data import ChapterDataError, chapter_data, split_examples
from coding import drive_door, file_door, source_log, state_files
from laminar import planars_language as pl

needs_english = pytest.mark.skipif(not pl.planar_file("stan1293").exists(),
                                   reason="coded_data/ (planars-data) is not cloned")
needs_latex = pytest.mark.skipif(shutil.which("pdflatex") is None, reason="no pdflatex")

PV = re.compile(r"\\pv\{([^}]*)\}")
VOL = "book"
VOLUME = "title: A test volume\nvenue: book\nparts: [intro, stan1293]\n"


def _vol():
    """The test volume's folder."""
    return state_files.PAPERS_DIR / VOL


@pytest.fixture(scope="module")
def english(english_files):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(file_door, "CODED_DATA", english_files)
        return chapter_data("stan1293")


@pytest.fixture()
def own_english(english_files, tmp_path, monkeypatch):
    """English's files in a copy of this test's own, which it may add to
    (laminar reads it too, as in ``reads_english``)."""
    coded = tmp_path / "own" / "coded_data"
    shutil.copytree(english_files, coded)
    monkeypatch.setattr(file_door, "CODED_DATA", coded)
    monkeypatch.setattr(pl, "CODED_DATA", coded)
    return coded


def _run(*argv):
    """build-chapters as the dispatcher runs it, inside the doors."""
    args = build.build_parser().parse_args(list(argv))
    with drive_door.running("build-chapters", args):
        build.main(args)


def test_escape_makes_specials_literal():
    assert tex.escape("NP{S,A,P} 50% a_b #1 $ & ~ ^ \\ <x>") == (
        r"NP\{S,A,P\} 50\% a\_b \#1 \$ \& \textasciitilde{} \textasciicircum{} "
        r"\textbackslash{} \textless{}x\textgreater{}")


def test_template_output_is_escaped_unless_tex():
    env = tex.environment()
    assert env.from_string(r"\VAR{x}").render(x="a_b") == r"a\_b"
    assert env.from_string(r"\VAR{pv('k.a_b')}").render() == r"\pv{k.a_b}"
    assert env.from_string(r"\VAR{x|name}").render(x="v:obj_R") == \
        r"v:\allowbreak{}obj\_\allowbreak{}R"


def test_a_value_name_latex_cannot_take_fails():
    with pytest.raises(ValueError):
        tex.pv("stan1293.span{x}")
    with pytest.raises(ValueError):
        tex.values_tex({"a b": 1}, "")


def test_values_tex():
    assert tex.values_tex({"b.x": 0.25, "a.y": "v:obj_R"}, "% h\n") == (
        "% h\n\\pvset{a.y}{v:obj\\_R}\n\\pvset{b.x}{0.25}\n")


def test_lines_keeps_indented_lines():
    out = tex.lines("Five categories:\n  fillable: y\n  left: n")
    assert out == "Five categories:\n\\newline \\hspace*{1em}fillable: y\n\\newline \\hspace*{1em}left: n"


def test_comment_wraps_plain_text_as_comment_lines():
    out = tex.comment("word " * 30)
    assert all(line.startswith("% ") and len(line) <= 72 for line in out.split("\n"))


def test_intro_has_every_class_and_no_bare_math_symbols():
    fragments = build.intro_fragments()
    assert set(fragments) == {"terms.tex"} | {f"class_{c}.tex" for c in build._class_entries()}
    bare = {ch for text in fragments.values() for ch in text
            if unicodedata.category(ch) == "Sm" and ord(ch) > 127}
    assert not bare, (f"The schemas use math symbols chapters.tex doesn't escape: {sorted(bare)}; "
                      f"add them to tex._SPECIALS.")


def test_the_intro_outline_places_every_fragment_and_has_a_stub_per_slot():
    built, stubs, _said, _values = build.part_files(VOL, build.INTRO,
                                                    headings=tex.venue("book")["headings"])
    outline = built["intro/chapter.tex"]
    for rel in built:
        if rel.startswith("intro/fragments/"):
            assert f"\\input{{{rel[:-4]}}}" in outline
    for rel in stubs:
        assert f"\\input{{{rel[:-4]}}}" in outline
        assert build.SLOT_MARK in stubs[rel]
    domain_sections = re.findall(r"\\section\{(\w+) diagnostics\}", outline)
    assert domain_sections and len(domain_sections) == len(set(domain_sections))


def test_an_outline_section_with_a_slot_needs_its_instructions(monkeypatch):
    monkeypatch.setattr(build, "_outline", lambda kind: [{"heading": "X", "slot": "x"}])
    with pytest.raises(ChapterDataError, match="who"):
        build.outline_items(build.INTRO, [])


@needs_english
def test_every_value_a_fragment_cites_exists(english):
    cited = {m for text in build.language_fragments(english).values() for m in PV.findall(text)}
    assert cited and not cited - set(english.values)


@needs_english
def test_the_language_wide_span_table_has_every_span(english):
    text = build.language_fragments(english)["spans_table.tex"]
    rows = {m for m in PV.findall(text) if m.endswith(".size")}
    assert len(rows) == english.values["stan1293.spans.total"]


@needs_english
def test_a_few_english_examples_per_construction_are_printed_plain_and_the_rest_counted(english):
    from planars.schema_values import is_claude_draft
    fragments = build.language_fragments(english)
    text = "".join(t for name, t in fragments.items() if name.startswith("examples_"))
    examples = english.tables["examples"]
    expected, more = 0, 0
    for (_cls, _con), rows in examples.groupby(["Class", "Construction"], sort=False):
        rows = [r for _i, r in rows.iterrows()]
        shown = sorted(rows, key=lambda r: is_claude_draft(r["Source"]))[:build.EXAMPLES_SHOWN]
        expected += sum(len(split_examples(r, False)[0]) for r in shown)
        more += len(rows) - len(shown)
    assert text.count(r"\planarsplainex{") == expected and r"\planarsex{" not in text
    said = sum(int(n) for n in re.findall(r"\\textit\{(\d+) more rows? of", text))
    assert more and said == more, "English has constructions with more examples than are shown"


def test_the_annotators_own_examples_come_before_claude_s_drafts(monkeypatch):
    import pandas as pd
    from planars.schema_values import CLAUDE_DRAFT_SOURCE_PREFIX
    rows = [{"Class": "c", "Construction": "k", "Row": f"r{i}", "Example": f"ex{i}",
             "Gloss": "", "Translation": "",
             "Source": f"{CLAUDE_DRAFT_SOURCE_PREFIX} (x)" if i < 3 else "p. 1"} for i in range(5)]
    chapter = type("C", (), {"lang_id": "stan1293", "tables": {"examples": pd.DataFrame(rows)}})()
    monkeypatch.setattr(build, "EXAMPLES_SHOWN", 3)
    out = build._class_examples(chapter, "c")
    # r3 and r4 are the annotator's; one draft fills the third place; table order kept.
    assert [r["row"] for r in out[0]["rows"]] == ["r0", "r3", "r4"] and out[0]["more"] == 2


def test_a_glossed_row_pairs_each_example_with_its_gloss_or_with_neither():
    row = {"Example": "a b; c", "Gloss": "A B; C", "Translation": "ab; c;"}
    assert split_examples(row, True) == ([{"form": "a b", "gloss": "A B", "translation": "ab"},
                                          {"form": "c", "gloss": "C", "translation": "c"}], True)
    items, paired = split_examples({**row, "Gloss": "A B"}, True)
    assert not paired and all(e["gloss"] == "" for e in items)


def test_an_example_uses_its_style_macro_and_falls_back_to_plain():
    assert tex.example("a_b", "A", "ab", "p. 3", True) == r"\planarsex{a\_b}{A}{ab}{p. 3}"
    assert tex.example("a_b", "", "", "", True) == r"\planarsplainex{a\_b}{}"
    assert tex.example("a b", "", "", "", False) == r"\planarsplainex{a b}{}"


def test_every_venue_file_defines_both_example_macros_and_its_layout():
    assert {"book", "report"} <= set(tex.venues())
    for name in tex.venues():
        venue = tex.venue(name)
        assert (r"\newcommand{\planarsex}[4]" in venue["sty"]
                and r"\newcommand{\planarsplainex}[2]" in venue["sty"])
        assert set(venue["headings"]) == {"chapter", "section", "subsection"}
    assert tex.venue("book")["documentclass"] == "{book}"
    assert tex.venue("book")["headings"] == {"chapter": "chapter", "section": "section",
                                             "subsection": "subsection"}
    assert tex.venue("report")["documentclass"].endswith("{article}")
    assert tex.venue("report")["headings"] == {"chapter": "section", "section": "subsection",
                                               "subsection": "subsubsection"}
    with pytest.raises(ValueError, match="chapters/venues"):
        tex.venue("nosuchvenue")


def test_a_venue_file_without_its_layout_lines_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(tex, "VENUES", tmp_path)
    (tmp_path / "bare.sty").write_text("\\ProvidesPackage{planarsvenue}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="documentclass"):
        tex.venue("bare")
    (tmp_path / "odd.sty").write_text("% documentclass: {article}\n% top heading: part\n",
                                      encoding="utf-8")
    with pytest.raises(ValueError, match="chapter` or `section"):
        tex.venue("odd")


def _volume_yaml(text, vol=VOL):
    with drive_door.running("t", may_write=True):
        file_door.write_paper(file_door.paper_stub(f"{vol}/{build.VOLUME}"), text)


def test_the_volume_must_name_a_venue():
    _volume_yaml("title: T\nvenue: nosuchvenue\nparts: [intro]\n")
    with pytest.raises(ChapterDataError, match="venue"):
        build.read_volume(VOL)


def test_the_volume_must_name_parts_the_build_knows():
    _volume_yaml("title: T\nvenue: book\nparts: [intro, nosuchlang]\n")
    with pytest.raises(ChapterDataError, match="nosuchlang"):
        build.read_volume(VOL)


def test_a_volume_s_name_is_a_plain_folder_name_and_no_part_s():
    for bad in ("Book", "my book", "../x", "intro", "stan1293"):
        with pytest.raises(ChapterDataError):
            build.check_volume_name(bad)
    build.check_volume_name("annual-report-2026")


def test_with_no_volume_the_build_says_how_to_start_one():
    with pytest.raises(SystemExit, match="--volume NAME"):
        _run("--intro")


def test_a_volume_yaml_at_the_top_of_papers_points_to_the_migration():
    with drive_door.running("t", may_write=True):
        file_door.write_paper(file_door.paper_stub(build.VOLUME), VOLUME)
    with pytest.raises(SystemExit, match="papers_into_volume_folders"):
        _run("--intro")


def test_the_intro_builds_once_and_a_rebuild_changes_nothing(capsys):
    _run("--volume", VOL, "--intro", "--apply")
    assert (_vol() / "volume.yaml").exists() and (_vol() / "intro" / "chapter.tex").exists()
    assert build.volumes() == [VOL]
    capsys.readouterr()
    _run("--intro", "--apply")
    out = capsys.readouterr().out
    assert "Nothing to change." in out and "slots written" in out


def test_each_volume_is_built_in_its_own_folder(capsys):
    _volume_yaml("title: A book\nvenue: book\nparts: [intro]\n")
    _volume_yaml("title: A report\nvenue: book\nparts: [intro]\n", "report")
    _run("--apply")
    for vol, title in ((VOL, "A book"), ("report", "A report")):
        assert f"\\title{{{title}}}" in (state_files.PAPERS_DIR / vol / "main.tex").read_text(
            encoding="utf-8")
        assert (state_files.PAPERS_DIR / vol / "intro" / "chapter.tex").exists()
    assert not (state_files.PAPERS_DIR / "intro").exists()
    capsys.readouterr()
    _run("--volume", "report", "--apply")
    out = capsys.readouterr().out
    assert "Volume report" in out and f"Volume {VOL}" not in out


def test_a_report_venue_volume_is_an_article_whose_parts_are_sections():
    _volume_yaml("title: A report\nvenue: report\nparts: [intro]\n", "report")
    _run("--volume", "report", "--intro", "--apply")
    folder = state_files.PAPERS_DIR / "report"
    main = (folder / "main.tex").read_text(encoding="utf-8")
    assert r"\documentclass[11pt]{article}" in main
    assert r"\input{intro/chapter}" in main and r"\include{" not in main
    outline = (folder / "intro" / "chapter.tex").read_text(encoding="utf-8")
    assert r"\chapter{" not in outline and outline.count(r"\section{") == 1
    assert re.search(r"\\subsection\{\w+ diagnostics\}", outline)
    assert r"\subsubsection{" in outline
    assert "planars venue: report" in (folder / tex.VENUE_STY).read_text(encoding="utf-8")
    assert r"\author" not in main


def test_the_volume_s_authors_go_on_the_title_with_their_note():
    _volume_yaml("title: A report\nvenue: report\nparts: [intro]\n"
                 "authors: [Jeff Good, Adam J. R. Tallman]\n"
                 "author_note: Authors are listed alphabetically.\n", "report")
    _run("--volume", "report", "--intro", "--apply")
    main = (state_files.PAPERS_DIR / "report" / "main.tex").read_text(encoding="utf-8")
    assert (r"\author{Jeff Good \and Adam J. R. Tallman\thanks{Authors are listed alphabetically.}}"
            in main)
    assert main.index(r"\author") < main.index(r"\begin{document}")


def test_the_method_chapter_is_prose_slots_with_their_instructions():
    _volume_yaml("title: A report\nvenue: report\nparts: [intro, method]\n", "report")
    _run("--volume", "report", "--apply")
    folder = state_files.PAPERS_DIR / "report"
    outline = (folder / "method" / "chapter.tex").read_text(encoding="utf-8")
    assert r"\section{Method}" in outline and outline.count(r"\subsection{") == 7
    stubs = sorted(p.name for p in (folder / "method" / "prose").glob("*.tex"))
    assert len(stubs) == 7 and "reproducibility.tex" in stubs
    assert "docs/zenodo-report-plan.md" in (folder / "method" / "prose" / "reproducibility.tex"
                                            ).read_text(encoding="utf-8")
    main = (folder / "main.tex").read_text(encoding="utf-8")
    assert r"\input{method/chapter}" in main and r"\date{}" in main


def test_status_words_name_every_tag_and_refuse_an_unknown_one():
    assert build.status_words("stable", "s") == "stable"
    assert build.status_words("[AUTO-DERIVED: NEEDS REVIEW — redesigned]", "s") == \
        "derived automatically, not yet reviewed"
    assert build.status_words("[NEEDS REVIEW]", "s") == "needs review"
    with pytest.raises(ChapterDataError, match="STATUS_WORDS"):
        build.status_words("[DRAFTED]", "s")
    with pytest.raises(ChapterDataError, match="STATUS_WORDS"):
        build.status_words("", "s")
    assert build.status_words(None, "s") == "not recorded"
    for cls in build._class_entries():   # every class's two statuses have words
        build.class_status(cls)


NAMES = ["Jeff Good", "Adam J. R. Tallman"]


def _counts(until):
    """Contribution counts with every name contributions_table.tex.j2 cites."""
    from chapters import contributions as c
    values = {"until": until, "commits.total": 10, "commits.claude": 7, "commits.pipeline": 1,
              "commits.people": 2, "commits.first_claude": "2026-03-15",
              "commits.models": "Claude Opus 5.5", "commits.model.claude_opus_5_5": 7,
              "comments.total": 6, "comments.pipeline": 1, "comments.unlisted": 0,
              "decisions.total": 2}
    for name in NAMES:
        key = c.person_key(name)
        values.update({f"comments.people.{key}": 2, f"comments.claude.{key}": 1,
                       f"decisions.{key}": 1})
    return {c.PREFIX + k: v for k, v in values.items()}


@pytest.fixture()
def counted(monkeypatch):
    """The cut-offs contribution_values was asked for (it answers with _counts)."""
    from chapters import contributions
    calls = []
    monkeypatch.setattr(contributions, "contribution_values",
                        lambda until: calls.append(until) or _counts(until))
    monkeypatch.setattr("coding.people.known_names", lambda: NAMES)
    return calls


@needs_english
def test_the_report_s_own_parts(own_english, counted, english):
    _volume_yaml("title: A report\nvenue: report\n"
                 "parts: [summary, contributions, stan1293, status, next]\n", "report")
    _run("--volume", "report", "--apply")
    folder = state_files.PAPERS_DIR / "report"
    until = f"{english.version['date']}T23:59:59Z"
    # Who did what: counted once, up to the end of the pin's day, and loaded by main.tex.
    assert counted == [until]
    values = tex.read_values_tex((folder / "contributions" / "values.tex").read_text(encoding="utf-8"))
    assert values["project.contributions.until"] == until
    table = (folder / "contributions" / "fragments" / "contribution_table.tex").read_text(encoding="utf-8")
    assert r"\pv{project.contributions.commits.model.claude_opus_5_5}" in table
    assert r"\pv{stan1293.annotation.claude_drafts}" in table
    assert set(PV.findall(table)) <= set(values) | set(english.values)
    main = (folder / "main.tex").read_text(encoding="utf-8")
    assert r"\input{contributions/values}" in main and r"\input{stan1293/values}" in main
    # A rebuild with the same pin doesn't count again.
    _run("--volume", "report", "--apply")
    assert counted == [until]
    # The status and limits: each of English's classes with its two statuses.
    status = (folder / "status" / "fragments" / "class_status.tex").read_text(encoding="utf-8")
    for cls in dict.fromkeys(english.tables["diagnostics"]["Class"]):
        assert tex.escape(build._class_entries()[cls]["display_name"]) in status
    # The span rule's status beside the language chapter's spans.
    noninterruption = (folder / "stan1293" / "fragments" / "class_noninterruption.tex").read_text(encoding="utf-8")
    assert "Status of this class's span rule: \\emph{" in noninterruption
    # The prose-only parts: a stub each.
    for part, slot in (("summary", "summary"), ("next", "next"), ("contributions", "controls"),
                       ("status", "open_questions")):
        assert (folder / part / "prose" / f"{slot}.tex").is_file()


@needs_english
def test_an_introduction_can_cover_only_the_volume_s_classes(own_english, english, capsys):
    _volume_yaml("title: A report\nvenue: report\nintro_classes: volume\nparts: [intro, stan1293]\n",
                 "report")
    _run("--volume", "report", "--apply")
    folder = state_files.PAPERS_DIR / "report" / "intro"
    english_classes = set(english.tables["diagnostics"]["Class"])
    made = {p.stem.removeprefix("class_") for p in (folder / "fragments").glob("class_*.tex")}
    assert made == english_classes
    assert {p.stem.removeprefix("class_") for p in (folder / "prose").glob("class_*.tex")} == english_classes
    # A slot Claude drafted counts as written, and as a draft.
    stub = folder / "prose" / "terms.tex"
    stub.write_text("\\claudedraft{2026-11-26}\nThe terms.\n", encoding="utf-8")
    capsys.readouterr()
    _run("--volume", "report", "--apply")
    assert "slots written, 1 of them Claude's drafts." in capsys.readouterr().out


def test_intro_classes_is_one_of_the_known_scopes():
    _volume_yaml("title: T\nvenue: report\nintro_classes: some\nparts: [intro]\n")
    with pytest.raises(ChapterDataError, match="intro_classes"):
        build.read_volume(VOL)


@needs_english
def test_who_did_what_is_counted_again_when_its_cut_off_moves(own_english, counted, english):
    _volume_yaml("title: A report\nvenue: report\nparts: [contributions, stan1293]\n", "report")
    _run("--volume", "report", "--apply")
    rel = state_files.PAPERS_DIR / "report" / "contributions" / "values.tex"
    rel.write_text(rel.read_text(encoding="utf-8").replace(counted[0], "2026-01-01T23:59:59Z"),
                   encoding="utf-8")
    _run("--volume", "report", "--apply")
    assert len(counted) == 2 and counted[1] == counted[0]


@pytest.mark.parametrize("extra, message", [
    ("authors: Jeff Good\n", "list of names"),
    ("author_note: Alphabetical.\n", "lists none"),
])
def test_the_volume_s_authors_are_a_list(extra, message):
    _volume_yaml("title: T\nvenue: report\nparts: [intro]\n" + extra)
    with pytest.raises(ChapterDataError, match=message):
        build.read_volume(VOL)


def test_written_prose_is_kept_and_a_retired_slot_or_fragment_is_handled(capsys):
    _run("--volume", VOL, "--intro", "--apply")
    written = _vol() / "intro" / "prose" / "argument.tex"
    written.write_text("My argument.\n", encoding="utf-8")
    (_vol() / "intro" / "prose" / "retired.tex").write_text("Old text.\n", encoding="utf-8")
    (_vol() / "intro" / "fragments" / "class_retired.tex").write_text("x", encoding="utf-8")
    capsys.readouterr()
    _run("--intro", "--apply")
    out = capsys.readouterr().out
    assert written.read_text(encoding="utf-8") == "My argument.\n"
    assert f"deleted {VOL}/intro/fragments/class_retired.tex (no longer made)" in out
    assert f"{VOL}/intro/prose/retired.tex: its section is no longer in the outline" in out
    assert (_vol() / "intro" / "prose" / "retired.tex").exists()
    assert f"Prose in volume {VOL}: 1 of" in out


def test_a_dry_run_writes_nothing(capsys):
    _run("--volume", VOL, "--intro")
    assert not state_files.PAPERS_DIR.exists()
    assert "Dry run" in capsys.readouterr().out


def test_position_needs_a_language():
    with pytest.raises(SystemExit, match="--lang"):
        _run("--position", "3")


def test_position_in_more_than_one_volume_needs_the_volume():
    _volume_yaml("title: A\nvenue: book\nparts: [stan1293]\n")
    _volume_yaml("title: B\nvenue: book\nparts: [stan1293]\n", "report")
    with pytest.raises(SystemExit, match="--volume"):
        _run("--lang", "stan1293", "--position", "3")


def test_value_changes_says_each_span_once_and_counts_the_analysis():
    base = "L.span.c.general.strict_complete_span"
    old = {f"{base}.left": "9", f"{base}.right": "20", f"{base}.range": "9--20",
           "L.analysis.types.all.families": "4", "L.data.position": "57", "L.planar.positions": "38"}
    new = {f"{base}.left": "9", f"{base}.right": "21", f"{base}.range": "9--21",
           "L.analysis.types.all.families": "5", "L.data.position": "58", "L.planar.positions": "39"}
    lines, changed = build.value_changes(old, new, "L")
    assert lines == ["  L.planar.positions: 38 -> 39",
                     "  c general, strict complete span: 9--20 -> 9--21",
                     "  L.analysis.types.all: 1 values changed"]
    assert "L.data.position" not in changed


def test_a_lock_naming_a_commit_points_to_the_migration():
    target = file_door.paper_built(f"{VOL}/L/{build.LOCK}")
    target.path.parent.mkdir(parents=True)
    target.path.write_text("planars_data: abc\ndate: '2026-10-25'\nplanars: def\n", encoding="utf-8")
    with pytest.raises(ChapterDataError, match="pin_chapters_to_positions"):
        build.read_lock(VOL, "L")


def _prose(part, name, text):
    folder = _vol() / part / "prose"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")


def test_claims_that_no_longer_hold_are_listed_with_file_and_line():
    _prose("intro", "argument.tex",
           "% \\claim{L.x}{1} in a comment is not a claim\n"
           "It holds: \\claim{L.x}{1}.\n"
           "It fails: \\claim{L.y}{NP\\{S\\}}, \\claim{L.gone}{2} and \\claim{M.z}{3}.\n")
    lines = build.broken_claims(VOL, {"L.x": 1, "L.y": "v:x"}, ["L"], ["intro"])
    where = f".papers/{VOL}/intro/prose/argument.tex:3"
    assert lines == ["Claims that no longer hold:",
                     f"  {where}: \\claim{{L.y}} says NP\\{{S\\}}, the data now say v:x",
                     f"  {where}: \\claim{{L.gone}} names no value"]


@needs_english
def test_a_chapter_is_pinned_and_moving_the_pin_reports_by_cause(capsys, own_english):
    old = source_log.position("stan1293")
    _run("--volume", VOL, "--lang", "stan1293", "--position", str(old), "--apply")
    lock = build.read_lock(VOL, "stan1293")
    assert lock["position"] == old and lock["code"] and isinstance(lock["schemas"], int)
    # New annotation moves the log on; the chapter stays at its pin.
    with drive_door.running("t", may_write=True):
        file_door.write(file_door.notes_text("stan1293"), "a new note\n", why="t")
    assert source_log.position("stan1293") == old + 1
    with pytest.raises(SystemExit, match="--update"):
        _run("--lang", "stan1293", "--position", str(old + 1))
    capsys.readouterr()
    _run("--lang", "stan1293", "--apply")
    out = capsys.readouterr().out
    assert "(its pin)" in out and "Changes from the code" in out
    _run("--lang", "stan1293", "--update")
    out = capsys.readouterr().out
    assert "Changes from the code" in out and "Changes from the annotation" in out
    assert f"change-log line {old} " in out and f"change-log line {old + 1} " in out
    assert build.read_lock(VOL, "stan1293")["position"] == old, "a dry run moved the pin"
    _run("--lang", "stan1293", "--update", "--apply")
    assert build.read_lock(VOL, "stan1293")["position"] == old + 1


@needs_english
def test_two_volumes_pin_the_same_language_apart(own_english):
    old = source_log.position("stan1293")
    for vol in (VOL, "report"):
        _volume_yaml("title: T\nvenue: book\nparts: [stan1293]\n", vol)
    _run("--volume", VOL, "--lang", "stan1293", "--position", str(old), "--apply")
    with drive_door.running("t", may_write=True):
        file_door.write(file_door.notes_text("stan1293"), "a new note\n", why="t")
    _run("--volume", "report", "--lang", "stan1293", "--apply")
    assert build.read_lock(VOL, "stan1293")["position"] == old
    assert build.read_lock("report", "stan1293")["position"] == old + 1


def test_the_check_with_no_volume_says_so(capsys):
    _run("--check", "--apply")
    assert "No chapters yet" in capsys.readouterr().out
    assert not state_files.PAPERS_DIR.exists()


def test_the_check_takes_only_volume_lang_and_apply():
    with pytest.raises(SystemExit, match="only --volume, --lang"):
        _run("--check", "--update")


def test_every_value_group_says_whether_it_puts_a_chapter_behind():
    with pytest.raises(ChapterDataError, match="VALUE_GROUPS"):
        build._group("L.newgroup.x")


def test_the_check_leaves_out_an_analysis_not_drawn_on_both_sides():
    class Drawn:
        def __init__(self, *bundles):
            self.bundles = dict.fromkeys(bundles)
    L = "stan1293"
    values = {f"{L}.analysis.types.all.families": "4", f"{L}.analysis.classes.all.families": "2",
              f"{L}.planar.positions": "38"}
    assert build._comparable(values, L, [Drawn(f"{L}_types_all", f"{L}_classes_all"),
                                         Drawn(f"{L}_types_all")]) \
        == {f"{L}.analysis.types.all.families": "4", f"{L}.planar.positions": "38"}


@needs_english
def test_the_check_files_a_chapter_behind_and_closes_it_when_caught_up(capsys, github, reads_english):
    _run("--volume", VOL, "--lang", "stan1293", "--apply")
    (_vol() / "volume.yaml").write_text(VOLUME, encoding="utf-8")
    values = _vol() / "stan1293" / "values.tex"
    text = values.read_text(encoding="utf-8")
    name = next(m for m in re.findall(r"\\pvset\{([^}]*\.left)\}", text))
    stale = re.sub(r"(\\pvset\{" + re.escape(name) + r"\}\{)[^}]*", r"\g<1>1--99", text)
    values.write_text(stale, encoding="utf-8")
    capsys.readouterr()
    _run("--check")
    assert "Dry run" in capsys.readouterr().out and not github.issues
    _run("--check", "--apply")
    [issue] = github.issues
    assert issue["title"] == build.check_title(VOL, "stan1293")
    assert issue["labels"] == [build.CHECK_LABEL]
    assert "1 span" in issue["body"] and f"--volume {VOL} --lang stan1293 --update" in issue["body"]
    assert re.search(rf"- `\.papers/{VOL}/stan1293/prose/class_\w+\.tex`\n", issue["body"])
    assert "1--99" not in issue["body"] and name not in issue["body"], "annotation in a public issue"
    _run("--check", "--apply")
    assert len(github.issues) == 1 and github.calls_of("edit"), "a second run filed again"
    _run("--lang", "stan1293", "--apply")
    _run("--check", "--apply")
    assert github.issue(issue["number"])["state"] == "CLOSED"


@needs_english
def test_an_annotation_change_to_a_fragments_text_alone_puts_the_chapter_behind(own_english):
    """An example's wording changes no value, but changes what the chapter prints."""
    import csv
    import io
    _run("--volume", VOL, "--lang", "stan1293", "--apply")
    (_vol() / "volume.yaml").write_text(VOLUME, encoding="utf-8")
    assert not build.check_chapter(VOL, "stan1293", ["intro", "stan1293"])["behind"]
    for path in sorted((own_english / "stan1293").glob("*/*.tsv")):
        rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"), newline=""), delimiter="\t"))
        if "Example" in rows[0] and any(r[rows[0].index("Example")] for r in rows[1:]):
            break
    i = rows[0].index("Example")
    row = next(r for r in rows[1:] if r[i])
    row[i] += " (reworded)"
    buf = io.StringIO()
    csv.writer(buf, delimiter="\t", lineterminator="\n").writerows(rows)
    target = file_door.annotation("stan1293", path.parent.name, path.stem)
    with drive_door.running("t", may_write=True):
        file_door.write(target, buf.getvalue(), why="t")
    found = build.check_chapter(VOL, "stan1293", ["intro", "stan1293"])
    assert found["behind"] and found["data_files"] == [f"examples_{path.parent.name}.tex"]


def _compile(folder, file="main.tex"):
    stem = file.removesuffix(".tex")
    run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", file],
                         cwd=folder, capture_output=True, text=True)
    log = (folder / f"{stem}.log").read_text(encoding="utf-8", errors="replace")
    assert run.returncode == 0, log[-3000:]
    assert "No value named" not in log
    assert not re.search(rf"No file (?!{re.escape(stem)}\.)", log), \
        "an \\input or \\include found no file"
    return log


@needs_english
def test_the_results_outline_places_every_fragment_and_cites_only_values_it_has(reads_english):
    built, stubs, said, values = build.part_files(VOL, build.RESULTS, languages=["stan1293"],
                                                  headings=tex.venue("book")["headings"])
    outline = built["results/chapter.tex"]
    assert "\\chapter{Results}" in outline
    fragments = {rel for rel in built if rel.startswith("results/fragments/")}
    assert fragments == {f"results/fragments/{n}.tex" for n in
                         ["analysis_summary", "test_fragmentation", "test_span_placement",
                          "test_arbitrary_layers"]
                         + [f["name"] for f in build.outline_figures(build.RESULTS)]}
    for rel in fragments | set(stubs):
        assert f"\\input{{{rel[:-4]}}}" in outline
    assert all("the results chapter" in text for text in stubs.values())
    cited = {m for rel in fragments for m in PV.findall(built[rel])}
    assert cited and not cited - set(values)
    assert said[0].startswith("Results in volume book: English [stan1293]")


def test_a_results_chapter_needs_a_language_in_its_volume():
    with pytest.raises(ChapterDataError, match="parts list none"):
        build.part_files(VOL, build.RESULTS, languages=[], headings=tex.venue("book")["headings"])


def test_a_dataset_with_no_words_for_it_fails(monkeypatch):
    monkeypatch.delitem(build.SELECTION_WORDS, "all")
    with pytest.raises(ChapterDataError, match="SELECTION_WORDS"):
        build._dataset_words("stan1293_types_all")


def _blank_pdf() -> bytes:
    import io
    from pypdf import PdfWriter
    writer, out = PdfWriter(), io.BytesIO()
    writer.add_blank_page(width=200, height=100)
    writer.write(out)
    return out.getvalue()


@pytest.fixture()
def drawn(monkeypatch):
    """The renderer stood in for: each call to draw_charts is recorded and
    gives a blank page per chart, so no test needs R."""
    from laminar import contributor_charts
    calls = []

    def draw(folder, dataset, charts):
        calls.append((dataset, tuple(charts)))
        return {c: (_blank_pdf(), f"Chart {c}") for c in charts}
    monkeypatch.setattr(contributor_charts, "draw_charts", draw)
    monkeypatch.setattr(contributor_charts, "code_version", lambda: "code")
    return calls


def _with_weekly_bundles(own_english) -> bool:
    """Whether the test's own planars-data has English's weekly bundles
    (the ``english_files`` fixture copies them when planars-data has them)."""
    return (own_english / state_files.BUNDLES_DIR.name / "stan1293").is_dir()


@needs_english
def test_a_figure_is_drawn_once_and_a_dry_run_never_draws(own_english, english, drawn, capsys):
    if not _with_weekly_bundles(own_english):
        pytest.skip("no weekly bundles for English in planars-data")
    if "stan1293_types_all" not in english.bundles:
        # The chapter draws only from a bundle made from today's spans; after
        # a span change it waits for the weekly analysis to catch up.
        pytest.skip("English's stan1293_types_all bundle is not from today's spans "
                    "(the weekly analysis is behind)")
    (_vol() / "volume.yaml").parent.mkdir(parents=True, exist_ok=True)
    (_vol() / "volume.yaml").write_text(VOLUME.replace("stan1293]", "stan1293, results]"),
                                        encoding="utf-8")
    _run("--volume", VOL, "--results")
    assert not drawn and "Would draw" in capsys.readouterr().out
    _run("--volume", VOL, "--results", "--apply")
    figures = build.outline_figures(build.RESULTS)
    assert drawn == [("stan1293_types_all", tuple(f["chart"] for f in figures))]
    for f in figures:
        pdf = _vol() / "results" / "figures" / f"stan1293_types_all_{f['chart']}.pdf"
        assert pdf.read_bytes() == _blank_pdf()
        fragment = (_vol() / "results" / "fragments" / f"{f['name']}.tex").read_text(encoding="utf-8")
        assert tex.escape(f"Chart {f['chart']}") in fragment and pdf.stem in fragment
    capsys.readouterr()
    _run("--volume", VOL, "--results", "--apply")
    assert len(drawn) == 1 and "Nothing to change." in capsys.readouterr().out


@pytest.mark.parametrize("figure, says", [
    ({"chart": "x"}, "a figure is"),
    ({"chart": "x", "dataset": "types_most"}, "not <grouping>_<selection>"),
    ({"chart": "x y", "dataset": "types_all"}, "letters, digits"),
])
def test_a_figure_the_build_cannot_place_fails(monkeypatch, figure, says):
    monkeypatch.setattr(build, "_outline", lambda kind: [{"heading": "X", "figures": [figure]}])
    with pytest.raises(ChapterDataError, match=says):
        build.outline_figures(build.RESULTS)


def test_only_the_results_chapter_takes_figures(monkeypatch):
    monkeypatch.setattr(build, "_outline", lambda kind: [
        {"heading": "X", "figures": [{"chart": "x", "dataset": "types_all"}]}])
    with pytest.raises(ChapterDataError, match="only the results chapter"):
        build.outline_items(build.INTRO, [])


# Every kind of part, in the progress report's order.
REPORT_PARTS = ["summary", "intro", "method", "contributions", "stan1293", "results", "status",
                "next"]


@needs_latex
@needs_english
@pytest.mark.parametrize("venue", tex.venues())
def test_the_volume_compiles(english, own_english, drawn, counted, venue):
    # The weekly analysis's bundles, so the results chapter's tables and
    # figures are there.
    _with_weekly_bundles(own_english)
    _run("--volume", VOL, "--intro", "--apply")
    (_vol() / "volume.yaml").write_text(
        VOLUME.replace("[intro, stan1293]", f"[{', '.join(REPORT_PARTS)}]").replace(
            "venue: book", f"venue: {venue}")
        + "authors: [Jeff Good, Adam J. R. Tallman]\nauthor_note: Authors are listed alphabetically.\n",
        encoding="utf-8")
    _run("--apply")
    total = english.values["stan1293.planar.positions"]
    _prose("intro", "argument.tex", f"English has \\claim{{stan1293.planar.positions}}{{{total}}} "
                                    f"positions, not \\claim{{stan1293.planar.positions}}{{{total + 1}}}.\n"
                                    + tex.example("ema=ja kweti", "1SG=ERG go.PST", "I went", "p. 3",
                                                  True) + "\n")
    for chapter in REPORT_PARTS:
        _compile(_vol(), f"{chapter}.tex")
    log = _compile(_vol())
    # TeX breaks log lines at 79 characters.
    assert log.replace("\n", "").count("Claim stan1293.planar.positions no longer holds") == 1

import os
import time
from pathlib import Path

import pytest

from docs_search.index import DocsError, DocsIndex, iter_docs, snippet, split_sections, tokenize

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "docs"


def test_tokenize_keeps_identifiers_and_parts():
    toks = tokenize("Set max_tokens to v1.2 for the API")
    assert "max_tokens" in toks and "max" in toks and "tokens" in toks
    assert "v1.2" in toks and "the" not in toks


def test_split_sections_breadcrumbs_and_code_fences():
    text = "intro\n# A\none\n## B\ntwo\n```\n# not heading\n```\n# C\nthree\n"
    secs = split_sections("x.md", text)
    assert [s.heading for s in secs] == ["", "A", "A > B", "C"]
    assert "# not heading" in secs[2].text
    assert secs[2].start_line == 4 and secs[2].end_line == 8


def test_split_markdown_setext_headings_breadcrumbs_and_line_numbers():
    text = (
        "# Guide\n"
        "intro\n"
        "Install\n"
        "=======\n"
        "steps\n"
        "## Details\n"
        "more\n"
        "Options\n"
        "--------\n"
        "choices\n"
    )
    secs = split_sections("guide.md", text)
    assert [(s.heading, s.start_line, s.end_line) for s in secs] == [
        ("Guide", 1, 2),
        ("Install", 3, 5),
        ("Install > Details", 6, 7),
        ("Install > Options", 8, 10),
    ]
    assert secs[1].text == "steps"
    assert secs[3].text == "choices"


def test_split_markdown_setext_ignores_horizontal_rule_and_fences():
    text = (
        "Intro\n"
        "\n"
        "---\n"
        "\n"
        "Long title\n"
        "---\n"
        "body\n"
        "```\n"
        "Code title\n"
        "==========\n"
        "```\n"
    )
    section, = split_sections("guide.md", text)
    assert section.heading == ""
    assert section.text == text.strip()


@pytest.mark.parametrize("path", ["doc.md", "doc.mdx", "doc.markdown"])
def test_setext_headings_work_in_markdown_extensions(path):
    secs = split_sections(path, "Title\n=====\nbody")
    assert [s.heading for s in secs] == ["Title"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_search_skips_front_matter_and_keeps_source_lines(tmp_path, encoding):
    text = "---\nslug: private-metadata\n# yaml comment\n---\nIntro text.\n# Install\nRun setup.\n"
    (tmp_path / "guide.md").write_text(text, encoding=encoding)
    idx = DocsIndex(tmp_path)

    assert idx.search("private-metadata") == []
    intro = idx.search("intro")[0][1]
    assert (intro.heading, intro.start_line, intro.end_line, intro.text) == ("", 5, 5, "Intro text.")
    install = idx.search("setup")[0][1]
    assert (install.heading, install.start_line, install.end_line) == ("Install", 6, 7)
    assert idx.read("guide.md", "Install") == "# Install\nRun setup."


@pytest.mark.parametrize("text", [
    "---\nKeep this unclosed block.",
    "Intro\n---\nKeep this between horizontal rules.\n---",
])
def test_unpaired_or_nonleading_delimiters_remain_content(text):
    section, = split_sections("guide.md", text)
    assert section.text == text
    assert section.start_line == 1


def test_split_rst_sections_breadcrumbs_and_line_numbers():
    path = "timetable.rst"
    text = (EXAMPLES / path).read_text(encoding="utf-8")
    secs = split_sections(path, text)
    assert [(s.heading, s.start_line, s.end_line) for s in secs] == [
        ("Timetable", 1, 5),
        ("Timetable > Weekdays", 6, 10),
        ("Timetable > Weekdays > Express services", 11, 15),
        ("Timetable > Weekends", 16, 20),
        ("Fares", 21, 24),
    ]
    assert secs[2].text == "The dawn express skips the junction."


def test_split_rst_ignores_non_headings():
    text = (
        "Introductory text.\n\n"
        "# Plain text\n\n"
        "Long title\n----\n\n"
        "An example::\n\n"
        "    Indented title\n    ^^^^^^^^^^^^^^\n\n"
        "-----\n\n"
        "Mixed\n=~=~=\n\n"
        "Title\n======   \n\n"
        "Child\n-----"
    )
    secs = split_sections("doc.RST", text)
    assert [(s.heading, s.start_line, s.end_line) for s in secs] == [
        ("", 1, 17),
        ("Title", 18, 20),
        ("Title > Child", 21, 22),
    ]
    assert secs[0].text == "\n".join(text.splitlines()[:17]).strip()
    assert secs[-1].text == ""


def test_setext_underline_is_a_heading_in_markdown():
    secs = split_sections("doc.md", "Title\n=====\n\n# Markdown\nContent")
    assert [s.heading for s in secs] == ["Title", "Markdown"]
    assert (secs[0].start_line, secs[0].end_line, secs[0].text) == (1, 3, "")
    assert secs[1].text == "Content"


def test_setext_underline_is_not_a_heading_in_txt():
    secs = split_sections("doc.txt", "Title\n=====\n\n# Markdown\nContent")
    assert [s.heading for s in secs] == ["", "Markdown"]
    assert secs[0].text == "Title\n====="


def test_iter_docs_filters(tmp_path):
    (tmp_path / "a.md").write_text("# A")
    (tmp_path / "b.py").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "c.md").write_text("x")
    (tmp_path / ".hidden").mkdir()
    (tmp_path / ".hidden" / "d.md").write_text("x")
    (tmp_path / "e.rst").write_text("x")
    (tmp_path / "pkg.egg-info").mkdir()
    (tmp_path / "pkg.egg-info" / "SOURCES.txt").write_text("x")
    assert iter_docs(tmp_path) == ["a.md", "e.rst"]
    assert iter_docs(tmp_path, exclude=["e.*"]) == ["a.md"]


def test_search_ranks_the_right_section():
    idx = DocsIndex(EXAMPLES)
    top = idx.search("how do I rotate api keys")[0][1]
    assert top.path == "guides/authentication.md" and top.heading == "Authentication > Rotating keys"
    assert idx.search("429 retry")[0][1].path == "guides/rate-limits.md"
    assert idx.search("ACME_TIMEOUT")[0][1].heading == "Acme Widgets docs > Configuration"


def test_search_prefers_heading_match_over_body_mentions(tmp_path):
    (tmp_path / "a-overview.md").write_text(
        "# Account overview\n"
        "Rotate access keys during maintenance. Operators can rotate access keys "
        "after a staff change or when a service moves across environments.\n",
        encoding="utf-8",
    )
    (tmp_path / "z-guide.md").write_text(
        "# Rotate access keys\n"
        "Create a replacement credential before revoking the old one.\n",
        encoding="utf-8",
    )

    results = DocsIndex(tmp_path).search("rotate access keys")

    assert [(section.path, section.heading) for _, section in results] == [
        ("z-guide.md", "Rotate access keys"),
        ("a-overview.md", "Account overview"),
    ]


def test_search_path_glob_and_no_match():
    idx = DocsIndex(EXAMPLES)
    assert all(s.path.startswith("guides/") for _, s in idx.search("api", 10, "guides/*"))
    assert idx.search("zzzz-nothing") == []
    assert idx.search("the and of") == []  # only stopwords


def test_index_refreshes_on_change(tmp_path):
    doc = tmp_path / "a.md"
    doc.write_text("# A\napples\n")
    idx = DocsIndex(tmp_path)
    assert idx.search("bananas") == []
    doc.write_text("# A\nbananas\n")
    os.utime(doc, ns=(time.time_ns() + 10**9, time.time_ns() + 10**9))
    assert idx.search("bananas")
    (tmp_path / "b.md").write_text("# B\ncherries\n")
    assert idx.search("cherries")[0][1].path == "b.md"
    assert idx.refresh() is False


def test_read_whole_doc_and_section():
    idx = DocsIndex(EXAMPLES)
    assert idx.read("guides/rate-limits.md").startswith("# Rate limits")
    sec = idx.read("guides/authentication.md", "OAuth")
    assert sec.startswith("## OAuth") and "Rotate" not in sec
    assert idx.read("guides/authentication.md", "Authentication > API keys").startswith("## API keys")


def test_read_errors():
    idx = DocsIndex(EXAMPLES)
    with pytest.raises(DocsError):
        idx.read("../../etc/passwd")
    with pytest.raises(DocsError):
        idx.read("missing.md")
    with pytest.raises(DocsError):
        idx.read("README.md", "No Such Heading")


def test_symlink_outside_root_is_not_readable(tmp_path, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "secret.md").write_text("# secret")
    (tmp_path / "link").symlink_to(outside)
    idx = DocsIndex(tmp_path)
    with pytest.raises(DocsError):
        idx.read("link/secret.md")


def test_bad_root():
    with pytest.raises(DocsError):
        DocsIndex(Path("/definitely/not/here"))


def test_snippet_centers_on_term():
    sec = split_sections("x.md", "# T\n" + "filler " * 100 + "needle here")[0]
    assert "needle" in snippet(sec, "needle")

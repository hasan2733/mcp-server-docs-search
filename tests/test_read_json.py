import json

from docs_search.cli import main


def test_read_format_json_whole_doc_and_heading(tmp_path, capsys):
    doc = tmp_path / "guide.md"
    doc.write_text("# Intro\n\nHello.\n\n## Details\n\nMore info.\n", encoding="utf-8")

    assert main(["read", "guide.md", "--root", str(tmp_path), "--format", "json"]) == 0
    whole = json.loads(capsys.readouterr().out)
    assert whole == {
        "path": "guide.md",
        "heading": None,
        "start_line": 1,
        "end_line": 7,
        "text": "# Intro\n\nHello.\n\n## Details\n\nMore info.\n",
    }

    assert main(["read", "guide.md", "--root", str(tmp_path), "--heading", "Details", "--format", "json"]) == 0
    sec = json.loads(capsys.readouterr().out)
    assert sec == {
        "path": "guide.md",
        "heading": "Intro > Details",
        "start_line": 5,
        "end_line": 7,
        "text": "## Details\n\nMore info.",
    }

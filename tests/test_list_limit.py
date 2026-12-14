import json

import pytest

from docs_search.cli import main


def _docs(tmp_path, names=("a.md", "b.md", "c.md")):
    for name in names:
        (tmp_path / name).write_text(f"# {name} title\nText for {name}.\n")
    return tmp_path


def test_list_limit_keeps_the_first_docs_and_their_headings(tmp_path, capsys):
    root = _docs(tmp_path)

    assert main(["list", "--root", str(root), "--format", "json"]) == 0
    everything = json.loads(capsys.readouterr().out)
    assert main(["list", "--root", str(root), "--format", "json", "--limit", "2"]) == 0
    limited = json.loads(capsys.readouterr().out)

    assert limited == everything[:2]
    assert limited[0]["headings"] == ["a.md title"]


def test_list_limit_truncates_the_text_output(tmp_path, capsys):
    root = _docs(tmp_path)

    assert main(["list", "--root", str(root), "--limit", "1"]) == 0
    out = capsys.readouterr().out

    assert "a.md" in out and "b.md" not in out and "c.md" not in out


def test_list_limit_applies_after_path_glob(tmp_path, capsys):
    (tmp_path / "guides").mkdir()
    (tmp_path / "other").mkdir()
    _docs(tmp_path / "guides", ("one.md", "two.md"))
    _docs(tmp_path / "other", ("three.md",))

    assert main(
        ["list", "--root", str(tmp_path), "--format", "json",
         "--path-glob", "guides/*", "--limit", "1"]
    ) == 0  # fmt: skip
    listed = json.loads(capsys.readouterr().out)

    assert [doc["path"] for doc in listed] == ["guides/one.md"]


def test_list_without_a_limit_prints_every_doc(tmp_path, capsys):
    root = _docs(tmp_path)

    assert main(["list", "--root", str(root), "--format", "json"]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 3


@pytest.mark.parametrize("value", ["0", "-1", "1.5", "nope"])
def test_list_limit_rejects_values_that_are_not_positive_integers(tmp_path, capsys, value):
    root = _docs(tmp_path)

    with pytest.raises(SystemExit) as raised:
        main(["list", "--root", str(root), "--limit", value])

    assert raised.value.code == 2
    assert "positive integer" in capsys.readouterr().err

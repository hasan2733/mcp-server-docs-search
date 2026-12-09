import json
from pathlib import Path

import pytest

from docs_search.cli import main
from docs_search.index import DocsIndex
from docs_search.server import TOOLS, call_tool

EXAMPLES = Path(__file__).resolve().parent.parent / 'examples' / 'docs'


def test_example_index_statistics_are_stable():
    assert DocsIndex(EXAMPLES).stats() == {'documents': 4, 'sections': 14, 'characters': 927}


def test_empty_tree_has_zero_statistics(tmp_path):
    assert DocsIndex(tmp_path).stats() == {'documents': 0, 'sections': 0, 'characters': 0}


def test_stats_counts_unicode_characters_in_stored_sections(tmp_path):
    (tmp_path / 'guide.md').write_text('# Guide\ncafé🙂\n', encoding='utf-8')
    (tmp_path / 'blank.md').write_text('', encoding='utf-8')
    assert DocsIndex(tmp_path).stats() == {'documents': 2, 'sections': 1, 'characters': 5}


def test_stats_refresh_after_add_change_and_delete(tmp_path):
    index = DocsIndex(tmp_path)
    doc = tmp_path / 'guide.md'
    doc.write_text('# Guide\none\n', encoding='utf-8')
    assert index.stats() == {'documents': 1, 'sections': 1, 'characters': 3}
    doc.write_text('# Guide\nlonger\n## Next\ntwo\n', encoding='utf-8')
    assert index.stats() == {'documents': 1, 'sections': 2, 'characters': 9}
    doc.unlink()
    assert index.stats() == {'documents': 0, 'sections': 0, 'characters': 0}


@pytest.mark.parametrize('single_file', [False, True])
def test_stats_honors_selected_root_and_exclude(tmp_path, single_file):
    selected = tmp_path / 'guide.md'
    selected.write_text('# Guide\nhello\n', encoding='utf-8')
    (tmp_path / 'other.md').write_text('# Other\nworld\n', encoding='utf-8')
    root = selected if single_file else tmp_path
    excluded = ['guide.md'] if single_file else ['other.md']
    expected = {'documents': 0, 'sections': 0, 'characters': 0} if single_file else {'documents': 1, 'sections': 1, 'characters': 5}
    assert DocsIndex(root, excluded).stats() == expected


def test_cli_stats_text_and_json(capsys):
    assert main(['stats', '--root', str(EXAMPLES)]) == 0
    assert capsys.readouterr().out == 'Documents: 4\nSections: 14\nCharacters: 927\n'
    assert main(['stats', '--root', str(EXAMPLES), '--format', 'json']) == 0
    assert json.loads(capsys.readouterr().out) == {'documents': 4, 'sections': 14, 'characters': 927}


def test_cli_empty_excluded_index_is_success(tmp_path, capsys):
    (tmp_path / 'guide.md').write_text('hello', encoding='utf-8')
    assert main(['stats', '--root', str(tmp_path), '--exclude', '*', '--format', 'json']) == 0
    assert json.loads(capsys.readouterr().out) == {'documents': 0, 'sections': 0, 'characters': 0}


def test_mcp_stats_tool_returns_current_snapshot(tmp_path):
    index = DocsIndex(tmp_path)
    (tmp_path / 'guide.md').write_text('# Guide\nhello\n', encoding='utf-8')
    result = call_tool(index, 'index_stats', {})
    assert result['isError'] is False
    assert json.loads(result['content'][0]['text']) == {'documents': 1, 'sections': 1, 'characters': 5}
    assert 'index_stats' in {tool['name'] for tool in TOOLS}

import json

import pytest

from docs_search.cli import main
from docs_search.index import DocsIndex
from docs_search.server import call_tool


@pytest.fixture
def docs(tmp_path):
    for name, text in [('strong.md', '# Rotate keys\nRotate keys safely.'),
                       ('weak.md', '# Guide\nManage keys.'),
                       ('other.md', '# Reference\nKeys reference.')]:
        (tmp_path / name).write_text(text, encoding='utf-8')
    return tmp_path


@pytest.mark.parametrize('limit', [1, 10])
def test_total_is_before_pagination_and_hits_keep_scores_and_order(docs, limit):
    index = DocsIndex(docs)
    expected = index.search('keys', limit)
    hits, total = index.search_with_total('keys', limit)
    assert hits == expected
    assert len(hits) == min(limit, 3)
    assert total == 3


def test_total_respects_path_and_score_filters(docs):
    index = DocsIndex(docs)
    baseline = index.search('rotate keys', 50)
    threshold = (baseline[0][0] + baseline[1][0]) / 2
    hits, total = index.search_with_total('rotate keys', 1, min_score=threshold)
    assert hits == baseline[:1] and total == 1
    assert index.search_with_total('keys', 1, path_glob='weak*')[1] == 1
    assert index.search_with_total('keys', 1, path_glob='absent*') == ([], 0)
    assert index.search_with_total('keys', 1, min_score=1000000) == ([], 0)
    assert index.search_with_total('zzzz') == ([], 0)
    assert index.search_with_total('') == ([], 0)


@pytest.mark.parametrize(('query', 'limit', 'count', 'shown'), [('keys', 1, 3, 1), ('keys', 10, 3, 3), ('zzzz', 1, 0, 0)])
def test_cli_json_counts_matches_before_top_k(docs, capsys, query, limit, count, shown):
    assert main(['search', query, '--root', str(docs), '-k', str(limit), '--format', 'json']) == (0 if count else 1)
    value = json.loads(capsys.readouterr().out)
    assert value['total_hits'] == count
    assert len(value['hits']) == shown
    if shown:
        assert {'path', 'heading', 'start_line', 'end_line', 'score', 'snippet'} == value['hits'][0].keys()


def test_cli_text_reports_truncation(docs, capsys):
    assert main(['search', 'keys', '--root', str(docs), '-k', '1']) == 0
    assert capsys.readouterr().out.startswith('Showing 1 of 3 hits\n1. ')


@pytest.mark.parametrize(('query', 'limit', 'count', 'shown'), [('keys', 1, 3, 1), ('keys', 10, 3, 3), ('zzzz', 1, 0, 0)])
def test_mcp_counts_matches_without_changing_error_semantics(docs, query, limit, count, shown):
    result = call_tool(DocsIndex(docs), 'search_docs', {'query': query, 'top_k': limit})
    assert result['isError'] is False
    assert result['structuredContent']['total_hits'] == count
    text = result['content'][0]['text']
    assert text.startswith(f'Showing {shown} of {count} hits\n') if count else text == 'No matching sections.'


@pytest.mark.parametrize('args', [{'path_glob': 'weak*'}, {'min_score': 1000000}])
def test_cli_and_mcp_totals_apply_filters(docs, capsys, args):
    cli_args = ['search', 'keys', '--root', str(docs), '-k', '1', '--format', 'json']
    for key, value in args.items():
        cli_args.extend(['--' + key.replace('_', '-'), str(value)])
    expected = 1 if 'path_glob' in args else 0
    assert main(cli_args) == (0 if expected else 1)
    assert json.loads(capsys.readouterr().out)['total_hits'] == expected
    result = call_tool(DocsIndex(docs), 'search_docs', {'query': 'keys', 'top_k': 1, **args})
    assert result['structuredContent']['total_hits'] == expected


def test_empty_index_reports_zero_total(tmp_path):
    assert DocsIndex(tmp_path).search_with_total('keys') == ([], 0)


def test_count_and_hits_share_one_refresh(docs, monkeypatch):
    index = DocsIndex(docs)
    refresh = index.refresh
    calls = []

    def tracked_refresh():
        calls.append(True)
        refresh()

    monkeypatch.setattr(index, 'refresh', tracked_refresh)
    hits, total = index.search_with_total('keys', 1)
    assert len(hits) == 1 and total == 3
    assert len(calls) == 1

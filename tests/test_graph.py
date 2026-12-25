from unittest.mock import patch

from arxiv_client import ArxivPaper
from graph import build_graph, retrieve_papers


def make_paper(arxiv_id: str, title: str = "Paper") -> ArxivPaper:
    return ArxivPaper(
        title=title,
        authors=["Author One"],
        abstract="Abstract",
        published="2026-01-01T00:00:00Z",
        arxiv_id=arxiv_id,
        paper_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
    )


def test_retrieve_papers_merges_duplicates_across_queries():
    responses = {
        "query-a": [make_paper("2401.00001", "Paper A1"), make_paper("2401.00002", "Paper A2")],
        "query-b": [make_paper("2401.00002", "Paper B duplicate"), make_paper("2401.00003", "Paper B3")],
    }

    def fake_search_arxiv(query: str, max_results: int = 5):
        assert max_results == 3
        return responses[query]

    with patch("graph.search_arxiv", side_effect=fake_search_arxiv) as mock_search:
        result = retrieve_papers({"queries": ["query-a", "query-b"], "max_results_per_query": 3})

    assert [p.arxiv_id for p in result["papers"]] == ["2401.00001", "2401.00002", "2401.00003"]
    assert result["papers"][1].title == "Paper A2"  # first-seen paper preserved
    assert mock_search.call_count == 2


def test_compiled_graph_returns_merged_papers():
    responses = {
        "q1": [make_paper("1"), make_paper("2")],
        "q2": [make_paper("2"), make_paper("3")],
    }

    def fake_search_arxiv(query: str, max_results: int = 5):
        return responses[query]

    with patch("graph.search_arxiv", side_effect=fake_search_arxiv):
        app = build_graph()
        result = app.invoke({"queries": ["q1", "q2"], "max_results_per_query": 5})

    assert [p.arxiv_id for p in result["papers"]] == ["1", "2", "3"]

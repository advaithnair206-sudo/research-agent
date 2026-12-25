from unittest.mock import patch

from arxiv_client import ArxivPaper
from research_agent.agent.nodes.dedupe import dedupe_papers_node
from research_agent.agent.nodes.relevance import relevance_filter_node
from research_agent.agent.nodes.retrieve import retrieve_papers_node
from research_agent.storage import Storage


def make_arxiv_paper(arxiv_id: str, title: str, abstract: str) -> ArxivPaper:
    return ArxivPaper(
        title=title,
        authors=["A"],
        abstract=abstract,
        published="2026-01-01T00:00:00Z",
        arxiv_id=arxiv_id,
        paper_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=None,
    )


def test_retrieve_node_collects_multiple_queries():
    responses = {
        "q1": [make_arxiv_paper("1", "T1", "A1")],
        "q2": [make_arxiv_paper("2", "T2", "A2")],
    }

    def fake_search(query: str, max_results: int = 5):
        assert max_results == 2
        return responses[query]

    with patch("research_agent.agent.nodes.retrieve.search_arxiv", side_effect=fake_search):
        result = retrieve_papers_node({"queries": ["q1", "q2"], "max_results_per_query": 2})

    assert result["papers_retrieved"] == 2
    assert [p.arxiv_id for p in result["retrieved_papers"]] == ["1", "2"]


def test_dedupe_node_removes_in_run_and_seen_ids(tmp_path):
    store = Storage(tmp_path / "test.db")
    store.import_processed_ids_json(tmp_path / "none.json")  # no-op
    # Mark one ID as already processed by saving a record
    store.upsert_paper(Storage.paper_from_arxiv(make_arxiv_paper("seen", "Seen", "Already seen")))

    state = {
        "retrieved_papers": [
            make_arxiv_paper("seen", "Seen", "Already seen"),
            make_arxiv_paper("new1", "New 1", "New"),
            make_arxiv_paper("new1", "New 1 dup", "New dup"),
            make_arxiv_paper("new2", "New 2", "New"),
        ],
        "storage": store,
    }
    result = dedupe_papers_node(state)

    assert [p.arxiv_id for p in result["deduped_papers"]] == ["new1", "new2"]
    assert result["duplicates_removed"] == 2


def test_relevance_filter_scores_and_selects():
    papers = [
        make_arxiv_paper("1", "Vision-Language-Action Model for Robots", "A VLA model for robot manipulation"),
        make_arxiv_paper("2", "Cooking Recipes", "How to bake bread and cook pasta"),
    ]
    result = relevance_filter_node(
        {
            "deduped_papers": papers,
            "topics": ["Vision-Language-Action Models", "Robot Manipulation"],
            "relevance_threshold": 0.2,
            "top_papers_per_run": 10,
        }
    )

    assert len(result["relevant_papers"]) == 1
    assert result["relevant_papers"][0].arxiv_id == "1"
    assert result["papers_selected"] == 1

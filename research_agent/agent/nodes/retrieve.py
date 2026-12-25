from __future__ import annotations

from arxiv_client import ArxivPaper, search_arxiv
from research_agent.agent.state import AgentState


def retrieve_papers_node(state: AgentState) -> dict:
    """Retrieve papers from arXiv for all configured queries."""
    queries = state.get("queries", [])
    max_results = int(state.get("max_results_per_query", 5))
    errors = list(state.get("errors", []))
    papers: list[ArxivPaper] = []

    for query in queries:
        try:
            papers.extend(search_arxiv(query, max_results=max_results))
        except Exception as exc:  # noqa: BLE001 - keep run going per query
            errors.append(f"retrieve[{query}]: {exc}")

    return {
        "retrieved_papers": papers,
        "papers_retrieved": len(papers),
        "errors": errors,
    }

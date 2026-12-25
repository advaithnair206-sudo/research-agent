"""Compatibility retrieval graph (Phase 1).

This module preserves the original simple retrieval API used by existing tests
and scripts, while the full modular agent lives in `research_agent/`.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from arxiv_client import ArxivPaper, search_arxiv


class AgentState(TypedDict, total=False):
    """State for the paper retrieval pipeline."""

    queries: list[str]
    max_results_per_query: int
    papers: list[ArxivPaper]


def retrieve_papers(state: AgentState) -> dict[str, list[ArxivPaper]]:
    """Fetch papers for each query and merge duplicates by arXiv ID."""
    queries = state.get("queries", [])
    max_results = state.get("max_results_per_query", 5)

    seen_ids: set[str] = set()
    merged_papers: list[ArxivPaper] = []

    for query in queries:
        results = search_arxiv(query, max_results=max_results)
        for paper in results:
            if paper.arxiv_id in seen_ids:
                continue
            seen_ids.add(paper.arxiv_id)
            merged_papers.append(paper)

    return {"papers": merged_papers}


def build_graph():
    """Build and compile the simple retrieval graph (backward-compatible)."""
    graph = StateGraph(AgentState)
    graph.add_node("retrieve_papers", retrieve_papers)
    graph.add_edge(START, "retrieve_papers")
    graph.add_edge("retrieve_papers", END)
    return graph.compile()


# Backward-compatible compiled simple graph.
app = build_graph()


def build_full_agent_graph():
    """Build the full modular research agent graph (lazy import)."""
    from research_agent.agent.graph import build_research_graph

    return build_research_graph()


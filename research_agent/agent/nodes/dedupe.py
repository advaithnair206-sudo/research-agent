from __future__ import annotations

from arxiv_client import ArxivPaper
from research_agent.agent.state import AgentState


def dedupe_papers_node(state: AgentState) -> dict:
    """Remove duplicates within the run and against persistent storage."""
    retrieved: list[ArxivPaper] = state.get("retrieved_papers", [])
    storage = state.get("storage")
    processed_ids: set[str] = set()
    if storage is not None and hasattr(storage, "get_processed_ids"):
        try:
            processed_ids = set(storage.get_processed_ids())
        except Exception:
            processed_ids = set()

    seen: set[str] = set(processed_ids)
    deduped: list[ArxivPaper] = []
    duplicates = 0

    for paper in retrieved:
        if paper.arxiv_id in seen:
            duplicates += 1
            continue
        seen.add(paper.arxiv_id)
        deduped.append(paper)

    return {
        "deduped_papers": deduped,
        "duplicates_removed": duplicates,
    }

from __future__ import annotations

from research_agent.agent.state import AgentState


def persist_papers_node(state: AgentState) -> dict:
    """Persist summarized papers to SQLite storage."""
    storage = state.get("storage")
    papers = state.get("summarized_papers", [])
    errors = list(state.get("errors", []))
    saved = 0

    if storage is None:
        errors.append("persist: storage not configured")
        return {"persisted_papers": [], "papers_saved": 0, "errors": errors}

    for paper in papers:
        try:
            if storage.upsert_paper(paper):
                saved += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(f"persist[{paper.arxiv_id}]: {exc}")

    return {
        "persisted_papers": papers,
        "papers_saved": saved,
        "errors": errors,
    }

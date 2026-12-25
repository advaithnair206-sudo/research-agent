from __future__ import annotations

from research_agent.agent.state import AgentState
from research_agent.llm import LLMClient
from research_agent.models import PaperRecord


def summarize_papers_node(state: AgentState) -> dict:
    """Summarize selected papers using configured LLM with heuristic fallback."""
    papers: list[PaperRecord] = state.get("relevant_papers", [])
    topics: list[str] = state.get("topics", [])
    llm = state.get("llm")
    errors = list(state.get("errors", []))

    if llm is None or not isinstance(llm, LLMClient):
        # Should not happen in normal runs; keep safe fallback.
        llm = LLMClient(getattr(state.get("settings"), "__dict__", object()))  # type: ignore[arg-type]

    summarized: list[PaperRecord] = []
    for paper in papers:
        try:
            result = llm.summarize_paper(paper, topics)
            paper.summary = result.summary
            if result.error:
                errors.append(f"summarize[{paper.arxiv_id}]: {result.error}")
            summarized.append(paper)
        except Exception as exc:  # noqa: BLE001 - per-paper failure should not stop run
            errors.append(f"summarize[{paper.arxiv_id}]: {exc}")

    return {
        "summarized_papers": summarized,
        "errors": errors,
    }

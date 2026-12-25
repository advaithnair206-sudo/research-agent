from __future__ import annotations

from typing import TypedDict

from arxiv_client import ArxivPaper
from research_agent.models import AgentRunRecord, DigestRecord, PaperRecord


class AgentState(TypedDict, total=False):
    """Typed state shared across LangGraph nodes."""

    # inputs / config
    trigger: str
    topics: list[str]
    max_results_per_query: int
    relevance_threshold: float
    top_papers_per_run: int

    # runtime dependencies (injected by service)
    storage: object
    llm: object
    settings: object

    # workflow data
    queries: list[str]
    retrieved_papers: list[ArxivPaper]
    deduped_papers: list[ArxivPaper]
    relevant_papers: list[PaperRecord]
    summarized_papers: list[PaperRecord]
    persisted_papers: list[PaperRecord]
    digest: DigestRecord | None
    run_record: AgentRunRecord | None

    # metrics / observability
    papers_retrieved: int
    duplicates_removed: int
    papers_selected: int
    papers_saved: int
    digests_created: int
    errors: list[str]

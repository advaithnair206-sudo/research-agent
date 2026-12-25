from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class PaperSummary(BaseModel):
    research_problem: str = ""
    proposed_approach: str = ""
    key_contributions: list[str] = Field(default_factory=list)
    methodology: str = ""
    experimental_findings: str = ""
    limitations: str = ""
    relevance_explanation: str = ""
    short_summary: str = ""
    summary_source: Literal["llm", "heuristic"] = "heuristic"


class PaperRecord(BaseModel):
    arxiv_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str = ""
    published: str = ""
    paper_url: str = ""
    pdf_url: str | None = None
    categories: list[str] = Field(default_factory=list)
    relevance_score: float = 0.0
    matched_topics: list[str] = Field(default_factory=list)
    summary: PaperSummary = Field(default_factory=PaperSummary)
    discovered_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    is_saved: bool = False


class AgentRunRecord(BaseModel):
    id: int | None = None
    started_at: str
    completed_at: str | None = None
    status: Literal["running", "completed", "failed"] = "running"
    trigger: str = "manual"
    papers_retrieved: int = 0
    duplicates_removed: int = 0
    papers_selected: int = 0
    papers_saved: int = 0
    digests_created: int = 0
    error_message: str | None = None


class DigestRecord(BaseModel):
    id: int | None = None
    created_at: str
    title: str
    content: str
    paper_count: int = 0
    run_id: int | None = None

from __future__ import annotations

from datetime import datetime, timezone

from research_agent.agent.state import AgentState
from research_agent.models import DigestRecord, PaperRecord


def _paper_bullet(paper: PaperRecord) -> str:
    topics = ", ".join(paper.matched_topics[:3]) if paper.matched_topics else "n/a"
    contrib = paper.summary.key_contributions[0] if paper.summary.key_contributions else "See summary"
    return (
        f"- {paper.title} ({paper.arxiv_id})\n"
        f"  - Relevance: {paper.relevance_score:.2f} | Topics: {topics}\n"
        f"  - Contribution: {contrib}\n"
        f"  - Why it matters: {paper.summary.relevance_explanation or paper.summary.short_summary}\n"
        f"  - Link: {paper.paper_url}"
    )


def generate_digest_node(state: AgentState) -> dict:
    """Generate a structured research digest for the run."""
    papers: list[PaperRecord] = state.get("persisted_papers", []) or state.get("summarized_papers", [])
    run_record = state.get("run_record")
    errors = list(state.get("errors", []))
    now = datetime.now(timezone.utc)
    title = f"Research Digest - {now.strftime('%Y-%m-%d %H:%M UTC')}"

    if not papers:
        content = (
            f"# {title}\n\n"
            "No new relevant papers were selected in this run.\n\n"
            f"- Retrieved: {state.get('papers_retrieved', 0)}\n"
            f"- Duplicates removed: {state.get('duplicates_removed', 0)}\n"
            f"- Selected: {state.get('papers_selected', 0)}\n"
        )
        digest = DigestRecord(
            created_at=now.isoformat(),
            title=title,
            content=content,
            paper_count=0,
            run_id=getattr(run_record, "id", None),
        )
        return {"digest": digest, "digests_created": 1}

    top = papers[:5]
    lines = [
        f"# {title}",
        "",
        "## Run Summary",
        f"- Retrieved: {state.get('papers_retrieved', 0)}",
        f"- Duplicates removed: {state.get('duplicates_removed', 0)}",
        f"- Relevant papers selected: {len(papers)}",
        f"- New papers saved: {state.get('papers_saved', 0)}",
        "",
        "## Most Relevant Papers",
    ]
    for paper in top:
        lines.append(_paper_bullet(paper))

    lines.extend(["", "## Key Developments (from selected papers)"])
    for paper in top[:3]:
        lines.append(f"- {paper.title}: {paper.summary.short_summary or paper.summary.research_problem}")

    if errors:
        lines.extend(["", "## Notes / Errors", *[f"- {e}" for e in errors[:10]]])

    digest = DigestRecord(
        created_at=now.isoformat(),
        title=title,
        content="\n".join(lines),
        paper_count=len(papers),
        run_id=getattr(run_record, "id", None),
    )
    return {"digest": digest, "digests_created": 1}

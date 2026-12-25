from __future__ import annotations

from research_agent.agent.state import AgentState
from research_agent.config import TOPIC_KEYWORDS
from research_agent.storage import Storage


def _score_paper(title: str, abstract: str, topics: list[str]) -> tuple[float, list[str]]:
    text = f"{title}\n{abstract}".lower()
    matched: list[str] = []
    score = 0.0

    for topic in topics:
        topic_lower = topic.lower()
        keywords = [topic_lower] + [k.lower() for k in TOPIC_KEYWORDS.get(topic, [])]
        topic_hits = 0
        for kw in keywords:
            if kw and kw in text:
                topic_hits += 1
        if topic_hits > 0:
            matched.append(topic)
            # Diminishing returns per topic; title matches are naturally included in text
            score += min(1.0, 0.35 + 0.15 * (topic_hits - 1))

    # Normalize softly so multiple topic matches can exceed 1.0 but stay bounded
    normalized = min(1.0, score / 2.0) if score > 0 else 0.0
    # Small boost for exact topic phrase in title
    title_lower = title.lower()
    if any(t.lower() in title_lower for t in topics):
        normalized = min(1.0, normalized + 0.1)
    return round(normalized, 4), matched


def relevance_filter_node(state: AgentState) -> dict:
    """Score and filter papers by configured research interests."""
    deduped = state.get("deduped_papers", [])
    topics = state.get("topics", [])
    threshold = float(state.get("relevance_threshold", 0.25))
    top_n = int(state.get("top_papers_per_run", 10))

    relevant = []
    for paper in deduped:
        record = Storage.paper_from_arxiv(paper)
        score, matched = _score_paper(record.title, record.abstract, topics)
        record.relevance_score = score
        record.matched_topics = matched
        if score >= threshold and matched:
            relevant.append(record)

    relevant.sort(key=lambda p: (p.relevance_score, p.published), reverse=True)
    selected = relevant[:top_n] if top_n > 0 else relevant

    return {
        "relevant_papers": selected,
        "papers_selected": len(selected),
    }

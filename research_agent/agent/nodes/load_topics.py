from __future__ import annotations

from research_agent.agent.state import AgentState
from research_agent.config import TOPIC_KEYWORDS


def load_research_topics(state: AgentState) -> dict:
    """Load/normalize research topics and derive search queries."""
    topics = [t.strip() for t in state.get("topics", []) if t and t.strip()]
    if not topics:
        topics = []

    queries: list[str] = []
    seen: set[str] = set()
    for topic in topics:
        candidates = [topic] + TOPIC_KEYWORDS.get(topic, [])[:2]
        for query in candidates:
            q = query.strip()
            key = q.lower()
            if not q or key in seen:
                continue
            seen.add(key)
            queries.append(q)

    return {
        "topics": topics,
        "queries": queries,
        "errors": list(state.get("errors", [])),
    }

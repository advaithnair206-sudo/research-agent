from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from research_agent.agent.nodes.dedupe import dedupe_papers_node
from research_agent.agent.nodes.digest import generate_digest_node
from research_agent.agent.nodes.load_topics import load_research_topics
from research_agent.agent.nodes.persist import persist_papers_node
from research_agent.agent.nodes.relevance import relevance_filter_node
from research_agent.agent.nodes.retrieve import retrieve_papers_node
from research_agent.agent.nodes.summarize import summarize_papers_node
from research_agent.agent.state import AgentState


def build_research_graph():
    """Build the full research agent workflow."""
    graph = StateGraph(AgentState)
    graph.add_node("load_topics", load_research_topics)
    graph.add_node("retrieve_papers", retrieve_papers_node)
    graph.add_node("dedupe_papers", dedupe_papers_node)
    graph.add_node("filter_relevance", relevance_filter_node)
    graph.add_node("summarize_papers", summarize_papers_node)
    graph.add_node("persist_papers", persist_papers_node)
    graph.add_node("generate_digest", generate_digest_node)

    graph.add_edge(START, "load_topics")
    graph.add_edge("load_topics", "retrieve_papers")
    graph.add_edge("retrieve_papers", "dedupe_papers")
    graph.add_edge("dedupe_papers", "filter_relevance")
    graph.add_edge("filter_relevance", "summarize_papers")
    graph.add_edge("summarize_papers", "persist_papers")
    graph.add_edge("persist_papers", "generate_digest")
    graph.add_edge("generate_digest", END)
    return graph.compile()


app = build_research_graph()

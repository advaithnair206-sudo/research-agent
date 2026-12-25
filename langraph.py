import os
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field


# --------------------------------
# 1. DATA MODELS / STATE
# --------------------------------


class ResearchClassification(BaseModel):
    category: Literal["physical_ai", "pure_ai", "robotics"]
    reasoning: str = Field(description="Brief explanation for the classification")


class ResearchState(TypedDict):
    query: str
    category: str


# --------------------------------
# 2. RUNTIME SETUP (LAZY)
# --------------------------------

classifier = None


def get_classifier():
    """Initialize and return the structured-output classifier at runtime."""
    global classifier
    if classifier is not None:
        return classifier

    load_dotenv("/home/advaith/Projects/langchain-learning/.env")
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY not found in environment")

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=api_key,
        temperature=0,
    )
    classifier = llm.with_structured_output(ResearchClassification)
    return classifier


# --------------------------------
# 3. NODES
# --------------------------------


def input_node(state: ResearchState):
    print("\n[INPUT NODE]")
    print("Received query:", state["query"])
    return {}


def research_node(state: ResearchState):
    print("\n[RESEARCH NODE]")

    query = state["query"]
    result = get_classifier().invoke(
        [
            (
                "system",
                """
            You are a research classification assistant.

            Classify the user's research query into exactly one category.

            Categories:

            1. physical_ai:
               Embodied AI, VLA models, world models,
               learning-based control and physical intelligence.

            2. pure_ai:
               LLMs, transformers, deep learning,
               generative AI and machine learning.

            3. robotics:
               SLAM, motion planning, kinematics,
               robot control, manipulation and navigation.

            If categories overlap, select the category
            most central to the research query.
            """,
            ),
            ("human", query),
        ]
    )

    print("Identified category:", result.category)
    print("Reasoning:", result.reasoning)

    return {"category": result.category}


def physical_ai_node(state: ResearchState):
    print("\n[PHYSICAL AI NODE]")
    print("Researching:", state["query"])
    return {}


def pure_ai_node(state: ResearchState):
    print("\n[PURE AI NODE]")
    print("Researching:", state["query"])
    return {}


def robotics_node(state: ResearchState):
    print("\n[ROBOTICS NODE]")
    print("Researching:", state["query"])
    return {}


# --------------------------------
# 4. CONDITIONAL ROUTING
# --------------------------------


def route_research(state: ResearchState):
    category = state["category"]

    if category == "physical_ai":
        return "physical_ai"
    if category == "pure_ai":
        return "pure_ai"
    if category == "robotics":
        return "robotics"
    raise ValueError(f"Unknown category: {category}")


# --------------------------------
# 5. BUILD / COMPILE
# --------------------------------


def build_graph():
    graph = StateGraph(ResearchState)

    # Register nodes
    graph.add_node("input", input_node)
    graph.add_node("research", research_node)
    graph.add_node("physical_ai", physical_ai_node)
    graph.add_node("pure_ai", pure_ai_node)
    graph.add_node("robotics", robotics_node)

    # Define connections
    graph.add_edge(START, "input")
    graph.add_edge("input", "research")

    # Conditional branching
    graph.add_conditional_edges(
        "research",
        route_research,
        {
            "physical_ai": "physical_ai",
            "pure_ai": "pure_ai",
            "robotics": "robotics",
        },
    )

    # Destination nodes
    graph.add_edge("physical_ai", END)
    graph.add_edge("pure_ai", END)
    graph.add_edge("robotics", END)

    return graph.compile()


app = build_graph()


# --------------------------------
# 6. EXECUTE (CLI ONLY)
# --------------------------------


def main() -> None:
    result = app.invoke(
        {
            "query": "Latest developments in Vision Language Action models",
            "category": "",
        }
    )

    print("\nFinal State:")
    print(result)


if __name__ == "__main__":
    main()

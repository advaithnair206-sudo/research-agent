from graph import app


def main() -> None:
    """Run the retrieval pipeline with sample queries."""
    initial_state = {
        "queries": [
            "vision language action models robotics",
            "embodied AI robot learning",
        ],
        "max_results_per_query": 3,
    }

    result = app.invoke(initial_state)
    papers = result.get("papers", [])

    print(f"Retrieved {len(papers)} unique papers\n")
    for index, paper in enumerate(papers, start=1):
        print(f"{index}. {paper.title}")
        print(f"   arXiv ID: {paper.arxiv_id}")
        print(f"   Published: {paper.published}")
        print(f"   URL: {paper.paper_url}")
        print(f"   PDF: {paper.pdf_url}")
        print()


if __name__ == "__main__":
    main()

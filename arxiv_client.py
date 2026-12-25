import requests
import feedparser
from pydantic import BaseModel, Field
import json
from pathlib import Path
# arXiv API endpoint
BASE_URL = "https://export.arxiv.org/api/query"
PROCESSED_FILE = Path(__file__).with_name("processed_papers.json")
# 1. Define the structure of a research paper
class ArxivPaper(BaseModel):
    title: str = Field(description="Title of the research paper")
    authors: list[str] = Field(description="Authors of the research paper")
    abstract: str = Field(description="Abstract describing the research")
    published: str = Field(description="Publication date")
    arxiv_id: str = Field(description="Unique arXiv identifier")
    paper_url: str = Field(description="URL of the research paper")
    pdf_url: str | None = Field(
        default=None,
        description="PDF download URL, when available",
    )
def load_processed_ids() -> set[str]:

    if not PROCESSED_FILE.exists():
        return set()

    with open(PROCESSED_FILE, "r") as file:
        data = json.load(file)

    return set(data.get("processed_ids", [])
    )
def filter_new_papers(
    papers: list[ArxivPaper],
    processed_ids: set[str]
) -> list[ArxivPaper]:

    new_papers = [
        paper for paper in papers
        if paper.arxiv_id not in processed_ids
    ]

    return new_papers
def save_processed_ids(papers: list[ArxivPaper]):

    processed_ids = load_processed_ids()

    for paper in papers:
        processed_ids.add(paper.arxiv_id)

    data = {
        "processed_ids": sorted(processed_ids)
    }

    with open(PROCESSED_FILE, "w") as file:
        json.dump(data, file, indent=4)

# 2. Search arXiv and return validated paper objects
def search_arxiv(query: str, max_results: int = 5) -> list[ArxivPaper]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    response = requests.get(BASE_URL, params=params, timeout=30)
    response.raise_for_status()

    feed = feedparser.parse(response.text)

    if feed.bozo:
        raise ValueError(f"Could not parse arXiv response: {feed.bozo_exception}")

    papers: list[ArxivPaper] = []

    for entry in feed.entries:
        pdf_url = next(
            (
                link.href
                for link in entry.links
                if link.get("type") == "application/pdf"
            ),
            None,
        )

        paper = ArxivPaper(
            title=entry.title.strip(),
            authors=[author.name for author in entry.get("authors", [])],
            abstract=entry.summary.strip(),
            published=entry.published,
            arxiv_id=entry.id.rstrip("/").split("/")[-1],
            paper_url=entry.id,
            pdf_url=pdf_url,
        )

        papers.append(paper)

    return papers


# 3. Test the arXiv client when this file is run directly
if __name__ == "__main__":

    try:
        # Retrieve papers
        results = search_arxiv("robotics", 5)

        # Load previously processed IDs
        processed_ids = load_processed_ids()

        # Remove previously processed papers
        new_papers = filter_new_papers(results, processed_ids)

        print("Total retrieved:", len(results))
        print("New papers:", len(new_papers))

        for paper in new_papers:
            print("\nTITLE:", paper.title)
            print("AUTHORS:", paper.authors)
            print("ABSTRACT:", paper.abstract)
            print("ARXIV ID:", paper.arxiv_id)
            print("-" * 70)

        # IDs will be saved after successful processing.
        # For now, we haven't implemented that stage yet.

    except requests.RequestException as error:
        print(f"arXiv request failed: {error}")

    except Exception as error:
        print(f"Could not process arXiv results: {error}")
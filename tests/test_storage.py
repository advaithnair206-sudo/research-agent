from pathlib import Path

from research_agent.models import AgentRunRecord, DigestRecord, PaperRecord, PaperSummary
from research_agent.storage import Storage


def make_paper(arxiv_id: str, title: str = "Paper") -> PaperRecord:
    return PaperRecord(
        arxiv_id=arxiv_id,
        title=title,
        authors=["A"],
        abstract="abstract",
        published="2026-01-01T00:00:00Z",
        paper_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
        categories=["cs.AI"],
        relevance_score=0.9,
        matched_topics=["Physical AI"],
        summary=PaperSummary(short_summary="short", summary_source="heuristic"),
    )


def test_storage_save_and_dedupe(tmp_path: Path):
    db = tmp_path / "test.db"
    store = Storage(db)

    created1 = store.upsert_paper(make_paper("2401.00001"))
    created2 = store.upsert_paper(make_paper("2401.00001", title="Updated"))

    assert created1 is True
    assert created2 is False
    assert store.get_processed_ids() == {"2401.00001"}
    paper = store.get_paper("2401.00001")
    assert paper is not None
    assert paper.title == "Updated"


def test_storage_runs_and_digests(tmp_path: Path):
    store = Storage(tmp_path / "test.db")
    run_id = store.create_run(
        AgentRunRecord(started_at="2026-01-01T00:00:00Z", status="running", trigger="manual")
    )
    store.finish_run(run_id, completed_at="2026-01-01T00:10:00Z", status="completed", papers_retrieved=5)
    digest_id = store.save_digest(
        DigestRecord(
            created_at="2026-01-01T00:10:00Z",
            title="Digest",
            content="content",
            paper_count=2,
            run_id=run_id,
        )
    )

    assert run_id > 0
    assert digest_id > 0
    runs = store.list_runs()
    digests = store.list_digests()
    assert runs[0].status == "completed"
    assert digests[0].run_id == run_id

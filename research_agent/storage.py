from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from arxiv_client import ArxivPaper
from research_agent.models import AgentRunRecord, DigestRecord, PaperRecord, PaperSummary


class Storage:
    """SQLite-backed persistent storage for papers, runs, and digests."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS papers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    arxiv_id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    authors_json TEXT NOT NULL,
                    abstract TEXT NOT NULL,
                    published TEXT NOT NULL,
                    paper_url TEXT NOT NULL,
                    pdf_url TEXT,
                    categories_json TEXT NOT NULL,
                    relevance_score REAL NOT NULL DEFAULT 0,
                    matched_topics_json TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    discovered_at TEXT NOT NULL,
                    is_saved INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS agent_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    status TEXT NOT NULL,
                    trigger TEXT NOT NULL,
                    papers_retrieved INTEGER NOT NULL DEFAULT 0,
                    duplicates_removed INTEGER NOT NULL DEFAULT 0,
                    papers_selected INTEGER NOT NULL DEFAULT 0,
                    papers_saved INTEGER NOT NULL DEFAULT 0,
                    digests_created INTEGER NOT NULL DEFAULT 0,
                    error_message TEXT
                );

                CREATE TABLE IF NOT EXISTS digests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    paper_count INTEGER NOT NULL DEFAULT 0,
                    run_id INTEGER,
                    FOREIGN KEY(run_id) REFERENCES agent_runs(id)
                );

                CREATE INDEX IF NOT EXISTS idx_papers_discovered_at ON papers(discovered_at DESC);
                CREATE INDEX IF NOT EXISTS idx_papers_relevance ON papers(relevance_score DESC);
                CREATE INDEX IF NOT EXISTS idx_runs_started_at ON agent_runs(started_at DESC);
                """
            )

    def get_processed_ids(self) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT arxiv_id FROM papers").fetchall()
        return {row["arxiv_id"] for row in rows}

    def import_processed_ids_json(self, path: Path) -> int:
        """Import legacy processed_papers.json IDs as minimal seen records."""
        path = Path(path)
        if not path.exists():
            return 0
        try:
            data = json.loads(path.read_text())
        except Exception:
            return 0
        ids = data.get("processed_ids", []) if isinstance(data, dict) else []
        imported = 0
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            for arxiv_id in ids:
                if not isinstance(arxiv_id, str) or not arxiv_id.strip():
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO papers (
                        arxiv_id, title, authors_json, abstract, published, paper_url,
                        pdf_url, categories_json, relevance_score, matched_topics_json,
                        summary_json, discovered_at, is_saved
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        arxiv_id.strip(),
                        "(legacy processed record)",
                        json.dumps([]),
                        "",
                        "",
                        "",
                        None,
                        json.dumps([]),
                        0.0,
                        json.dumps([]),
                        json.dumps(PaperSummary().model_dump()),
                        now,
                        0,
                    ),
                )
                imported += cur.rowcount
        return imported

    def upsert_paper(self, paper: PaperRecord) -> bool:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM papers WHERE arxiv_id = ?", (paper.arxiv_id,)
            ).fetchone()
            payload = (
                paper.title,
                json.dumps(paper.authors),
                paper.abstract,
                paper.published,
                paper.paper_url,
                paper.pdf_url,
                json.dumps(paper.categories),
                float(paper.relevance_score),
                json.dumps(paper.matched_topics),
                json.dumps(paper.summary.model_dump()),
                paper.discovered_at,
                1 if paper.is_saved else 0,
                paper.arxiv_id,
            )
            if existing:
                conn.execute(
                    """
                    UPDATE papers SET
                        title=?, authors_json=?, abstract=?, published=?, paper_url=?, pdf_url=?,
                        categories_json=?, relevance_score=?, matched_topics_json=?, summary_json=?,
                        discovered_at=?, is_saved=?
                    WHERE arxiv_id=?
                    """,
                    payload,
                )
                return False
            conn.execute(
                """
                INSERT INTO papers (
                    title, authors_json, abstract, published, paper_url, pdf_url,
                    categories_json, relevance_score, matched_topics_json, summary_json,
                    discovered_at, is_saved, arxiv_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )
            return True

    def save_papers(self, papers: list[PaperRecord]) -> int:
        created = 0
        for paper in papers:
            if self.upsert_paper(paper):
                created += 1
        return created

    def list_papers(self, limit: int = 20, saved_only: bool = False) -> list[PaperRecord]:
        query = "SELECT * FROM papers"
        params: list[Any] = []
        if saved_only:
            query += " WHERE is_saved = 1"
        query += " ORDER BY discovered_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_paper(row) for row in rows]

    def get_paper(self, arxiv_id: str) -> PaperRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM papers WHERE arxiv_id = ?", (arxiv_id,)).fetchone()
        return self._row_to_paper(row) if row else None

    def mark_saved(self, arxiv_id: str, saved: bool = True) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE papers SET is_saved = ? WHERE arxiv_id = ?",
                (1 if saved else 0, arxiv_id),
            )
        return cur.rowcount > 0

    def create_run(self, run: AgentRunRecord) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO agent_runs (
                    started_at, completed_at, status, trigger, papers_retrieved,
                    duplicates_removed, papers_selected, papers_saved, digests_created, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.started_at,
                    run.completed_at,
                    run.status,
                    run.trigger,
                    run.papers_retrieved,
                    run.duplicates_removed,
                    run.papers_selected,
                    run.papers_saved,
                    run.digests_created,
                    run.error_message,
                ),
            )
            return int(cur.lastrowid)

    def finish_run(self, run_id: int, **fields: Any) -> None:
        if not fields:
            return
        keys = list(fields.keys())
        sets = ", ".join(f"{k} = ?" for k in keys)
        values = [fields[k] for k in keys] + [run_id]
        with self._connect() as conn:
            conn.execute(f"UPDATE agent_runs SET {sets} WHERE id = ?", values)

    def list_runs(self, limit: int = 20) -> list[AgentRunRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_runs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_run(row) for row in rows]

    def get_latest_run(self) -> AgentRunRecord | None:
        runs = self.list_runs(limit=1)
        return runs[0] if runs else None

    def save_digest(self, digest: DigestRecord) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO digests (created_at, title, content, paper_count, run_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (digest.created_at, digest.title, digest.content, digest.paper_count, digest.run_id),
            )
            return int(cur.lastrowid)

    def list_digests(self, limit: int = 20) -> list[DigestRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM digests ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_digest(row) for row in rows]

    def get_latest_digest(self) -> DigestRecord | None:
        digests = self.list_digests(limit=1)
        return digests[0] if digests else None

    def _row_to_paper(self, row: sqlite3.Row) -> PaperRecord:
        return PaperRecord(
            arxiv_id=row["arxiv_id"],
            title=row["title"],
            authors=json.loads(row["authors_json"]),
            abstract=row["abstract"],
            published=row["published"],
            paper_url=row["paper_url"],
            pdf_url=row["pdf_url"],
            categories=json.loads(row["categories_json"]),
            relevance_score=row["relevance_score"],
            matched_topics=json.loads(row["matched_topics_json"]),
            summary=PaperSummary.model_validate(json.loads(row["summary_json"])),
            discovered_at=row["discovered_at"],
            is_saved=bool(row["is_saved"]),
        )

    def _row_to_run(self, row: sqlite3.Row) -> AgentRunRecord:
        return AgentRunRecord(
            id=row["id"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            status=row["status"],
            trigger=row["trigger"],
            papers_retrieved=row["papers_retrieved"],
            duplicates_removed=row["duplicates_removed"],
            papers_selected=row["papers_selected"],
            papers_saved=row["papers_saved"],
            digests_created=row["digests_created"],
            error_message=row["error_message"],
        )

    def _row_to_digest(self, row: sqlite3.Row) -> DigestRecord:
        return DigestRecord(
            id=row["id"],
            created_at=row["created_at"],
            title=row["title"],
            content=row["content"],
            paper_count=row["paper_count"],
            run_id=row["run_id"],
        )

    @staticmethod
    def paper_from_arxiv(paper: ArxivPaper) -> PaperRecord:
        return PaperRecord(
            arxiv_id=paper.arxiv_id,
            title=paper.title,
            authors=paper.authors,
            abstract=paper.abstract,
            published=paper.published,
            paper_url=paper.paper_url,
            pdf_url=paper.pdf_url,
        )

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from research_agent.config import DEFAULT_TOPICS, TOPIC_KEYWORDS, Settings
from research_agent.service import AgentService


@lru_cache(maxsize=1)
def get_service() -> AgentService:
    """Single service instance per process (avoids duplicate DB/log setup on reload)."""
    return AgentService(Settings.from_env())


app = FastAPI(title="ResearchOS API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok"}


@app.get("/api/status")
def status() -> dict[str, Any]:
    return get_service().status()


@app.post("/api/run")
def run_agent() -> dict[str, Any]:
    result = get_service().run(trigger="api")
    if not result.get("ok") and "already running" in str(result.get("error", "")).lower():
        raise HTTPException(status_code=409, detail=result["error"])
    return result


@app.get("/api/papers")
def list_papers(limit: int = 20, saved_only: bool = False) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 200))
    papers = get_service().storage.list_papers(limit=limit, saved_only=saved_only)
    return [p.model_dump() for p in papers]


@app.get("/api/papers/{arxiv_id}")
def get_paper(arxiv_id: str) -> dict[str, Any]:
    paper = get_service().storage.get_paper(arxiv_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper.model_dump()


@app.post("/api/papers/{arxiv_id}/save")
def save_paper(arxiv_id: str) -> dict[str, Any]:
    updated = get_service().storage.mark_saved(arxiv_id, saved=True)
    if not updated:
        raise HTTPException(status_code=404, detail="Paper not found")
    return {"arxiv_id": arxiv_id, "is_saved": True}


@app.delete("/api/papers/{arxiv_id}/save")
def unsave_paper(arxiv_id: str) -> dict[str, Any]:
    updated = get_service().storage.mark_saved(arxiv_id, saved=False)
    if not updated:
        raise HTTPException(status_code=404, detail="Paper not found")
    return {"arxiv_id": arxiv_id, "is_saved": False}


@app.get("/api/digests")
def list_digests(limit: int = 10) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 100))
    return [d.model_dump() for d in get_service().storage.list_digests(limit=limit)]


@app.get("/api/runs")
def list_runs(limit: int = 20) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 100))
    return [r.model_dump() for r in get_service().storage.list_runs(limit=limit)]


@app.get("/api/topics")
def list_topics() -> list[dict[str, Any]]:
    topics = get_service().settings.research_topics
    return [
        {
            "name": topic,
            "keywords": TOPIC_KEYWORDS.get(topic, []),
            "source": "config" if topic in DEFAULT_TOPICS else "custom",
        }
        for topic in topics
    ]


# Serve a built frontend at / when frontend/dist exists (optional production convenience).
_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = _dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")

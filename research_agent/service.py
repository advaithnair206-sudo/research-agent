from __future__ import annotations

import logging
from datetime import datetime, timezone
from threading import Lock
from typing import Any

from research_agent.agent.graph import build_research_graph
from research_agent.config import Settings
from research_agent.llm import LLMClient
from research_agent.models import AgentRunRecord
from research_agent.storage import Storage


class AgentService:
    """Orchestrates agent runs, persistence, and status reporting."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()
        self.settings.ensure_dirs()
        self.storage = Storage(self.settings.db_path)
        self.llm = LLMClient(self.settings)
        self.graph = build_research_graph()
        self._run_lock = Lock()
        self._is_running = False
        self._setup_logging()
        # Import legacy processed IDs once (compatibility with existing file).
        imported = self.storage.import_processed_ids_json(self.settings.processed_ids_path)
        if imported:
            self.logger.info("Imported %s legacy processed IDs from %s", imported, self.settings.processed_ids_path)

    def _setup_logging(self) -> None:
        self.logger = logging.getLogger("research_agent")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        if not self.logger.handlers:
            fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
            fh = logging.FileHandler(self.settings.log_path, encoding="utf-8")
            fh.setFormatter(fmt)
            sh = logging.StreamHandler()
            sh.setFormatter(fmt)
            self.logger.addHandler(fh)
            self.logger.addHandler(sh)

    def status(self) -> dict[str, Any]:
        latest = self.storage.get_latest_run()
        return {
            "is_running": self._is_running,
            "latest_run": latest.model_dump() if latest else None,
            "db_path": str(self.settings.db_path),
            "schedule_hours": self.settings.schedule_hours,
            "llm_provider": self.settings.llm_provider,
            "llm_enabled": self.llm.enabled,
        }

    def run(self, trigger: str = "manual") -> dict[str, Any]:
        if not self._run_lock.acquire(blocking=False):
            return {"ok": False, "error": "Agent is already running"}

        self._is_running = True
        started = datetime.now(timezone.utc).isoformat()
        run_record = AgentRunRecord(started_at=started, status="running", trigger=trigger)
        run_id = self.storage.create_run(run_record)
        run_record.id = run_id
        self.logger.info("Agent run started (id=%s trigger=%s)", run_id, trigger)

        try:
            state = self.graph.invoke(
                {
                    "trigger": trigger,
                    "topics": list(self.settings.research_topics),
                    "max_results_per_query": self.settings.max_results_per_query,
                    "relevance_threshold": self.settings.relevance_threshold,
                    "top_papers_per_run": self.settings.top_papers_per_run,
                    "storage": self.storage,
                    "llm": self.llm,
                    "settings": self.settings,
                    "run_record": run_record,
                    "errors": [],
                }
            )

            digest = state.get("digest")
            if digest is not None:
                digest.run_id = run_id
                digest_id = self.storage.save_digest(digest)
                state["digest_id"] = digest_id

            completed = datetime.now(timezone.utc).isoformat()
            self.storage.finish_run(
                run_id,
                completed_at=completed,
                status="completed",
                papers_retrieved=int(state.get("papers_retrieved", 0)),
                duplicates_removed=int(state.get("duplicates_removed", 0)),
                papers_selected=int(state.get("papers_selected", 0)),
                papers_saved=int(state.get("papers_saved", 0)),
                digests_created=int(state.get("digests_created", 0)),
                error_message="; ".join(state.get("errors", [])[:5]) or None,
            )
            self.logger.info(
                "Agent run completed (id=%s retrieved=%s selected=%s saved=%s dupes=%s)",
                run_id,
                state.get("papers_retrieved", 0),
                state.get("papers_selected", 0),
                state.get("papers_saved", 0),
                state.get("duplicates_removed", 0),
            )
            return {
                "ok": True,
                "run_id": run_id,
                "status": "completed",
                "metrics": {
                    "papers_retrieved": int(state.get("papers_retrieved", 0)),
                    "duplicates_removed": int(state.get("duplicates_removed", 0)),
                    "papers_selected": int(state.get("papers_selected", 0)),
                    "papers_saved": int(state.get("papers_saved", 0)),
                    "digests_created": int(state.get("digests_created", 0)),
                },
                "errors": state.get("errors", []),
                "digest_id": state.get("digest_id"),
            }
        except Exception as exc:  # noqa: BLE001
            completed = datetime.now(timezone.utc).isoformat()
            self.storage.finish_run(
                run_id,
                completed_at=completed,
                status="failed",
                error_message=str(exc),
            )
            self.logger.exception("Agent run failed (id=%s)", run_id)
            return {"ok": False, "run_id": run_id, "status": "failed", "error": str(exc)}
        finally:
            self._is_running = False
            self._run_lock.release()

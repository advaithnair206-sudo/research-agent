from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

from research_agent.service import AgentService


class SimpleScheduler:
    """Lightweight in-process scheduler (no external deps).

    - Runs every N hours
    - Avoids overlapping runs (AgentService enforces lock)
    - Stops cleanly via stop_event
    """

    def __init__(self, service: AgentService, interval_hours: int = 12):
        self.service = service
        self.interval_hours = max(1, int(interval_hours))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, run_immediately: bool = False) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop,
            kwargs={"run_immediately": run_immediately},
            name="research-agent-scheduler",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float | None = 2.0) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def _loop(self, run_immediately: bool = False) -> None:
        next_run = datetime.now(timezone.utc)
        if not run_immediately:
            next_run = next_run + timedelta(hours=self.interval_hours)
        while not self._stop_event.is_set():
            now = datetime.now(timezone.utc)
            if now >= next_run:
                self.service.run(trigger="schedule")
                next_run = datetime.now(timezone.utc) + timedelta(hours=self.interval_hours)
            # Sleep in small increments so stop is responsive.
            self._stop_event.wait(timeout=5)

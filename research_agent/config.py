from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


DEFAULT_TOPICS = [
    "Physical AI",
    "Vision-Language-Action Models",
    "Humanoid Robotics",
    "Robot Manipulation",
    "Tactile Sensing",
    "Soft Robotics",
    "World Models",
    "Computer Vision",
    "Deep Learning",
]

# Topic-specific keyword hints used for relevance scoring/filtering.
TOPIC_KEYWORDS: dict[str, list[str]] = {
    "Physical AI": ["physical ai", "embodied", "real-world", "robot learning", "foundation model"],
    "Vision-Language-Action Models": ["vision-language-action", "vla", "vision language action", "action model"],
    "Humanoid Robotics": ["humanoid", "biped", "whole-body", "humanoid robot"],
    "Robot Manipulation": ["manipulation", "grasp", "grasping", "pick and place", "dexterous"],
    "Tactile Sensing": ["tactile", "touch sensing", "haptic", "force sensing"],
    "Soft Robotics": ["soft robot", "soft robotics", "compliant", "deformable"],
    "World Models": ["world model", "world models", "dynamics model", "predictive model"],
    "Computer Vision": ["computer vision", "visual recognition", "image understanding", "perception"],
    "Deep Learning": ["deep learning", "neural network", "transformer", "representation learning"],
}


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _parse_float(value: str | None, default: float) -> float:
    if value is None or value.strip() == "":
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(slots=True)
class Settings:
    """Runtime configuration loaded from environment variables."""

    base_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    db_path: Path = field(default_factory=lambda: Path("research_agent.db"))
    processed_ids_path: Path = field(default_factory=lambda: Path("processed_papers.json"))
    log_path: Path = field(default_factory=lambda: Path("logs/agent.log"))

    research_topics: list[str] = field(default_factory=lambda: list(DEFAULT_TOPICS))
    max_results_per_query: int = 5
    relevance_threshold: float = 0.25
    top_papers_per_run: int = 10

    schedule_hours: int = 12
    scheduler_enabled: bool = True

    llm_provider: str = "none"  # none | ollama | openai_compatible
    llm_model: str = ""
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_timeout_seconds: int = 60

    @classmethod
    def from_env(cls) -> "Settings":
        base_dir = Path(__file__).resolve().parent.parent
        load_dotenv(base_dir / ".env")

        topics_env = os.getenv("RESEARCH_TOPICS")
        topics = (
            [t.strip() for t in topics_env.split(",") if t.strip()]
            if topics_env
            else list(DEFAULT_TOPICS)
        )

        db_path = Path(os.getenv("RESEARCH_DB_PATH", "research_agent.db"))
        processed_ids_path = Path(os.getenv("PROCESSED_IDS_PATH", "processed_papers.json"))
        log_path = Path(os.getenv("LOG_PATH", "logs/agent.log"))
        if not db_path.is_absolute():
            db_path = base_dir / db_path
        if not processed_ids_path.is_absolute():
            processed_ids_path = base_dir / processed_ids_path
        if not log_path.is_absolute():
            log_path = base_dir / log_path

        return cls(
            base_dir=base_dir,
            db_path=db_path,
            processed_ids_path=processed_ids_path,
            log_path=log_path,
            research_topics=topics,
            max_results_per_query=_parse_int(os.getenv("MAX_RESULTS_PER_QUERY"), 5),
            relevance_threshold=_parse_float(os.getenv("RELEVANCE_THRESHOLD"), 0.25),
            top_papers_per_run=_parse_int(os.getenv("TOP_PAPERS_PER_RUN"), 10),
            schedule_hours=_parse_int(os.getenv("SCHEDULE_HOURS"), 12),
            scheduler_enabled=_parse_bool(os.getenv("SCHEDULER_ENABLED"), True),
            llm_provider=os.getenv("LLM_PROVIDER", "none").strip().lower(),
            llm_model=os.getenv("LLM_MODEL", "").strip(),
            llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_timeout_seconds=_parse_int(os.getenv("LLM_TIMEOUT_SECONDS"), 60),
        )

    def ensure_dirs(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

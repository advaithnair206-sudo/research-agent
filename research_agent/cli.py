from __future__ import annotations

import argparse
import json
from typing import Any

from research_agent.config import Settings
from research_agent.scheduler import SimpleScheduler
from research_agent.service import AgentService


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_run(args: argparse.Namespace) -> None:
    service = AgentService(Settings.from_env())
    result = service.run(trigger="manual")
    _print_json(result)


def cmd_status(_: argparse.Namespace) -> None:
    service = AgentService(Settings.from_env())
    _print_json(service.status())


def cmd_papers(args: argparse.Namespace) -> None:
    service = AgentService(Settings.from_env())
    papers = service.storage.list_papers(limit=args.limit, saved_only=args.saved)
    _print_json([p.model_dump() for p in papers])


def cmd_paper(args: argparse.Namespace) -> None:
    service = AgentService(Settings.from_env())
    paper = service.storage.get_paper(args.arxiv_id)
    if not paper:
        print(f"Paper not found: {args.arxiv_id}")
        raise SystemExit(1)
    _print_json(paper.model_dump())


def cmd_digests(args: argparse.Namespace) -> None:
    service = AgentService(Settings.from_env())
    digests = service.storage.list_digests(limit=args.limit)
    _print_json([d.model_dump() for d in digests])


def cmd_runs(args: argparse.Namespace) -> None:
    service = AgentService(Settings.from_env())
    runs = service.storage.list_runs(limit=args.limit)
    _print_json([r.model_dump() for r in runs])


def cmd_serve(args: argparse.Namespace) -> None:
    settings = Settings.from_env()
    service = AgentService(settings)
    scheduler = SimpleScheduler(service, interval_hours=settings.schedule_hours)
    scheduler.start(run_immediately=args.run_now)
    print(
        f"Research agent scheduler running every {settings.schedule_hours}h. "
        "Press Ctrl+C to stop."
    )
    try:
        while True:
            # Keep foreground process alive; scheduler thread does work.
            scheduler._stop_event.wait(timeout=1)  # type: ignore[attr-defined]
            if not scheduler.is_running:
                break
    except KeyboardInterrupt:
        print("\nStopping scheduler...")
    finally:
        scheduler.stop()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="research-agent",
        description="Terminal interface for the ResearchOS Python research agent.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run the research agent once")
    p_run.set_defaults(func=cmd_run)

    p_status = sub.add_parser("status", help="Show agent status")
    p_status.set_defaults(func=cmd_status)

    p_papers = sub.add_parser("papers", help="List stored papers")
    p_papers.add_argument("--limit", type=int, default=10)
    p_papers.add_argument("--saved", action="store_true")
    p_papers.set_defaults(func=cmd_papers)

    p_paper = sub.add_parser("paper", help="Show one stored paper by arXiv ID")
    p_paper.add_argument("arxiv_id")
    p_paper.set_defaults(func=cmd_paper)

    p_digests = sub.add_parser("digests", help="List research digests")
    p_digests.add_argument("--limit", type=int, default=10)
    p_digests.set_defaults(func=cmd_digests)

    p_runs = sub.add_parser("runs", help="List agent runs")
    p_runs.add_argument("--limit", type=int, default=10)
    p_runs.set_defaults(func=cmd_runs)

    p_serve = sub.add_parser("serve", help="Run scheduler loop (every N hours)")
    p_serve.add_argument("--run-now", action="store_true", help="Run once immediately on start")
    p_serve.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()

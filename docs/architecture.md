# ResearchOS (Python-Only Revision) — Architecture

## Scope (revised)
This revision intentionally **postpones FastAPI and React** and focuses on a functional, modular Python research agent.

Included now:
- LangGraph workflow completion (modular nodes)
- arXiv retrieval (existing `arxiv_client.py` reused)
- Deduplication (in-run + persistent SQLite; legacy `processed_papers.json` import)
- Relevance filtering against configured research interests
- LLM summarization (configurable provider) + heuristic fallback
- Extraction/storage of contributions/methodology/limitations (and related summary fields)
- Structured research digest generation
- Persistent storage (SQLite)
- Automated execution every 12 hours (scheduler loop)
- Terminal CLI interface
- Tests and documentation

Added later (thin optional UI layer):
- `backend/main.py`: FastAPI API wrapping `AgentService`/`Storage` (health/status/run/papers/save/digests/runs/topics)
- `frontend/`: basic React + Vite + TypeScript + Tailwind + Recharts + Lucide dashboard consuming `/api`

Deferred (not implemented now):
- Topic CRUD via UI/API (topics come from `RESEARCH_TOPICS` config)
- Full premium dashboard sections from the original spec
- APScheduler package dependency (a lightweight built-in scheduler is used instead)

## Design goals
- Preserve existing working functionality (`arxiv_client.py`, `graph.py`, `main.py`, existing tests)
- Keep core agent modular so a future API/UI can wrap it without rewriting
- No hardcoded secrets; env-based config
- No fabricated findings/limitations (LLM prompt + heuristic fallback enforce "not stated" when unavailable)

## Module layout

- `arxiv_client.py` (existing): arXiv fetch + `ArxivPaper` model + legacy processed-ID JSON helpers
- `graph.py` (compat): original simple retrieval graph (`build_graph`, `app`) + `build_full_agent_graph()` lazy entry to modular agent
- `main.py` (existing): simple retrieval demo
- `backend/main.py` (optional UI layer): FastAPI endpoints + static serving of built frontend
- `frontend/` (optional UI layer): basic React/Vite/Tailwind dashboard
- `research_agent/`
  - `config.py`: settings from env (`.env` supported)
  - `models.py`: Pydantic records for stored papers, runs, digests, summaries
  - `storage.py`: SQLite persistence and legacy JSON ID import
  - `llm.py`: configurable summarizer (`none|ollama|openai_compatible`) with heuristic fallback
  - `service.py`: orchestrates runs, run tracking, logging, status
  - `scheduler.py`: simple 12-hour in-process scheduler (no overlap via service lock)
  - `cli.py`: terminal interface (`run/status/papers/paper/digests/runs/serve`)
  - `agent/`
    - `state.py`: typed LangGraph state
    - `graph.py`: full workflow composition
    - `nodes/`: node implementations

## LangGraph workflow (current full agent)

`START -> load_topics -> retrieve_papers -> dedupe_papers -> filter_relevance -> summarize_papers -> persist_papers -> generate_digest -> END`

### Node responsibilities
1. **load_topics**
   - Normalizes configured topics
   - Expands topics into arXiv queries (topic + keyword hints)
2. **retrieve_papers**
   - Calls existing `search_arxiv()` per query
   - Collects raw papers and per-query errors (continues on failures)
3. **dedupe_papers**
   - Removes duplicates within the current run
   - Removes papers already seen in SQLite (`arxiv_id` unique/processed)
4. **filter_relevance**
   - Scores papers against topics/keywords
   - Keeps papers above threshold (and top-N cap)
   - Records `relevance_score` and `matched_topics`
5. **summarize_papers**
   - Uses configured LLM when enabled
   - Falls back to heuristic summary per-paper on LLM errors/missing config
   - Produces structured summary fields
6. **persist_papers**
   - Upserts selected/summarized papers into SQLite
   - Tracks new-vs-existing saves
7. **generate_digest**
   - Creates a Markdown digest for the run (including "no new relevant papers" case)
   - Stores digest in SQLite

## Data model (SQLite)

### `papers`
- `arxiv_id` (unique)
- title/authors/abstract/published/urls
- categories/matched_topics (JSON)
- relevance_score
- summary_json (structured summary)
- discovered_at, is_saved

### `agent_runs`
- run timestamps/status/trigger
- metrics: retrieved, duplicates_removed, selected, saved, digests_created
- error_message

### `digests`
- created_at/title/content/paper_count/run_id

## Deduplication strategy
- In-memory set during a run (preserves first-seen)
- Persistent dedupe via SQLite `papers.arxiv_id` unique + pre-load of processed IDs
- Compatibility: imports legacy `processed_papers.json` IDs into SQLite on service startup (if present)

## Relevance filtering (current)
Deterministic keyword/phrase scoring using configured topics and topic keyword hints.
- Transparent and testable (no LLM required)
- Produces matched topics and a normalized relevance score
- LLM can be added later as a secondary reranker without changing node interfaces

## LLM summarization
Configurable via env:
- `LLM_PROVIDER=none` (default): heuristic only
- `LLM_PROVIDER=ollama` (local Ollama chat API)
- `LLM_PROVIDER=openai_compatible` (`/v1/chat/completions`-style endpoint)

Safety/behavior:
- Prompt instructs model to use only provided metadata/abstract
- "Not stated in abstract/metadata" used when findings/limitations unavailable
- Per-paper fallback to heuristic summary on errors (run continues)

## Scheduling / automation
- `research_agent.scheduler.SimpleScheduler` runs in-process every `SCHEDULE_HOURS` (default 12)
- Manual run via CLI `run`
- Foreground scheduler via CLI `serve` (`--run-now` supported)
- Overlap protection via `AgentService` non-blocking run lock
- Run status/metrics/errors persisted in SQLite and logged to file

## Terminal interface (CLI)
- `python -m research_agent run`
- `python -m research_agent status`
- `python -m research_agent papers [--limit N] [--saved]`
- `python -m research_agent paper <arxiv_id>`
- `python -m research_agent digests [--limit N]`
- `python -m research_agent runs [--limit N]`
- `python -m research_agent serve [--run-now]`

## Future extension points (for postponed FastAPI/React)
- Wrap `AgentService` in FastAPI routes (status/run/papers/digests/topics)
- Reuse `Storage` query methods for API responses
- Add a topic-management table/UI without changing retrieval/summarization nodes
- Replace/augment scheduler with APScheduler in a web app context (using same run lock) without changing core agent graph

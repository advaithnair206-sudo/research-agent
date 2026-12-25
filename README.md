# Research agent (Python Research Agent)

A modular Python research agent that discovers recent arXiv papers, deduplicates them, filters them by configured research interests, summarizes relevant papers (LLM optional), stores results in SQLite, and generates structured research digests.

> Core scope: **Python-first** LangGraph agent + CLI + scheduler + SQLite.  
> A **basic web UI** is included as an optional thin layer: FastAPI API (`backend/`) + React/Vite/Tailwind dashboard (`frontend/`), built directly on the existing `research_agent` core.

## Features (current)

- LangGraph workflow for the research pipeline
- arXiv retrieval (reuses existing `arxiv_client.py`)
- Deduplication (in-run + persistent SQLite; imports legacy `processed_papers.json` IDs if present)
- Research relevance filtering (keyword/topic scoring against configured interests)
- LLM summarization with configurable provider (`none`, `ollama`, `openai_compatible`)
- Heuristic fallback summarization when no LLM is configured/available
- Extracts/stores: research problem, approach, key contributions, methodology, findings (if stated), limitations (if stated), relevance explanation
- Structured Markdown research digests
- SQLite persistent storage (papers, agent runs, digests)
- Automated execution every N hours (default 12) via scheduler loop
- Terminal CLI for running and inspecting the agent

## Project layout

```text
.
├── arxiv_client.py              # Existing arXiv client (preserved)
├── graph.py                     # Backward-compatible simple retrieval graph + full graph entry
├── main.py                      # Existing simple entrypoint (preserved)
├── langraph.py                  # Legacy prototype (preserved)
├── research_agent/
│   ├── config.py                # Env/config loading
│   ├── models.py                # Pydantic records (papers/runs/digests)
│   ├── storage.py               # SQLite persistence
│   ├── llm.py                   # Configurable LLM client + heuristic fallback
│   ├── service.py               # Agent orchestration / run tracking
│   ├── scheduler.py             # 12h in-process scheduler
│   ├── cli.py                   # Terminal interface
│   └── agent/
│       ├── state.py             # LangGraph state
│       ├── graph.py             # Full workflow graph
│       └── nodes/               # Workflow nodes (load/retrieve/dedupe/filter/summarize/persist/digest)
├── tests/                       # Existing + new tests
├── docs/architecture.md         # Architecture and revised plan
├── requirements.txt
└── .env.example
```

## Setup

### 1. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment (optional)

```bash
cp .env.example .env
# edit .env as needed
```

Notes:
- No API key is required for the default `LLM_PROVIDER=none` mode.
- In `none` mode, the agent uses heuristic summaries (no external LLM calls).

## Usage (CLI)

Run once:

```bash
.venv/bin/python -m research_agent run
```

Show status:

```bash
.venv/bin/python -m research_agent status
```

List stored papers / digests / runs:

```bash
.venv/bin/python -m research_agent papers --limit 10
.venv/bin/python -m research_agent digests --limit 5
.venv/bin/python -m research_agent runs --limit 5
```

Show one paper:

```bash
.venv/bin/python -m research_agent paper <arxiv_id>
```

Run scheduler loop (every 12 hours by default):

```bash
.venv/bin/python -m research_agent serve
# or run immediately, then continue on schedule
.venv/bin/python -m research_agent serve --run-now
```

## LLM configuration (optional)

The agent supports configurable summarization providers:

- `LLM_PROVIDER=none` (default): heuristic summaries only
- `LLM_PROVIDER=ollama`: local Ollama (`LLM_BASE_URL` default `http://localhost:11434`)
- `LLM_PROVIDER=openai_compatible`: OpenAI-compatible `/chat/completions` endpoint

Example (Ollama):

```env
LLM_PROVIDER=ollama
LLM_MODEL=llama3.1:8b
LLM_BASE_URL=http://localhost:11434
```

If LLM summarization fails for a paper, the agent logs the error and falls back to a heuristic summary for that paper.

## How it works (workflow)

LangGraph workflow (`research_agent/agent/graph.py`):

1. Load configured research topics
2. Retrieve papers from arXiv for topic queries
3. Deduplicate (in-run + persistent DB; legacy JSON IDs imported)
4. Relevance filtering/scoring against topics
5. Summarize relevant papers (LLM or heuristic fallback)
6. Persist papers and run metrics to SQLite
7. Generate a structured research digest

## Tests

```bash
.venv/bin/python -m pytest -q
```

If your environment has third-party pytest plugin conflicts (e.g. ROS launch_testing plugins), run:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q
```

## Compatibility notes

- Existing `arxiv_client.py`, `graph.py`, `main.py`, and `tests/test_graph.py` are preserved.
- `graph.py` keeps the original simple retrieval graph API and also exposes `build_full_agent_graph()` for the modular workflow.
- `processed_papers.json` (legacy) is imported into SQLite on first run if present.

## Basic Web UI (FastAPI + React)

A thin API + dashboard layer is included. It reuses `AgentService`/`Storage` without changing the core agent.

### Install UI dependencies

Python API deps are included in `requirements.txt`:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

Node/npm are installed locally at `~/.local/bin` (Node v26.15.1 / npm 11.21.3). If `node`/`npm` are not on your PATH, run:

```bash
export PATH="$HOME/.local/bin:$PATH"
cd frontend
npm install
```

### Run the dashboard (two terminals)

Terminal 1 — API:

```bash
source .venv/bin/activate
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 — React dev server:

```bash
export PATH="$HOME/.local/bin:$PATH"
cd frontend
npm run dev
```

Open **http://localhost:5173**. The Vite dev server proxies `/api` to the FastAPI backend.

Alternatively, build the frontend and let FastAPI serve it at **http://127.0.0.1:8000**:

```bash
cd frontend && npm run build
cd .. && source .venv/bin/activate && python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### API endpoints

- `GET /api/health`, `GET /api/status`
- `POST /api/run` (manual run; reuses agent service)
- `GET /api/papers`, `GET /api/papers/{arxiv_id}`, `POST|DELETE /api/papers/{arxiv_id}/save`
- `GET /api/digests`, `GET /api/runs`, `GET /api/topics`

## Future extension (planned, not implemented now)

- Topic CRUD editing through UI/API (topics are currently configured via `RESEARCH_TOPICS`)
- Full “premium dashboard” sections from the original spec (AI insights, scheduler controls, etc.)
- Additional sources beyond arXiv (same node/service interfaces)

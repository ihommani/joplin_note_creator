# Joplin Note Creator

Bridges Joplin and fabric-ai. Notes tagged `fabric_<instruction>` are automatically enriched with LLM-generated content via the fabric CLI.

**Daily flow:**
1. Clip a URL into Joplin with a `fabric_summarize` or `fabric_youtube_summary` tag
2. Trigger `POST /process` (via CLI, Streamlit UI, or scheduled curl)
3. The note body is enriched with LLM-generated content (preceded by the source URL); tags are updated to reflect completion

## Prerequisites

| Requirement | Details |
|---|---|
| **Joplin desktop** | Running with Web Clipper plugin enabled and an API token configured |
| **fabric CLI** | Installed and on `PATH` with a configured LLM backend (Ollama, OpenAI, etc.) |
| **Python 3.11+** | Managed via `uv` |

## Setup

```bash
cp .env.example .env
# Edit .env: set APP_JOPLIN_TOKEN and APP_MODEL
uv sync
```

## Running the API server

In one terminal:
```bash
uv run python -m src.api.main
```

API docs available at http://127.0.0.1:8000/docs

## CLI usage

In a second terminal:
```bash
uv run joplin-note-creator notes pending
uv run joplin-note-creator notes processed
uv run joplin-note-creator process
uv run joplin-note-creator config show
uv run joplin-note-creator config set --model gpt-4o
```

## Streamlit UI

```bash
uv run streamlit run src/ui/app.py
```

## Configuration

Set via `.env` or environment variables (prefix `APP_`):

| Variable | Default | Description |
|---|---|---|
| `APP_MODEL` | — | LLM model name passed to fabric (e.g. `llama3`, `gpt-4o`) |
| `APP_JOPLIN_PORT` | `41184` | Joplin Web Clipper API port |
| `APP_JOPLIN_TOKEN` | — | Joplin API auth token |
| `APP_BASE_URL` | `http://localhost:8000` | API server base URL (for CLI and UI) |
| `APP_PRESERVE_LANGUAGE` | `false` | When `true`, instructs fabric to respond in the source content's language rather than the model's default |

### Language preservation

When `APP_PRESERVE_LANGUAGE=true`, the app creates a fabric context file at
`~/.config/fabric/contexts/joplin_preserve_language` on first run and passes it
to every fabric invocation. This is particularly useful for YouTube videos in a
non-English language where the LLM would otherwise summarise in English.

The context file is only written if it does not already exist, so you can
customise its content after the first run.

## Running tests

```bash
# Unit + functional + API tests (no external dependencies)
uv run pytest tests/unit/ tests/functional/ tests/api/ -v

# All integration tests (require Joplin running + fabric installed)
JOPLIN_INTEGRATION=1 uv run pytest tests/integration/ -v
```

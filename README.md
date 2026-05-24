# Joplin Note Creator

Bridges Joplin and fabric-ai. Notes tagged `fabric_<instruction>` are automatically enriched with LLM-generated content via the fabric CLI.

**Daily flow:**
1. Clip a URL into Joplin with a `fabric_summarize` or `fabric_youtube_summary` tag
2. Trigger `POST /process` (via CLI, Streamlit UI, or scheduled curl)
3. The note body is enriched with LLM-generated content (preceded by the source URL); tags are updated to reflect completion

## Bulk import

Instead of clipping URLs one-by-one in the browser, you can bulk-create notes from a JSON file. The created notes are picked up by the existing `process` flow unchanged.

### JSON file format

```json
[
  {
    "title": "The Pragmatic Programmer — summary",
    "url": "https://example.com/pragmatic-programmer-review",
    "fabric_pattern": "summarize"
  },
  {
    "title": "Clean Code talk",
    "url": "https://www.youtube.com/watch?v=example",
    "fabric_pattern": "youtube_summary",
    "notebook": "youtube"
  },
  {
    "title": "Architecture article",
    "url": "https://example.com/hexagonal-architecture",
    "fabric_pattern": "summarize",
    "notebook": "reading-list",
    "tags": ["architecture", "reading"]
  }
]
```

| Field | Required | Default | Description |
|---|---|---|---|
| `title` | yes | — | Note title in Joplin |
| `url` | yes | — | URL placed in the note body for `process` to enrich |
| `fabric_pattern` | yes | — | Fabric instruction name without the `fabric_` prefix (e.g. `summarize`, `youtube_summary`) |
| `notebook` | no | `mailbox` | Name of the target Joplin notebook |
| `tags` | no | `[]` | Additional Joplin tags to apply alongside the `fabric_<pattern>` tag |

### Generating the JSON from a YouTube channel

Use `fetch_channel_videos.py` to list all videos from a public YouTube channel into a plain-text file:

```bash
uv run fetch_channel_videos.py https://www.youtube.com/@PasseScience/videos
# → writes PasseScience_videos.txt

uv run fetch_channel_videos.py CHANNEL_URL output.txt   # custom output path
```

Output format — one block per video:

```
Video title
https://www.youtube.com/watch?v=xxxxx

Video title
https://www.youtube.com/watch?v=yyyyy
```

Then let an LLM convert that file into the JSON format above with a prompt such as:

> Convert this list of title/URL pairs into a JSON array where each object has `"title"`, `"url"`, `"fabric_pattern": "youtube_summary"`, and `"notebook": "my-notebook"`.

Save the result to a `.json` file and import it with the CLI command below.

### CLI usage

```bash
uv run joplin-note-creator import notes.json
```

### Example output

All entries imported:
```
Created: 3
  - The Pragmatic Programmer — summary
  - Clean Code talk
  - Architecture article
```

Partial failure (notebook not found, Joplin unreachable for one entry, etc.):
```
Created: 2
  - The Pragmatic Programmer — summary
  - Architecture article

Failed: 1
  - Clean Code talk: Notebook 'youtube' not found in Joplin
```

After import, run `process` as usual to enrich the notes:

```bash
uv run joplin-note-creator process
```

## Patreon videos

Patreon videos with captions are supported via [yt-dlp](https://github.com/yt-dlp/yt-dlp). Authentication uses your browser's live cookie store — no manual export needed.

### Setup

1. Log in to Patreon in your browser.
2. Set `APP_PATREON_COOKIES_BROWSER` in `.env` to your browser name:

```
APP_PATREON_COOKIES_BROWSER=brave
```

Supported values match yt-dlp's `--cookies-from-browser` argument: `brave`, `firefox`, `chrome`, `chromium`, `edge`, `safari`.

3. Use the `youtube_summary` fabric pattern — it works with timestamped transcripts from both YouTube and Patreon:

```bash
uv run joplin-note-creator process
```

### Caveats

- The video must have captions (manually uploaded or auto-generated). Videos without captions will fail with `No subtitles available`.
- yt-dlp reads cookies from the browser profile on disk. The browser does not need to be running, but you must be logged in to Patreon in that browser.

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

To control log verbosity, pass `--log-level`:
```bash
uv run python -m src.api.main --log-level debug    # full trace
uv run python -m src.api.main --log-level info     # default
uv run python -m src.api.main --log-level warning  # errors and warnings only
uv run python -m src.api.main --log-level silent   # no application logs
```

API docs available at http://127.0.0.1:8000/docs

### Log output

| Level | What is logged |
|---|---|
| `debug` | Every Joplin API call (method + path, no token), extracted content length, LLM model used |
| `info` | Processing run start/end, per-note progress, success/failure summary |
| `warning` | Per-note failures, Joplin unreachable errors |
| `silent` | Nothing |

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
| `APP_WORKERS` | `1` | Number of notes processed in parallel. See [Parallel processing](#parallel-processing) for caveats. |
| `APP_PATREON_COOKIES_BROWSER` | — | Browser for Patreon cookie auth (e.g. `brave`, `firefox`, `chrome`). Patreon extraction is disabled when unset. |

### Language preservation

When `APP_PRESERVE_LANGUAGE=true`, the app creates a fabric context file at
`~/.config/fabric/contexts/joplin_preserve_language` on first run and passes it
to every fabric invocation. This is particularly useful for YouTube videos in a
non-English language where the LLM would otherwise summarise in English.

The context file is only written if it does not already exist, so you can
customise its content after the first run.

### Parallel processing

Set `APP_WORKERS` to process multiple notes concurrently:

```bash
APP_WORKERS=2 uv run python -m src.api.main
```

**Caveats to keep in mind:**

| Risk | Details |
|---|---|
| **LLM backend saturation** | Each worker spawns a separate `fabric-ai` subprocess. With a local GPU (Ollama), concurrent processes compete for resources and may be slower overall than sequential. With cloud APIs, you will hit rate limits quickly. Tune to your backend's actual capacity. |
| **Joplin API flooding** | Each note triggers 5–7 HTTP calls to Joplin's local Web Clipper. Keep `APP_WORKERS` ≤ 4 in practice. |
| **Log interleaving** | At `info` level, log lines from different notes will interleave. Use the per-note correlation ID printed in brackets to filter: `grep "\[a1b2c3d4\]" server.log` |
| **Result ordering** | Entries in the API response are in completion order, not input order. |

## Running tests

```bash
# Unit + functional + API tests (no external dependencies)
uv run pytest tests/unit/ tests/functional/ tests/api/ -v

# All integration tests (require Joplin running + fabric installed)
JOPLIN_INTEGRATION=1 uv run pytest tests/integration/ -v
```

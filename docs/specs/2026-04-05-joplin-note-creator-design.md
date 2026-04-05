# Joplin Note Creator — Design Spec

**Date:** 2026-04-05

## Overview

A Python application that bridges Joplin and fabric-ai. The user clips URLs into Joplin with `fabric_[instruction]` tags while browsing. The application detects these notes, extracts content from the URL (YouTube transcript or web page text), runs it through an LLM via fabric-ai, and updates the note with the result.

**Daily flow:**
1. User clips a YouTube URL with tag `fabric_youtube_summary`
2. User clips a web page URL with tag `fabric_summarize`
3. User triggers `POST /process` (via CLI, UI, or scheduled curl)
4. The application processes all pending notes and updates them with LLM-generated content, replacing `fabric_*` tags with `generated-with-fabric-[instruction]`, `fabric-model_[model]`, and `to_read`

---

## Architecture

The application follows **Hexagonal Architecture**. The domain is pure business logic with no I/O. **Ports** (SPIs) define contracts between the domain and the outside world. **Adapters** implement those contracts.

```
┌──────────────────────────────────────────────┐
│         CLI  │  Streamlit UI                  │  ← driving clients
├──────────────────────────────────────────────┤
│              API (FastAPI)                    │  ← driving adapter
├──────────────────────────────────────────────┤
│                  Domain                       │
│   NoteProcessor (service)                     │  ← pure business logic, no I/O
│   Note, Tag, LlmResult, ProcessingResult...   │  ← Pydantic entities/value objects
├──────────────────────────────────────────────┤
│                  Ports (SPIs)                 │  ← ABCs, not part of domain
│   NoteRepository │ ContentExtractor │ LlmRunner│
├───────────────┬──────────────┬───────────────┤
│ Joplin        │ Fabric       │ YT + Web       │  ← driven adapters
│ Adapter       │ Adapter      │ Adapters       │
└───────────────┴──────────────┴───────────────┘
         ↑ python-dependency-injector wires implementations
         ↑ Stub/in-memory implementations used in tests
```

**python-dependency-injector** wires SPI implementations at startup, enabling stub implementations for testing without touching real external services.

---

## Domain Model

All domain entities and value objects use **Pydantic** for validation and property enforcement.

### Entities

**`Note`**
- `id: str`
- `title: str`
- `body: str` — markdown content (initially just the clipped URL)
- `folder_id: str`
- `tags: list[Tag]`
- `created_time: datetime`
- `updated_time: datetime`

**`Tag`**
- `id: str`
- `title: str` — e.g. `fabric_summarize`, `to_read`, `generated-with-fabric-summarize`

### Value Objects

**`ProcessingInstruction`** — extracted from a `fabric_*` tag
- `instruction_name: str` — e.g. `summarize`, `youtube_summary`

**`LlmResult`**
- `content: str` — LLM-generated text
- `model_name: str` — model that was used

**`ProcessingResult`** — returned by a full processing run
- `processed: list[str]` — note ids successfully processed
- `failed: list[tuple[str, str]]` — (note id, error message) for failures

### Config

**`AppConfig`**
- `model: str` — LLM model name to use (e.g. `gpt-4o`, `llama3`)
- `joplin_port: int` — port where Joplin Web Clipper API is exposed
- `joplin_token: str` — Joplin API auth token

Config is loaded from a `.env` file or environment variables at startup. `PATCH /config` updates the in-memory config for the running process (changes are not persisted to disk).

---

## Ports (SPIs)

Ports are Python ABCs living in `src/ports/`. The domain depends on these abstractions, never on concrete adapters.

### `NoteRepository`
- `find_notes_by_tag_prefix(prefix: str) -> list[Note]`
- `update_note_body(note_id: str, body: str) -> None`
- `add_tag(note_id: str, tag_title: str) -> None`
- `remove_tag(note_id: str, tag_id: str) -> None`

### `ContentExtractor`
- `extract(url: str) -> str` — returns plain text content from a URL

### `LlmRunner`
- `run(content: str, instruction: str) -> LlmResult`
- Model is injected into the adapter at startup via DI; reported back in `LlmResult`

---

## Domain Service

### `NoteProcessor`

The single orchestrator. Injected with `NoteRepository`, `ContentExtractor`, and `LlmRunner` via DI.

```
process_all() -> ProcessingResult:
  1. notes = NoteRepository.find_notes_by_tag_prefix("fabric_")
  2. for each note:
     a. instruction = extract ProcessingInstruction from fabric_* tag
     b. content = ContentExtractor.extract(note.body)   # body holds the URL
     c. result = LlmRunner.run(content, instruction.instruction_name)
     d. NoteRepository.update_note_body(note.id, result.content)
     e. NoteRepository.remove_tag(note.id, fabric_tag.id)
     f. NoteRepository.add_tag(note.id, f"generated-with-fabric-{instruction.instruction_name}")
     g. NoteRepository.add_tag(note.id, f"fabric-model_{result.model_name}")
     h. NoteRepository.add_tag(note.id, "to_read")
  3. return ProcessingResult(processed=[...], failed=[...])
```

Failures are per-note and do not interrupt processing of other notes. A note that fails remains unchanged (still tagged `fabric_*`) and will be retried on the next run.

---

## API

Exposed via **FastAPI**, auto-documented at `/docs`.

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/process` | Trigger a full processing run; returns `ProcessingResult` |
| `GET` | `/notes/pending` | List notes tagged `fabric_*` |
| `GET` | `/notes/processed` | List notes tagged `generated-with-fabric-*` (already processed) |
| `GET` | `/config` | Inspect current `AppConfig` |
| `PATCH` | `/config` | Update config (e.g. change model) without restart |

---

## Adapters

### `JoplinNoteRepository` — implements `NoteRepository`
- Calls Joplin Web Clipper REST API (local, configurable port + token)
- Handles tag lookup/creation (tags are first-class entities in Joplin with their own IDs)

### `FabricLlmRunner` — implements `LlmRunner`
- Calls `fabric` CLI as a subprocess
- Passes content via stdin, instruction name as `--pattern` argument
- Parses output to populate `LlmResult`

### `CompositeContentExtractor` — implements `ContentExtractor`
- Routes by URL: YouTube URLs → `YoutubeContentExtractor`, all others → `WebContentExtractor`
- `YoutubeContentExtractor`: uses `youtube-transcript-api`
- `WebContentExtractor`: uses `trafilatura`

---

## CLI

Thin HTTP client (e.g. **Typer**) mirroring the API:

- `process` — trigger `POST /process`, print result
- `notes pending` — list pending notes
- `notes processed` — list recently processed notes
- `config show` — show current config
- `config set --model <name>` — update model

---

## Streamlit UI

Simple dashboard calling the API:
- Pending notes count + list
- "Run processing" button → `POST /process`
- Last run result summary

---

## Testing Strategy

**Phase 1 — Unit tests** (`tests/unit/`)
- Pure domain logic: Pydantic validation, tag parsing, `ProcessingInstruction` extraction, `ProcessingResult` aggregation, `AppConfig` validation
- No stubs, no I/O

**Phase 2 — Functional tests** (`tests/functional/`)
- `NoteProcessor` orchestration with in-memory stub SPI implementations wired via DI
- Cover: happy path, per-note failure isolation, label lifecycle, full `ProcessingResult`

**Phase 3 — API tests** (`tests/api/`)
- FastAPI endpoints with stub SPI implementations wired via DI
- Verify request/response contracts and config endpoints

**Phase 4 — Integration tests** (`tests/integration/`)
- `JoplinNoteRepository` against a real local Joplin instance
- `FabricLlmRunner` against real fabric CLI
- `YoutubeContentExtractor` and `WebContentExtractor` against real URLs

---

## Project Structure

```
joplin_note_creator/
├── docs/
│   └── specs/                           # architecture & design specs
├── src/
│   ├── domain/
│   │   ├── model/
│   │   │   ├── note.py                  # Note, Tag
│   │   │   ├── result.py                # ProcessingResult, LlmResult
│   │   │   └── config.py                # AppConfig
│   │   └── services/
│   │       └── note_processor.py        # NoteProcessor
│   ├── ports/
│   │   ├── note_repository.py           # NoteRepository ABC
│   │   ├── content_extractor.py         # ContentExtractor ABC
│   │   └── llm_runner.py                # LlmRunner ABC
│   ├── adapters/
│   │   ├── joplin/
│   │   │   └── note_repository.py       # JoplinNoteRepository
│   │   ├── fabric/
│   │   │   └── llm_runner.py            # FabricLlmRunner
│   │   └── content/
│   │       ├── youtube.py               # YoutubeContentExtractor
│   │       ├── web.py                   # WebContentExtractor
│   │       └── composite.py             # CompositeContentExtractor
│   ├── api/
│   │   ├── main.py                      # FastAPI app
│   │   └── routers/
│   │       ├── process.py
│   │       ├── notes.py
│   │       └── config.py
│   ├── cli/
│   │   └── main.py                      # Typer CLI
│   ├── ui/
│   │   └── app.py                       # Streamlit dashboard
│   └── container.py                     # DI wiring (python-dependency-injector)
├── tests/
│   ├── unit/
│   ├── functional/
│   ├── api/
│   └── integration/
├── README.md
└── pyproject.toml                       # managed with uv
```

---

## Documentation

- **This spec** — architecture reference
- **`README.md`** — setup, configuration, how to run
- **`/docs` (Swagger UI)** — auto-generated API reference via FastAPI

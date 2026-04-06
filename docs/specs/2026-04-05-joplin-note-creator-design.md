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

## Prerequisites

The following must be in place on the local machine for the application to function:

| Requirement | Details |
|-------------|---------|
| **Joplin desktop app** | Running locally with the Web Clipper plugin enabled and an API token configured |
| **fabric CLI** | Installed and available on `PATH` |
| **fabric LLM backend** | A backend LLM configured in fabric (e.g. Ollama running locally, or an API key for OpenAI/Anthropic set in fabric's config) |
| **Python** | Managed via `uv` |

---

## Bounded Context

This application operates within a single bounded context: **Note Enrichment**. The following vocabulary is used consistently throughout the codebase, tests, and documentation.

| Term | Definition |
|------|------------|
| **Note** | A Joplin note whose body contains a single URL to be enriched. Has a title, tags, and a folder. |
| **Tag** | A label attached to a note. Tags drive the processing pipeline by expressing intent. |
| **Pending Note** | A note carrying at least one `fabric_*` tag. It is waiting to be processed. |
| **Processing Instruction** | The instruction extracted from a `fabric_*` tag. Carries the instruction name (e.g. `summarize`, `youtube_summary`). The domain treats it as an opaque string — it is passed as-is to the LLM adapter, which resolves it as a fabric pattern name. Any valid fabric pattern name is acceptable. |
| **Content Extraction** | The act of fetching readable text from the URL in the note body. Strategy depends on the URL type (YouTube → transcript, web page → article text). |
| **LLM Run** | Sending extracted content and a processing instruction to an LLM and receiving enriched text back. |
| **Processing Run** | One full cycle: find all pending notes → for each: extract content → run LLM → update note. |
| **Processed Note** | A note whose body has been replaced with LLM-generated content and whose tags reflect completion: `generated-with-fabric-[instruction]`, `fabric-model_[model]`, `to_read`. |
| **Processing Result** | The outcome of a processing run: the list of successfully processed note ids and the list of failures (note id + reason). |
| **LLM Result** | The output of a single LLM run: the generated content and the name of the model that produced it. |
| **App Config** | Runtime configuration: the LLM model to use, the Joplin API port, and the Joplin auth token. |

---

## Behaviour Specification (Gherkin)

These scenarios define the expected behaviour of the system and will be used to drive functional and API tests. Pattern names such as `summarize` and `youtube_summary` are illustrative — any valid fabric pattern name is acceptable.

```gherkin
Feature: Note enrichment processing run

  Background:
    Given the application is configured with model "llama3"
    And the Joplin note repository contains the following pending notes:
      | id    | title              | body                              | tags                   |
      | n-001 | Interesting video  | https://youtube.com/watch?v=abc   | fabric_youtube_summary |
      | n-002 | Interesting article| https://example.com/article       | fabric_summarize       |

  Scenario: Web page note is successfully enriched
    Given note "n-002" has URL "https://example.com/article"
    And content extraction for that URL returns "Article full text..."
    And the LLM returns content "Summary of article" with model "llama3"
    When a processing run is triggered
    Then note "n-002" body is updated to "Summary of article"
    And note "n-002" has tag "generated-with-fabric-summarize"
    And note "n-002" has tag "fabric-model_llama3"
    And note "n-002" has tag "to_read"
    And note "n-002" no longer has tag "fabric_summarize"

  Scenario: YouTube note is successfully enriched
    Given note "n-001" has URL "https://youtube.com/watch?v=abc"
    And content extraction for that URL returns "Video transcript..."
    And the LLM returns content "Summary of video" with model "llama3"
    When a processing run is triggered
    Then note "n-001" body is updated to "Summary of video"
    And note "n-001" has tag "generated-with-fabric-youtube_summary"
    And note "n-001" has tag "fabric-model_llama3"
    And note "n-001" has tag "to_read"
    And note "n-001" no longer has tag "fabric_youtube_summary"

  Scenario: Failure on one note does not prevent others from being processed
    Given content extraction for note "n-001" raises an error "Transcript unavailable"
    And content extraction for note "n-002" returns "Article full text..."
    And the LLM returns content "Summary of article" with model "llama3"
    When a processing run is triggered
    Then note "n-002" is successfully processed
    And note "n-001" is unchanged and still has tag "fabric_youtube_summary"
    And the processing result contains 1 processed note and 1 failure
    And the failure for note "n-001" has reason "Transcript unavailable"

  Scenario: LLM failure leaves the note unchanged for retry
    Given content extraction for note "n-002" returns "Article full text..."
    And the LLM raises an error "LLM timeout"
    When a processing run is triggered
    Then note "n-002" body is unchanged
    And note "n-002" still has tag "fabric_summarize"
    And the processing result contains 0 processed notes and 1 failure

  Scenario: Note without a fabric_ tag is ignored
    Given the repository also contains note "n-003" with tags "to_read"
    When a processing run is triggered
    Then note "n-003" is not included in the processing run

  Scenario: Processing run with no pending notes returns an empty result
    Given the repository contains no pending notes
    When a processing run is triggered
    Then the processing result contains 0 processed notes and 0 failures

Feature: Configuration management

  Scenario: Model can be updated at runtime
    Given the application is configured with model "llama3"
    When the config is updated with model "gpt-4o"
    Then subsequent processing runs use model "gpt-4o"

  Scenario: Current config can be inspected
    Given the application is configured with model "llama3"
    When the config is retrieved
    Then the response contains model "llama3"
```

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

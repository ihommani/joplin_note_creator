# Note Import Design

**Date:** 2026-05-01

## Problem

Creating notes in Joplin manually via the browser clipper is tedious when done in bulk. This feature adds an import step that bulk-creates Joplin notes from a JSON file, making them immediately ready for the existing `process` enrichment flow.

## Scope

- Read a JSON file containing a list of import entries (URL, title, fabric pattern, notebook)
- Create one Joplin note per entry, tagged for pickup by the existing `process` flow
- Continue on individual failures; report a summary at the end
- File creation is out of scope — the file is assumed to exist

## Domain Model

### `NoteImportEntry` (`src/domain/model/import_entry.py`)

Represents one item from the input JSON file.

| Field | Type | Required | Default | Notes |
|---|---|---|---|---|
| `title` | `str` | yes | — | Becomes the Joplin note title |
| `url` | `str` | yes | — | Becomes the note body (raw URL, as expected by the processor) |
| `fabric_pattern` | `str` | yes | — | Bare instruction name, e.g. `"summarize"`. The domain prefixes `fabric_` when tagging. |
| `notebook` | `str` | no | `"mailbox"` | Name of the target Joplin notebook |

### Result types (`src/domain/model/result.py`)

```python
class CreatedNote(BaseModel):
    note_id: str
    note_title: str

class ImportFailure(BaseModel):
    note_title: str
    url: str
    reason: str

class ImportResult(BaseModel):
    created: list[CreatedNote]
    failed: list[ImportFailure]
```

## Port Contract

One method added to the existing `NoteRepository` port (`src/ports/note_repository.py`):

```python
@abstractmethod
def create_note(self, title: str, body: str, notebook_name: str, tag_titles: list[str]) -> str:
    """Create a note and return its ID. Notebook resolution is an adapter detail."""
    ...
```

The domain passes a notebook name; the adapter resolves it to a Joplin folder ID internally.

## Domain Service

`NoteImporter` (`src/domain/services/note_importer.py`) depends solely on `NoteRepository`. It mirrors the structure of `NoteProcessor`: iterates entries, continues on failure, and returns an `ImportResult`.

```python
class NoteImporter:
    def __init__(self, note_repository: NoteRepository) -> None: ...

    def import_all(self, entries: list[NoteImportEntry]) -> ImportResult:
        # for each entry:
        #   tag = [f"{FABRIC_TAG_PREFIX}{entry.fabric_pattern}"]
        #   note_id = self._note_repository.create_note(
        #       entry.title, entry.url, entry.notebook, tag
        #   )
        #   append CreatedNote or ImportFailure
```

## Adapter

`JoplinNoteRepository.create_note` in `src/adapters/joplin/note_repository.py`:

1. `GET /folders` — find the folder whose `title` matches `notebook_name`. Raise if not found.
2. `POST /notes` — create the note with `title`, `body` (raw URL), `parent_id` (resolved folder ID), and `tags`.

Tag attachment follows the same HTTP pattern already used by `add_tag`.

## API

New router `src/api/routers/import.py`:

```
POST /import
Body:    list[NoteImportEntry]
Returns: ImportResult
```

`NoteImporter` is resolved from the container via the same FastAPI dependency injection pattern used by the `process` router.

## CLI

New subcommand added to `src/cli/main.py`:

```
joplin-note-creator import <file.json>
```

- Reads and deserialises the JSON file
- POSTs the payload to `POST /import`
- Prints a summary: created count, failed count, and failure reasons

The CLI does not validate or interpret the JSON — it passes it through to the API.

## Container

`NoteImporter` is wired in `src/container.py` alongside `NoteProcessor`, receiving the same `NoteRepository` instance.

## Data Flow

```
CLI reads JSON file
  → POST /import (list[NoteImportEntry])
    → NoteImporter.import_all
      → NoteRepository.create_note (per entry)
        → Joplin: GET /folders (resolve name → id)
        → Joplin: POST /notes (title, body=url, parent_id, tags=[fabric_<pattern>])
      → collect CreatedNote / ImportFailure
    → ImportResult
  → CLI prints summary
```

## Error Handling

Per-entry failures (notebook not found, Joplin unreachable, etc.) are caught, recorded as `ImportFailure`, and the loop continues. The final `ImportResult` reports everything.

## Testing Strategy

- Unit tests for `NoteImporter`: mock `NoteRepository`, verify correct calls and result assembly
- Unit tests for `NoteImportEntry`: field defaults and validation
- API tests for `POST /import`: mock `NoteImporter`, verify request/response contract
- Integration tests (opt-in via `JOPLIN_INTEGRATION=1`): real Joplin instance, verify notes appear with correct tags and notebook

## Documentation

A new section in `README.md` covering:

- Purpose: bulk-creating notes from a JSON file as an alternative to manual browser clipping
- JSON file format with a full example showing multiple entries (mixed notebooks, mixed fabric patterns, some with explicit notebook, one using the default)
- CLI usage: `joplin-note-creator import <file.json>`
- Output description: what a success summary and a partial-failure summary look like
- Cross-reference to the existing "Daily flow" and `process` command to make clear this feeds into the existing pipeline

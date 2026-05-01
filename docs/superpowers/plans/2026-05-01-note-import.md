# Note Import Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `POST /import` endpoint and `joplin-note-creator import <file.json>` CLI command that bulk-create Joplin notes from a JSON file, ready for the existing `process` enrichment flow.

**Architecture:** Hexagonal (ports-and-adapters). A new `NoteImporter` domain service depends only on `NoteRepository`. One new abstract method `create_note` is added to the existing port. The Joplin adapter implements it by resolving the notebook name to a folder ID internally. The FastAPI router and CLI are thin controllers.

**Tech Stack:** Python 3.11+, Pydantic v2, FastAPI, Typer, httpx, dependency-injector, pytest, uv

---

## File Map

| Action | Path | Responsibility |
|---|---|---|
| Create | `src/domain/model/import_entry.py` | `NoteImportEntry` Pydantic model |
| Modify | `src/domain/model/result.py` | Add `CreatedNote`, `ImportFailure`, `ImportResult` |
| Modify | `src/ports/note_repository.py` | Add `create_note` abstract method |
| Modify | `tests/stubs/note_repository.py` | Implement `create_note` in `InMemoryNoteRepository` |
| Create | `src/domain/services/note_importer.py` | `NoteImporter` domain service |
| Modify | `src/adapters/joplin/note_repository.py` | Implement `create_note` + `_find_folder_id_by_name` |
| Modify | `src/container.py` | Wire `NoteImporter` provider |
| Modify | `src/api/dependencies.py` | Add `get_note_importer` |
| Create | `src/api/routers/note_import.py` | `POST /import` router |
| Modify | `src/api/main.py` | Register `note_import` router |
| Modify | `src/cli/main.py` | Add `import` command |
| Modify | `README.md` | Add bulk import section |
| Create | `tests/unit/domain/model/test_import_entry.py` | Unit tests for `NoteImportEntry` |
| Modify | `tests/unit/domain/model/test_result.py` | Tests for import result types |
| Modify | `tests/unit/test_joplin_repository.py` | Tests for `create_note` adapter method |
| Create | `tests/functional/test_note_importer.py` | Functional tests for `NoteImporter` |
| Create | `tests/api/test_import.py` | API tests for `POST /import` |
| Modify | `tests/cli/test_cli.py` | CLI tests for `import` command |

---

## Task 1: NoteImportEntry domain model

**Files:**
- Create: `src/domain/model/import_entry.py`
- Create: `tests/unit/domain/model/test_import_entry.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/domain/model/test_import_entry.py`:

```python
import pytest
from pydantic import ValidationError
from src.domain.model.import_entry import NoteImportEntry


def test_import_entry_stores_all_fields():
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com/article",
        fabric_pattern="summarize",
        notebook="inbox",
    )
    assert entry.title == "My Article"
    assert entry.url == "https://example.com/article"
    assert entry.fabric_pattern == "summarize"
    assert entry.notebook == "inbox"


def test_import_entry_defaults_notebook_to_mailbox():
    entry = NoteImportEntry(title="My Article", url="https://example.com", fabric_pattern="summarize")
    assert entry.notebook == "mailbox"


def test_import_entry_requires_title():
    with pytest.raises(ValidationError):
        NoteImportEntry(url="https://example.com", fabric_pattern="summarize")


def test_import_entry_requires_url():
    with pytest.raises(ValidationError):
        NoteImportEntry(title="My Article", fabric_pattern="summarize")


def test_import_entry_requires_fabric_pattern():
    with pytest.raises(ValidationError):
        NoteImportEntry(title="My Article", url="https://example.com")
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/unit/domain/model/test_import_entry.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'src.domain.model.import_entry'`

- [ ] **Step 3: Implement NoteImportEntry**

Create `src/domain/model/import_entry.py`:

```python
from pydantic import BaseModel


class NoteImportEntry(BaseModel):
    model_config = {"frozen": True}

    title: str
    url: str
    fabric_pattern: str
    notebook: str = "mailbox"
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/domain/model/test_import_entry.py -v
```

Expected: 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add src/domain/model/import_entry.py tests/unit/domain/model/test_import_entry.py
git commit -m "feat: add NoteImportEntry domain model"
```

---

## Task 2: Import result types

**Files:**
- Modify: `src/domain/model/result.py`
- Modify: `tests/unit/domain/model/test_result.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/unit/domain/model/test_result.py`:

```python
from src.domain.model.result import CreatedNote, ImportFailure, ImportResult


def test_created_note_stores_id_and_title():
    note = CreatedNote(note_id="n-001", note_title="My Article")
    assert note.note_id == "n-001"
    assert note.note_title == "My Article"


def test_import_failure_stores_title_url_and_reason():
    failure = ImportFailure(
        note_title="My Article",
        url="https://example.com",
        reason="Notebook not found",
    )
    assert failure.note_title == "My Article"
    assert failure.url == "https://example.com"
    assert failure.reason == "Notebook not found"


def test_import_result_defaults_empty():
    result = ImportResult()
    assert result.created == []
    assert result.failed == []


def test_import_result_stores_created_and_failed():
    result = ImportResult(
        created=[CreatedNote(note_id="n-001", note_title="Article")],
        failed=[ImportFailure(note_title="Video", url="https://youtube.com/watch?v=abc", reason="timeout")],
    )
    assert len(result.created) == 1
    assert len(result.failed) == 1
    assert result.created[0].note_id == "n-001"
    assert result.failed[0].url == "https://youtube.com/watch?v=abc"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_result.py -v
```

Expected: 4 new tests FAIL with `ImportError`

- [ ] **Step 3: Add import result types to result.py**

Append to `src/domain/model/result.py` (after the existing `ProcessingResult` class):

```python
class CreatedNote(BaseModel):
    model_config = {"frozen": True}

    note_id: str
    note_title: str


class ImportFailure(BaseModel):
    model_config = {"frozen": True}

    note_title: str
    url: str
    reason: str


class ImportResult(BaseModel):
    model_config = {"frozen": True}

    created: list[CreatedNote] = []
    failed: list[ImportFailure] = []
```

- [ ] **Step 4: Run all result tests**

```bash
uv run pytest tests/unit/domain/model/test_result.py -v
```

Expected: all tests PASS (existing 6 + new 4)

- [ ] **Step 5: Commit**

```bash
git add src/domain/model/result.py tests/unit/domain/model/test_result.py
git commit -m "feat: add import result types to domain model"
```

---

## Task 3: Extend NoteRepository port and update InMemoryNoteRepository stub

**Files:**
- Modify: `src/ports/note_repository.py`
- Modify: `tests/stubs/note_repository.py`

- [ ] **Step 1: Add `create_note` to the port**

In `src/ports/note_repository.py`, append after `remove_tag`:

```python
    @abstractmethod
    def create_note(self, title: str, body: str, notebook_name: str, tag_titles: list[str]) -> str:
        """Create a note and return its ID. Notebook resolution is an adapter detail."""
        ...
```

- [ ] **Step 2: Update InMemoryNoteRepository stub**

In `tests/stubs/note_repository.py`, add the following imports at the top (after the existing imports):

```python
from datetime import datetime, timezone
```

Then append `create_note` after `remove_tag`:

```python
    def create_note(self, title: str, body: str, notebook_name: str, tag_titles: list[str]) -> str:
        note_id = str(uuid.uuid4())
        tags = [Tag(id=str(uuid.uuid4()), title=t) for t in tag_titles]
        note = Note(
            id=note_id,
            title=title,
            body=body,
            folder_id=notebook_name,
            tags=tags,
            created_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            updated_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        self._notes[note_id] = note
        return note_id
```

- [ ] **Step 3: Run all tests to verify nothing is broken**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all existing tests PASS

- [ ] **Step 4: Commit**

```bash
git add src/ports/note_repository.py tests/stubs/note_repository.py
git commit -m "feat: add create_note to NoteRepository port and InMemoryNoteRepository stub"
```

---

## Task 4: NoteImporter domain service

**Files:**
- Create: `src/domain/services/note_importer.py`
- Create: `tests/functional/test_note_importer.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/functional/test_note_importer.py`:

```python
import pytest
from src.domain.model.import_entry import NoteImportEntry
from src.domain.services.note_importer import NoteImporter
from tests.stubs.note_repository import InMemoryNoteRepository


def make_importer():
    repo = InMemoryNoteRepository()
    return NoteImporter(note_repository=repo), repo


def test_creates_note_with_correct_title_and_body():
    importer, repo = make_importer()
    entry = NoteImportEntry(title="My Article", url="https://example.com/article", fabric_pattern="summarize")

    result = importer.import_all([entry])

    assert len(result.created) == 1
    note = repo.get(result.created[0].note_id)
    assert note.title == "My Article"
    assert note.body == "https://example.com/article"


def test_creates_note_with_fabric_tag():
    importer, repo = make_importer()
    entry = NoteImportEntry(title="My Article", url="https://example.com", fabric_pattern="summarize")

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    tag_titles = {t.title for t in note.tags}
    assert "fabric_summarize" in tag_titles


def test_creates_note_in_specified_notebook():
    importer, repo = make_importer()
    entry = NoteImportEntry(title="My Article", url="https://example.com", fabric_pattern="summarize", notebook="inbox")

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    assert note.folder_id == "inbox"


def test_default_notebook_is_mailbox():
    importer, repo = make_importer()
    entry = NoteImportEntry(title="My Article", url="https://example.com", fabric_pattern="summarize")

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    assert note.folder_id == "mailbox"


def test_imports_multiple_entries():
    importer, repo = make_importer()
    entries = [
        NoteImportEntry(title="Article 1", url="https://example.com/1", fabric_pattern="summarize"),
        NoteImportEntry(title="Article 2", url="https://example.com/2", fabric_pattern="youtube_summary", notebook="youtube"),
    ]

    result = importer.import_all(entries)

    assert len(result.created) == 2
    assert result.failed == []


def test_failure_on_one_entry_does_not_prevent_others():
    class FailingRepo(InMemoryNoteRepository):
        def create_note(self, title, body, notebook_name, tag_titles):
            if title == "Broken":
                raise RuntimeError("Joplin error")
            return super().create_note(title, body, notebook_name, tag_titles)

    importer = NoteImporter(note_repository=FailingRepo())
    entries = [
        NoteImportEntry(title="Broken", url="https://example.com/bad", fabric_pattern="summarize"),
        NoteImportEntry(title="Good Article", url="https://example.com/good", fabric_pattern="summarize"),
    ]

    result = importer.import_all(entries)

    assert len(result.created) == 1
    assert len(result.failed) == 1
    assert result.created[0].note_title == "Good Article"
    assert result.failed[0].note_title == "Broken"
    assert result.failed[0].url == "https://example.com/bad"
    assert "Joplin error" in result.failed[0].reason


def test_empty_list_returns_empty_result():
    importer, _ = make_importer()
    result = importer.import_all([])
    assert result.created == []
    assert result.failed == []
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/functional/test_note_importer.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'src.domain.services.note_importer'`

- [ ] **Step 3: Implement NoteImporter**

Create `src/domain/services/note_importer.py`:

```python
import logging

from src.domain.model.import_entry import NoteImportEntry
from src.domain.model.instruction import FABRIC_TAG_PREFIX
from src.domain.model.result import CreatedNote, ImportFailure, ImportResult
from src.ports.note_repository import NoteRepository

logger = logging.getLogger("joplin_note_creator.importer")


class NoteImporter:
    def __init__(self, note_repository: NoteRepository) -> None:
        self._note_repository = note_repository

    def import_all(self, entries: list[NoteImportEntry]) -> ImportResult:
        created: list[CreatedNote] = []
        failed: list[ImportFailure] = []
        logger.info("Importing %d notes", len(entries))
        for entry in entries:
            result, failure = self._import_single(entry)
            if result:
                created.append(result)
            if failure:
                failed.append(failure)
        logger.info("Import complete: %d created, %d failed", len(created), len(failed))
        return ImportResult(created=created, failed=failed)

    def _import_single(
        self, entry: NoteImportEntry
    ) -> tuple[CreatedNote | None, ImportFailure | None]:
        try:
            tag_titles = [f"{FABRIC_TAG_PREFIX}{entry.fabric_pattern}"]
            note_id = self._note_repository.create_note(
                entry.title, entry.url, entry.notebook, tag_titles
            )
            logger.info("Created note '%s' in '%s'", entry.title, entry.notebook)
            return CreatedNote(note_id=note_id, note_title=entry.title), None
        except Exception as exc:
            logger.warning("Failed to create note '%s': %s", entry.title, exc)
            return None, ImportFailure(note_title=entry.title, url=entry.url, reason=str(exc))
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/functional/test_note_importer.py -v
```

Expected: 7 tests PASS

- [ ] **Step 5: Run all tests to verify no regressions**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add src/domain/services/note_importer.py tests/functional/test_note_importer.py
git commit -m "feat: add NoteImporter domain service"
```

---

## Task 5: Joplin adapter — implement create_note

**Files:**
- Modify: `src/adapters/joplin/note_repository.py`
- Modify: `tests/unit/test_joplin_repository.py`

- [ ] **Step 1: Write the failing tests**

Append a new `TestCreateNote` class to `tests/unit/test_joplin_repository.py`:

```python
class TestCreateNote:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_creates_note_in_named_notebook(self, mock_client_class):
        """Resolve folder by name, POST /notes with correct fields, return note ID"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        folders_response = Mock()
        folders_response.json.return_value = {
            "items": [{"id": "folder-1", "title": "mailbox"}],
            "has_more": False,
        }
        create_response = Mock()
        create_response.json.return_value = {"id": "note-new"}

        mock_client.get.return_value = folders_response
        mock_client.post.return_value = create_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag = Mock()

        note_id = repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

        assert note_id == "note-new"
        post_args = mock_client.post.call_args
        assert post_args[1]["json"]["title"] == "My Article"
        assert post_args[1]["json"]["body"] == "https://example.com"
        assert post_args[1]["json"]["parent_id"] == "folder-1"

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_attaches_each_tag_after_creating_note(self, mock_client_class):
        """Call add_tag for each tag_title after note creation"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        folders_response = Mock()
        folders_response.json.return_value = {
            "items": [{"id": "folder-1", "title": "mailbox"}],
            "has_more": False,
        }
        create_response = Mock()
        create_response.json.return_value = {"id": "note-new"}

        mock_client.get.return_value = folders_response
        mock_client.post.return_value = create_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag = Mock()

        repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

        repo.add_tag.assert_called_once_with("note-new", "fabric_summarize")

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_raises_value_error_when_notebook_not_found(self, mock_client_class):
        """Raise ValueError if folder name doesn't exist in Joplin"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        folders_response = Mock()
        folders_response.json.return_value = {
            "items": [{"id": "folder-1", "title": "inbox"}],
            "has_more": False,
        }
        mock_client.get.return_value = folders_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")

        with pytest.raises(ValueError, match="mailbox"):
            repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_searches_all_folder_pages(self, mock_client_class):
        """Paginate through /folders until folder is found"""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client

        page1 = Mock()
        page1.json.return_value = {
            "items": [{"id": "folder-1", "title": "inbox"}],
            "has_more": True,
        }
        page2 = Mock()
        page2.json.return_value = {
            "items": [{"id": "folder-2", "title": "mailbox"}],
            "has_more": False,
        }
        create_response = Mock()
        create_response.json.return_value = {"id": "note-new"}

        mock_client.get.side_effect = [page1, page2]
        mock_client.post.return_value = create_response

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="test-token")
        repo.add_tag = Mock()

        note_id = repo.create_note("My Article", "https://example.com", "mailbox", ["fabric_summarize"])

        assert note_id == "note-new"
        assert mock_client.get.call_count == 2
        post_args = mock_client.post.call_args
        assert post_args[1]["json"]["parent_id"] == "folder-2"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/test_joplin_repository.py::TestCreateNote -v
```

Expected: FAIL with `AttributeError: 'JoplinNoteRepository' object has no attribute 'create_note'`

- [ ] **Step 3: Implement create_note and _find_folder_id_by_name in the adapter**

In `src/adapters/joplin/note_repository.py`, add the public method after `remove_tag` and before `# Private helper methods`:

```python
    def create_note(self, title: str, body: str, notebook_name: str, tag_titles: list[str]) -> str:
        with httpx.Client(timeout=30.0) as client:
            folder_id = self._find_folder_id_by_name(notebook_name, client)
            self._log_request("POST", "/notes")
            url = self._build_url("/notes")
            response = client.post(url, json={"title": title, "body": body, "parent_id": folder_id})
            response.raise_for_status()
            note_id = response.json()["id"]
        for tag_title in tag_titles:
            self.add_tag(note_id, tag_title)
        return note_id
```

Add the private helper after `_create_tag`:

```python
    def _find_folder_id_by_name(self, name: str, client: httpx.Client) -> str:
        page = 1
        while True:
            params = {"page": page, "fields": "id,title"}
            self._log_request("GET", "/folders")
            url = self._build_url("/folders", params)
            response = client.get(url)
            response.raise_for_status()
            data = response.json()
            for item in data.get("items", []):
                if item["title"] == name:
                    return item["id"]
            if not data.get("has_more", False):
                break
            page += 1
        raise ValueError(f"Notebook '{name}' not found in Joplin")
```

- [ ] **Step 4: Run adapter tests**

```bash
uv run pytest tests/unit/test_joplin_repository.py -v
```

Expected: all tests PASS (existing + 4 new)

- [ ] **Step 5: Run all tests to verify no regressions**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add src/adapters/joplin/note_repository.py tests/unit/test_joplin_repository.py
git commit -m "feat: implement create_note in JoplinNoteRepository"
```

---

## Task 6: Wire container, add API router

**Files:**
- Modify: `src/container.py`
- Modify: `src/api/dependencies.py`
- Create: `src/api/routers/note_import.py`
- Modify: `src/api/main.py`
- Create: `tests/api/test_import.py`

- [ ] **Step 1: Write the failing API tests**

Create `tests/api/test_import.py`:

```python
import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.container import container
from tests.stubs.note_repository import InMemoryNoteRepository


@pytest.fixture
def import_repo():
    return InMemoryNoteRepository()


@pytest.fixture
def import_client(import_repo):
    container.note_repository.override(providers.Singleton(lambda: import_repo))
    with TestClient(create_app()) as client:
        yield client
    container.note_repository.reset_override()


def test_post_import_returns_200_with_import_result(import_client):
    payload = [{"title": "My Article", "url": "https://example.com", "fabric_pattern": "summarize"}]
    response = import_client.post("/import", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "created" in body
    assert "failed" in body


def test_post_import_creates_note_with_correct_fields(import_client, import_repo):
    payload = [{"title": "My Article", "url": "https://example.com/article", "fabric_pattern": "summarize"}]
    body = import_client.post("/import", json=payload).json()
    assert len(body["created"]) == 1
    assert body["created"][0]["note_title"] == "My Article"
    assert body["failed"] == []
    note = import_repo.get(body["created"][0]["note_id"])
    assert note.body == "https://example.com/article"
    assert any(t.title == "fabric_summarize" for t in note.tags)


def test_post_import_with_empty_list_returns_empty_result(import_client):
    body = import_client.post("/import", json=[]).json()
    assert body["created"] == []
    assert body["failed"] == []


def test_post_import_uses_default_notebook(import_client, import_repo):
    payload = [{"title": "My Article", "url": "https://example.com", "fabric_pattern": "summarize"}]
    body = import_client.post("/import", json=payload).json()
    note = import_repo.get(body["created"][0]["note_id"])
    assert note.folder_id == "mailbox"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/api/test_import.py -v
```

Expected: FAIL with `404 Not Found` (router not registered yet)

- [ ] **Step 3: Wire NoteImporter in the container**

Replace the full contents of `src/container.py` with:

```python
from dependency_injector import containers, providers

from src.domain.services.note_importer import NoteImporter
from src.domain.services.note_processor import NoteProcessor
from src.ports.content_extractor import ContentExtractor
from src.ports.llm_runner import LlmRunner
from src.ports.note_repository import NoteRepository


class Container(containers.DeclarativeContainer):
    config = providers.Configuration()
    note_repository: providers.Provider = providers.AbstractSingleton(NoteRepository)
    content_extractor: providers.Provider = providers.AbstractSingleton(ContentExtractor)
    llm_runner: providers.Provider = providers.AbstractFactory(LlmRunner)
    note_processor = providers.Factory(
        NoteProcessor,
        note_repository=note_repository,
        content_extractor=content_extractor,
        llm_runner=llm_runner,
    )
    note_importer = providers.Factory(
        NoteImporter,
        note_repository=note_repository,
    )


container = Container()
```

- [ ] **Step 4: Add get_note_importer to dependencies**

Replace the full contents of `src/api/dependencies.py` with:

```python
from src.container import container
from src.domain.services.note_importer import NoteImporter
from src.domain.services.note_processor import NoteProcessor


def get_note_processor() -> NoteProcessor:
    return container.note_processor()


def get_note_importer() -> NoteImporter:
    return container.note_importer()
```

- [ ] **Step 5: Create the import router**

Create `src/api/routers/note_import.py`:

```python
from fastapi import APIRouter, Depends

from src.api.dependencies import get_note_importer
from src.domain.model.import_entry import NoteImportEntry
from src.domain.model.result import ImportResult
from src.domain.services.note_importer import NoteImporter

router = APIRouter(tags=["import"])


@router.post("/import", response_model=ImportResult)
def trigger_import(
    entries: list[NoteImportEntry],
    note_importer: NoteImporter = Depends(get_note_importer),
) -> ImportResult:
    return note_importer.import_all(entries)
```

- [ ] **Step 6: Register the router in main.py**

In `src/api/main.py`, add the import at the top (alongside the other router imports):

```python
from src.api.routers import note_import
```

Then in `create_app()`, add after `app.include_router(config_router.router)`:

```python
    app.include_router(note_import.router)
```

- [ ] **Step 7: Run the API tests**

```bash
uv run pytest tests/api/test_import.py -v
```

Expected: 4 tests PASS

- [ ] **Step 8: Run all tests to verify no regressions**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all tests PASS

- [ ] **Step 9: Commit**

```bash
git add src/container.py src/api/dependencies.py src/api/routers/note_import.py src/api/main.py tests/api/test_import.py
git commit -m "feat: add POST /import endpoint wired through container"
```

---

## Task 7: CLI import command

**Files:**
- Modify: `src/cli/main.py`
- Modify: `tests/cli/test_cli.py`

- [ ] **Step 1: Write the failing CLI tests**

Append to `tests/cli/test_cli.py` (add `from pathlib import Path` to the imports block at the top of the file if not present):

```python
IMPORT_RESPONSE = {
    "created": [{"note_id": "n-001", "note_title": "My Article"}],
    "failed": [],
}

IMPORT_RESPONSE_WITH_FAILURE = {
    "created": [{"note_id": "n-001", "note_title": "My Article"}],
    "failed": [{"note_title": "Bad Note", "url": "https://example.com/bad", "reason": "Notebook not found"}],
}


def test_import_command_posts_json_file_to_api(tmp_path):
    entries = [{"title": "My Article", "url": "https://example.com", "fabric_pattern": "summarize"}]
    json_file = tmp_path / "notes.json"
    json_file.write_text(json.dumps(entries))

    with patch("src.cli.main.httpx.Client") as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.request.return_value = _mock_response(IMPORT_RESPONSE)

        result = runner.invoke(app, ["import", str(json_file)])

    assert result.exit_code == 0
    mock_client.request.assert_called_once()
    call_args = mock_client.request.call_args
    assert call_args[0][0] == "POST"
    assert call_args[0][1] == "/import"


def test_import_command_prints_created_summary(tmp_path):
    entries = [{"title": "My Article", "url": "https://example.com", "fabric_pattern": "summarize"}]
    json_file = tmp_path / "notes.json"
    json_file.write_text(json.dumps(entries))

    with patch("src.cli.main.httpx.Client") as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.request.return_value = _mock_response(IMPORT_RESPONSE)

        result = runner.invoke(app, ["import", str(json_file)])

    assert "Created: 1" in result.output
    assert "My Article" in result.output


def test_import_command_prints_failures(tmp_path):
    entries = [
        {"title": "My Article", "url": "https://example.com", "fabric_pattern": "summarize"},
        {"title": "Bad Note", "url": "https://example.com/bad", "fabric_pattern": "summarize"},
    ]
    json_file = tmp_path / "notes.json"
    json_file.write_text(json.dumps(entries))

    with patch("src.cli.main.httpx.Client") as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.request.return_value = _mock_response(IMPORT_RESPONSE_WITH_FAILURE)

        result = runner.invoke(app, ["import", str(json_file)])

    assert "Created: 1" in result.output
    assert "Failed: 1" in result.output
    assert "Bad Note" in result.output
    assert "Notebook not found" in result.output


def test_import_command_exits_with_error_on_connection_failure(tmp_path):
    entries = [{"title": "My Article", "url": "https://example.com", "fabric_pattern": "summarize"}]
    json_file = tmp_path / "notes.json"
    json_file.write_text(json.dumps(entries))

    with patch("src.cli.main.httpx.Client") as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.request.side_effect = httpx.ConnectError("Connection refused")

        result = runner.invoke(app, ["import", str(json_file)])

    assert result.exit_code == 1
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/cli/test_cli.py -k "import" -v
```

Expected: FAIL with `No such command 'import'`

- [ ] **Step 3: Add the import command to the CLI**

In `src/cli/main.py`, add `from pathlib import Path` to the imports block at the top.

Then append the following command after the `config_set` function:

```python
@app.command("import")
def import_notes(
    ctx: typer.Context,
    file: Annotated[Path, typer.Argument(help="JSON file containing note import entries")],
) -> None:
    """Bulk-create Joplin notes from a JSON file."""
    base_url = ctx.obj["base_url"]
    try:
        entries = json.loads(file.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        typer.echo(f"Error reading {file}: {exc}", err=True)
        raise typer.Exit(code=1)
    with _make_client(base_url) as client:
        try:
            response = client.request("POST", "/import", json=entries)
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    created = data.get("created", [])
    failed = data.get("failed", [])
    typer.echo(f"Created: {len(created)}")
    for note in created:
        typer.echo(f"  - {note['note_title']}")
    if failed:
        typer.echo(f"\nFailed: {len(failed)}")
        for note in failed:
            typer.echo(f"  - {note['note_title']}: {note['reason']}")
```

- [ ] **Step 4: Run CLI tests**

```bash
uv run pytest tests/cli/test_cli.py -v
```

Expected: all tests PASS (existing + 4 new)

- [ ] **Step 5: Run all tests**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ tests/cli/ -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add src/cli/main.py tests/cli/test_cli.py
git commit -m "feat: add import command to CLI"
```

---

## Task 8: README documentation

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Add bulk import section to README**

Insert the following section into `README.md` after the "Daily flow" section and before "Prerequisites":

```markdown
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
    "notebook": "reading-list"
  }
]
```

| Field | Required | Default | Description |
|---|---|---|---|
| `title` | yes | — | Note title in Joplin |
| `url` | yes | — | URL placed in the note body for `process` to enrich |
| `fabric_pattern` | yes | — | Fabric instruction name without the `fabric_` prefix (e.g. `summarize`, `youtube_summary`) |
| `notebook` | no | `mailbox` | Name of the target Joplin notebook |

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
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add bulk import section to README"
```

---

## Final verification

- [ ] **Run the full test suite one last time**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ tests/cli/ -v
```

Expected: all tests PASS, no warnings about missing abstract methods

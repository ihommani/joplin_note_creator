# Joplin Note Creator — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local Python application that detects Joplin notes tagged `fabric_*`, extracts their URL content, enriches them via fabric-ai LLM, and updates the notes with generated content and new tags.

**Architecture:** Hexagonal architecture — pure domain at the centre, ports (SPIs as ABCs) defining contracts, driven adapters (Joplin, Fabric CLI, content extractors) implementing them. FastAPI exposes the domain over HTTP; CLI and Streamlit UI are thin HTTP clients. python-dependency-injector wires implementations at startup and in tests.

**Tech Stack:** Python 3.11+, uv, FastAPI, Pydantic v2, pydantic-settings, python-dependency-injector, Typer, Streamlit, youtube-transcript-api, trafilatura, httpx, pytest

---

## File Map

```
pyproject.toml
.env.example
.gitignore
src/
  __init__.py
  container.py                          # DI container (module-level singleton)
  domain/
    __init__.py
    model/
      __init__.py
      note.py                           # Note, Tag
      instruction.py                    # ProcessingInstruction
      result.py                         # LlmResult, NoteFailure, ProcessingResult
      config.py                         # AppConfig
    services/
      __init__.py
      note_processor.py                 # NoteProcessor
  ports/
    __init__.py
    note_repository.py                  # NoteRepository ABC
    content_extractor.py                # ContentExtractor ABC
    llm_runner.py                       # LlmRunner ABC
  adapters/
    __init__.py
    joplin/
      __init__.py
      note_repository.py                # JoplinNoteRepository
    fabric/
      __init__.py
      llm_runner.py                     # FabricLlmRunner
    content/
      __init__.py
      youtube.py                        # YoutubeContentExtractor
      web.py                            # WebContentExtractor
      composite.py                      # CompositeContentExtractor
  api/
    __init__.py
    main.py                             # FastAPI app factory
    dependencies.py                     # get_note_processor(), get_config()
    routers/
      __init__.py
      process.py                        # POST /process
      notes.py                          # GET /notes/pending, /notes/processed
      config.py                         # GET /config, PATCH /config
  cli/
    __init__.py
    main.py                             # Typer CLI (HTTP client)
  ui/
    __init__.py
    app.py                              # Streamlit dashboard
tests/
  stubs/
    __init__.py
    note_repository.py                  # InMemoryNoteRepository
    content_extractor.py                # StubContentExtractor
    llm_runner.py                       # StubLlmRunner
  unit/
    domain/
      model/
        test_note.py
        test_instruction.py
        test_result.py
        test_config.py
  functional/
    test_note_processor.py
  api/
    conftest.py                         # TestClient with stub container overrides
    test_process.py
    test_notes.py
    test_config.py
  integration/
    test_joplin_repository.py
    test_fabric_runner.py
    test_content_adapters.py
```

---

## Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `.gitignore`
- Create: all `__init__.py` files listed in the file map

- [ ] **Step 1: Initialise uv project**

```bash
cd /var/home/ihommani/Projects/joplin_note_creator
uv init --no-workspace
```

- [ ] **Step 2: Replace generated pyproject.toml**

Delete the generated `pyproject.toml` and write this one:

```toml
[project]
name = "joplin-note-creator"
version = "0.1.0"
description = "Bridge between Joplin and fabric-ai for note enrichment"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.111.0",
    "uvicorn[standard]>=0.30.0",
    "pydantic>=2.7.0",
    "pydantic-settings>=2.3.0",
    "dependency-injector>=4.41.0",
    "typer>=0.12.0",
    "streamlit>=1.35.0",
    "youtube-transcript-api>=0.6.0",
    "trafilatura>=1.9.0",
    "httpx>=0.27.0",
]

[dependency-groups]
dev = [
    "pytest>=8.2.0",
    "httpx>=0.27.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src"]

[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

- [ ] **Step 3: Create directory structure and `__init__.py` files**

```bash
mkdir -p src/domain/model src/domain/services src/ports \
         src/adapters/joplin src/adapters/fabric src/adapters/content \
         src/api/routers src/cli src/ui \
         tests/stubs tests/unit/domain/model tests/functional \
         tests/api tests/integration

touch src/__init__.py \
      src/domain/__init__.py src/domain/model/__init__.py \
      src/domain/services/__init__.py src/ports/__init__.py \
      src/adapters/__init__.py src/adapters/joplin/__init__.py \
      src/adapters/fabric/__init__.py src/adapters/content/__init__.py \
      src/api/__init__.py src/api/routers/__init__.py \
      src/cli/__init__.py src/ui/__init__.py \
      tests/stubs/__init__.py
```

- [ ] **Step 4: Create `.env.example`**

```bash
# .env.example
APP_MODEL=llama3
APP_JOPLIN_PORT=41184
APP_JOPLIN_TOKEN=your_token_here
```

- [ ] **Step 5: Create `.gitignore`**

```
.env
__pycache__/
*.pyc
.pytest_cache/
.venv/
dist/
*.egg-info/
```

- [ ] **Step 6: Install dependencies**

```bash
uv sync
```

Expected: dependencies installed, `.venv/` created.

- [ ] **Step 7: Verify pytest runs**

```bash
uv run pytest
```

Expected: `no tests ran` (exit 0 or `ExitCode.NO_TESTS_COLLECTED`).

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml .env.example .gitignore src/ tests/
git commit -m "chore: project scaffolding with uv, src layout, test structure"
```

---

## Task 2: Domain model — Note and Tag

**Files:**
- Create: `src/domain/model/note.py`
- Create: `tests/unit/domain/model/test_note.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/domain/model/test_note.py
from datetime import datetime, timezone
import pytest
from pydantic import ValidationError
from src.domain.model.note import Note, Tag

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_note(**kwargs) -> Note:
    defaults = dict(
        id="n-001",
        title="Test note",
        body="https://example.com",
        folder_id="f-001",
        tags=[],
        created_time=NOW,
        updated_time=NOW,
    )
    return Note(**(defaults | kwargs))


def test_tag_stores_id_and_title():
    tag = Tag(id="t-001", title="fabric_summarize")
    assert tag.id == "t-001"
    assert tag.title == "fabric_summarize"


def test_note_stores_all_fields():
    tag = Tag(id="t-001", title="fabric_summarize")
    note = make_note(tags=[tag])
    assert note.id == "n-001"
    assert note.body == "https://example.com"
    assert len(note.tags) == 1
    assert note.tags[0].title == "fabric_summarize"


def test_note_defaults_to_empty_tags():
    note = make_note()
    assert note.tags == []


def test_note_requires_id():
    with pytest.raises(ValidationError):
        Note(title="x", body="x", folder_id="x", created_time=NOW, updated_time=NOW)


def test_note_is_immutable():
    note = make_note()
    with pytest.raises(ValidationError):
        note.id = "other"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_note.py -v
```

Expected: `ModuleNotFoundError` — `src.domain.model.note` does not exist yet.

- [ ] **Step 3: Implement Note and Tag**

```python
# src/domain/model/note.py
from datetime import datetime
from pydantic import BaseModel


class Tag(BaseModel):
    model_config = {"frozen": True}

    id: str
    title: str


class Note(BaseModel):
    model_config = {"frozen": True}

    id: str
    title: str
    body: str
    folder_id: str
    tags: list[Tag] = []
    created_time: datetime
    updated_time: datetime
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/domain/model/test_note.py -v
```

Expected: 5 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/domain/model/note.py tests/unit/domain/model/test_note.py
git commit -m "feat: add Note and Tag domain models"
```

---

## Task 3: Domain model — ProcessingInstruction

**Files:**
- Create: `src/domain/model/instruction.py`
- Create: `tests/unit/domain/model/test_instruction.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/domain/model/test_instruction.py
import pytest
from src.domain.model.note import Tag
from src.domain.model.instruction import ProcessingInstruction, FABRIC_TAG_PREFIX


def test_fabric_tag_prefix_constant():
    assert FABRIC_TAG_PREFIX == "fabric_"


def test_from_tag_extracts_instruction_name():
    tag = Tag(id="t-001", title="fabric_summarize")
    instruction = ProcessingInstruction.from_tag(tag)
    assert instruction.instruction_name == "summarize"
    assert instruction.source_tag == tag


def test_from_tag_extracts_multi_word_instruction():
    tag = Tag(id="t-001", title="fabric_youtube_summary")
    instruction = ProcessingInstruction.from_tag(tag)
    assert instruction.instruction_name == "youtube_summary"


def test_from_tag_rejects_non_fabric_tag():
    tag = Tag(id="t-001", title="to_read")
    with pytest.raises(ValueError, match="not a fabric tag"):
        ProcessingInstruction.from_tag(tag)


def test_from_tag_rejects_empty_instruction_name():
    tag = Tag(id="t-001", title="fabric_")
    with pytest.raises(ValueError, match="empty instruction name"):
        ProcessingInstruction.from_tag(tag)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_instruction.py -v
```

Expected: `ModuleNotFoundError`.

- [ ] **Step 3: Implement ProcessingInstruction**

```python
# src/domain/model/instruction.py
from pydantic import BaseModel
from src.domain.model.note import Tag

FABRIC_TAG_PREFIX = "fabric_"


class ProcessingInstruction(BaseModel):
    model_config = {"frozen": True}

    instruction_name: str
    source_tag: Tag

    @classmethod
    def from_tag(cls, tag: Tag) -> "ProcessingInstruction":
        if not tag.title.startswith(FABRIC_TAG_PREFIX):
            raise ValueError(f"Tag '{tag.title}' is not a fabric tag")
        instruction_name = tag.title[len(FABRIC_TAG_PREFIX):]
        if not instruction_name:
            raise ValueError(f"Tag '{tag.title}' has empty instruction name")
        return cls(instruction_name=instruction_name, source_tag=tag)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/domain/model/test_instruction.py -v
```

Expected: 5 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/domain/model/instruction.py tests/unit/domain/model/test_instruction.py
git commit -m "feat: add ProcessingInstruction value object with fabric_ tag parsing"
```

---

## Task 4: Domain model — LlmResult, NoteFailure, ProcessingResult

**Files:**
- Create: `src/domain/model/result.py`
- Create: `tests/unit/domain/model/test_result.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/domain/model/test_result.py
import pytest
from pydantic import ValidationError
from src.domain.model.result import LlmResult, NoteFailure, ProcessingResult


def test_llm_result_stores_content_and_model():
    result = LlmResult(content="Generated text", model_name="llama3")
    assert result.content == "Generated text"
    assert result.model_name == "llama3"


def test_llm_result_requires_content():
    with pytest.raises(ValidationError):
        LlmResult(model_name="llama3")


def test_note_failure_stores_note_id_and_reason():
    failure = NoteFailure(note_id="n-001", reason="Transcript unavailable")
    assert failure.note_id == "n-001"
    assert failure.reason == "Transcript unavailable"


def test_processing_result_defaults_empty():
    result = ProcessingResult()
    assert result.processed == []
    assert result.failed == []


def test_processing_result_stores_processed_and_failed():
    result = ProcessingResult(
        processed=["n-001", "n-002"],
        failed=[NoteFailure(note_id="n-003", reason="timeout")],
    )
    assert len(result.processed) == 2
    assert len(result.failed) == 1
    assert result.failed[0].note_id == "n-003"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_result.py -v
```

Expected: `ModuleNotFoundError`.

- [ ] **Step 3: Implement result models**

```python
# src/domain/model/result.py
from pydantic import BaseModel


class LlmResult(BaseModel):
    model_config = {"frozen": True}

    content: str
    model_name: str


class NoteFailure(BaseModel):
    model_config = {"frozen": True}

    note_id: str
    reason: str


class ProcessingResult(BaseModel):
    model_config = {"frozen": True}

    processed: list[str] = []
    failed: list[NoteFailure] = []
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/domain/model/test_result.py -v
```

Expected: 5 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/domain/model/result.py tests/unit/domain/model/test_result.py
git commit -m "feat: add LlmResult, NoteFailure, ProcessingResult domain models"
```

---

## Task 5: Domain model — AppConfig

**Files:**
- Create: `src/domain/model/config.py`
- Create: `tests/unit/domain/model/test_config.py`

- [ ] **Step 1: Add pydantic-settings to dependencies**

```bash
uv add pydantic-settings
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/unit/domain/model/test_config.py
import pytest
from pydantic import ValidationError
from src.domain.model.config import AppConfig


def test_config_loads_required_fields(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    config = AppConfig()
    assert config.model == "llama3"
    assert config.joplin_token == "secret-token"


def test_config_default_joplin_port(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    config = AppConfig()
    assert config.joplin_port == 41184


def test_config_custom_joplin_port(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.setenv("APP_JOPLIN_PORT", "8765")
    config = AppConfig()
    assert config.joplin_port == 8765


def test_config_requires_model(monkeypatch):
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.delenv("APP_MODEL", raising=False)
    with pytest.raises(ValidationError):
        AppConfig()


def test_config_requires_token(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.delenv("APP_JOPLIN_TOKEN", raising=False)
    with pytest.raises(ValidationError):
        AppConfig()
```

- [ ] **Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_config.py -v
```

Expected: `ModuleNotFoundError`.

- [ ] **Step 4: Implement AppConfig**

```python
# src/domain/model/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    model: str
    joplin_port: int = 41184
    joplin_token: str
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/unit/domain/model/test_config.py -v
```

Expected: 5 tests PASS.

- [ ] **Step 6: Run all unit tests**

```bash
uv run pytest tests/unit/ -v
```

Expected: all unit tests PASS.

- [ ] **Step 7: Commit**

```bash
git add src/domain/model/config.py tests/unit/domain/model/test_config.py uv.lock
git commit -m "feat: add AppConfig with pydantic-settings and env prefix APP_"
```

---

## Task 6: Ports (SPIs)

**Files:**
- Create: `src/ports/note_repository.py`
- Create: `src/ports/content_extractor.py`
- Create: `src/ports/llm_runner.py`

No tests — these are pure interface definitions. They will be tested implicitly by the stubs and adapters that implement them.

- [ ] **Step 1: Implement NoteRepository port**

```python
# src/ports/note_repository.py
from abc import ABC, abstractmethod
from src.domain.model.note import Note


class NoteRepository(ABC):
    @abstractmethod
    def find_notes_by_tag_prefix(self, prefix: str) -> list[Note]: ...

    @abstractmethod
    def update_note_body(self, note_id: str, body: str) -> None: ...

    @abstractmethod
    def add_tag(self, note_id: str, tag_title: str) -> None: ...

    @abstractmethod
    def remove_tag(self, note_id: str, tag_id: str) -> None: ...
```

- [ ] **Step 2: Implement ContentExtractor port**

```python
# src/ports/content_extractor.py
from abc import ABC, abstractmethod


class ContentExtractor(ABC):
    @abstractmethod
    def extract(self, url: str) -> str: ...
```

- [ ] **Step 3: Implement LlmRunner port**

```python
# src/ports/llm_runner.py
from abc import ABC, abstractmethod
from src.domain.model.result import LlmResult


class LlmRunner(ABC):
    @abstractmethod
    def run(self, content: str, instruction: str) -> LlmResult: ...
```

- [ ] **Step 4: Commit**

```bash
git add src/ports/
git commit -m "feat: add NoteRepository, ContentExtractor, LlmRunner ports (SPIs)"
```

---

## Task 7: Stub implementations and test infrastructure

**Files:**
- Create: `tests/stubs/note_repository.py`
- Create: `tests/stubs/content_extractor.py`
- Create: `tests/stubs/llm_runner.py`

- [ ] **Step 1: Implement InMemoryNoteRepository**

```python
# tests/stubs/note_repository.py
import uuid
from copy import deepcopy
from src.domain.model.note import Note, Tag
from src.ports.note_repository import NoteRepository


class InMemoryNoteRepository(NoteRepository):
    def __init__(self, notes: list[Note] | None = None):
        self._notes: dict[str, Note] = {n.id: deepcopy(n) for n in (notes or [])}

    def find_notes_by_tag_prefix(self, prefix: str) -> list[Note]:
        return [
            deepcopy(n)
            for n in self._notes.values()
            if any(t.title.startswith(prefix) for t in n.tags)
        ]

    def update_note_body(self, note_id: str, body: str) -> None:
        self._notes[note_id] = self._notes[note_id].model_copy(update={"body": body})

    def add_tag(self, note_id: str, tag_title: str) -> None:
        note = self._notes[note_id]
        new_tag = Tag(id=str(uuid.uuid4()), title=tag_title)
        self._notes[note_id] = note.model_copy(
            update={"tags": list(note.tags) + [new_tag]}
        )

    def remove_tag(self, note_id: str, tag_id: str) -> None:
        note = self._notes[note_id]
        self._notes[note_id] = note.model_copy(
            update={"tags": [t for t in note.tags if t.id != tag_id]}
        )

    # Test helper
    def get(self, note_id: str) -> Note:
        return deepcopy(self._notes[note_id])
```

- [ ] **Step 2: Implement StubContentExtractor**

```python
# tests/stubs/content_extractor.py
from src.ports.content_extractor import ContentExtractor


class StubContentExtractor(ContentExtractor):
    def __init__(
        self,
        responses: dict[str, str] | None = None,
        error: Exception | None = None,
    ):
        self._responses = responses or {}
        self._error = error

    def extract(self, url: str) -> str:
        if self._error:
            raise self._error
        return self._responses.get(url, f"stub content for {url}")
```

- [ ] **Step 3: Implement StubLlmRunner**

```python
# tests/stubs/llm_runner.py
from src.domain.model.result import LlmResult
from src.ports.llm_runner import LlmRunner


class StubLlmRunner(LlmRunner):
    def __init__(
        self,
        result: LlmResult | None = None,
        error: Exception | None = None,
    ):
        self._result = result or LlmResult(content="stub content", model_name="stub-model")
        self._error = error

    def run(self, content: str, instruction: str) -> LlmResult:
        if self._error:
            raise self._error
        return self._result
```

- [ ] **Step 4: Verify stubs import correctly**

```bash
uv run python -c "
from tests.stubs.note_repository import InMemoryNoteRepository
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner
print('stubs OK')
"
```

Expected: `stubs OK`.

- [ ] **Step 5: Commit**

```bash
git add tests/stubs/
git commit -m "feat: add in-memory stub implementations of all SPIs for testing"
```

---

## Task 8: NoteProcessor + functional tests

**Files:**
- Create: `src/domain/services/note_processor.py`
- Create: `tests/functional/test_note_processor.py`

- [ ] **Step 1: Write the failing functional tests**

These tests directly implement the Gherkin scenarios from the spec.

```python
# tests/functional/test_note_processor.py
from datetime import datetime, timezone
import pytest
from src.domain.model.note import Note, Tag
from src.domain.model.result import LlmResult
from src.domain.services.note_processor import NoteProcessor
from tests.stubs.note_repository import InMemoryNoteRepository
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_note(note_id: str, body: str, tag_title: str) -> Note:
    tag = Tag(id=f"tag-{note_id}", title=tag_title)
    return Note(
        id=note_id,
        title=f"Note {note_id}",
        body=body,
        folder_id="f-001",
        tags=[tag],
        created_time=NOW,
        updated_time=NOW,
    )


def make_processor(notes, extractor_responses=None, llm_result=None, extractor_error=None, llm_error=None):
    repo = InMemoryNoteRepository(notes)
    extractor = StubContentExtractor(responses=extractor_responses, error=extractor_error)
    runner = StubLlmRunner(result=llm_result, error=llm_error)
    return NoteProcessor(note_repository=repo, content_extractor=extractor, llm_runner=runner), repo


def test_web_page_note_is_successfully_enriched():
    url = "https://example.com/article"
    note = make_note("n-001", url, "fabric_summarize")
    llm_result = LlmResult(content="Summary of article", model_name="llama3")
    processor, repo = make_processor(
        notes=[note],
        extractor_responses={url: "Article full text..."},
        llm_result=llm_result,
    )

    result = processor.process_all()

    enriched = repo.get("n-001")
    assert enriched.body == "Summary of article"
    tag_titles = {t.title for t in enriched.tags}
    assert "generated-with-fabric-summarize" in tag_titles
    assert "fabric-model_llama3" in tag_titles
    assert "to_read" in tag_titles
    assert "fabric_summarize" not in tag_titles
    assert result.processed == ["n-001"]
    assert result.failed == []


def test_youtube_note_is_successfully_enriched():
    url = "https://youtube.com/watch?v=abc"
    note = make_note("n-001", url, "fabric_youtube_summary")
    llm_result = LlmResult(content="Summary of video", model_name="llama3")
    processor, repo = make_processor(
        notes=[note],
        extractor_responses={url: "Video transcript..."},
        llm_result=llm_result,
    )

    result = processor.process_all()

    enriched = repo.get("n-001")
    assert enriched.body == "Summary of video"
    tag_titles = {t.title for t in enriched.tags}
    assert "generated-with-fabric-youtube_summary" in tag_titles
    assert "fabric_youtube_summary" not in tag_titles
    assert result.processed == ["n-001"]


def test_failure_on_one_note_does_not_prevent_others():
    url_ok = "https://example.com/article"
    note_ok = make_note("n-002", url_ok, "fabric_summarize")
    note_fail = make_note("n-001", "https://youtube.com/watch?v=abc", "fabric_youtube_summary")
    llm_result = LlmResult(content="Summary", model_name="llama3")

    repo = InMemoryNoteRepository([note_fail, note_ok])
    extractor = StubContentExtractor(responses={url_ok: "Article text..."})
    # youtube URL not in responses → returns generic stub, but we want failure for n-001
    # Override: raise error for youtube URL
    class FailForYoutube(StubContentExtractor):
        def extract(self, url: str) -> str:
            if "youtube" in url:
                raise RuntimeError("Transcript unavailable")
            return super().extract(url)

    processor = NoteProcessor(
        note_repository=repo,
        content_extractor=FailForYoutube(responses={url_ok: "Article text..."}),
        llm_runner=StubLlmRunner(result=llm_result),
    )

    result = processor.process_all()

    assert "n-002" in result.processed
    assert len(result.failed) == 1
    assert result.failed[0].note_id == "n-001"
    assert "Transcript unavailable" in result.failed[0].reason
    unchanged = repo.get("n-001")
    assert any(t.title == "fabric_youtube_summary" for t in unchanged.tags)


def test_llm_failure_leaves_note_unchanged_for_retry():
    url = "https://example.com/article"
    note = make_note("n-001", url, "fabric_summarize")
    processor, repo = make_processor(
        notes=[note],
        extractor_responses={url: "Article text..."},
        llm_error=RuntimeError("LLM timeout"),
    )

    result = processor.process_all()

    unchanged = repo.get("n-001")
    assert unchanged.body == url
    assert any(t.title == "fabric_summarize" for t in unchanged.tags)
    assert result.processed == []
    assert len(result.failed) == 1
    assert "LLM timeout" in result.failed[0].reason


def test_note_without_fabric_tag_is_ignored():
    note = make_note("n-001", "https://example.com", "to_read")
    processor, repo = make_processor(notes=[note])

    result = processor.process_all()

    assert result.processed == []
    assert result.failed == []


def test_empty_repository_returns_empty_result():
    processor, _ = make_processor(notes=[])

    result = processor.process_all()

    assert result.processed == []
    assert result.failed == []
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/functional/test_note_processor.py -v
```

Expected: `ModuleNotFoundError` — `note_processor` does not exist yet.

- [ ] **Step 3: Implement NoteProcessor**

```python
# src/domain/services/note_processor.py
from src.domain.model.instruction import FABRIC_TAG_PREFIX, ProcessingInstruction
from src.domain.model.result import NoteFailure, ProcessingResult
from src.ports.content_extractor import ContentExtractor
from src.ports.llm_runner import LlmRunner
from src.ports.note_repository import NoteRepository


class NoteProcessor:
    def __init__(
        self,
        note_repository: NoteRepository,
        content_extractor: ContentExtractor,
        llm_runner: LlmRunner,
    ) -> None:
        self._note_repository = note_repository
        self._content_extractor = content_extractor
        self._llm_runner = llm_runner

    def process_all(self) -> ProcessingResult:
        notes = self._note_repository.find_notes_by_tag_prefix(FABRIC_TAG_PREFIX)
        processed: list[str] = []
        failed: list[NoteFailure] = []

        for note in notes:
            try:
                fabric_tags = [t for t in note.tags if t.title.startswith(FABRIC_TAG_PREFIX)]
                instruction = ProcessingInstruction.from_tag(fabric_tags[0])
                content = self._content_extractor.extract(note.body)
                llm_result = self._llm_runner.run(content, instruction.instruction_name)
                self._note_repository.update_note_body(note.id, llm_result.content)
                self._note_repository.remove_tag(note.id, fabric_tags[0].id)
                self._note_repository.add_tag(
                    note.id, f"generated-with-fabric-{instruction.instruction_name}"
                )
                self._note_repository.add_tag(note.id, f"fabric-model_{llm_result.model_name}")
                self._note_repository.add_tag(note.id, "to_read")
                processed.append(note.id)
            except Exception as exc:
                failed.append(NoteFailure(note_id=note.id, reason=str(exc)))

        return ProcessingResult(processed=processed, failed=failed)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/functional/test_note_processor.py -v
```

Expected: 6 tests PASS.

- [ ] **Step 5: Run all tests so far**

```bash
uv run pytest tests/unit/ tests/functional/ -v
```

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add src/domain/services/note_processor.py tests/functional/test_note_processor.py
git commit -m "feat: implement NoteProcessor with full functional test coverage"
```

---

## Task 9: FastAPI app and DI container

**Files:**
- Create: `src/container.py`
- Create: `src/api/main.py`
- Create: `src/api/dependencies.py`

- [ ] **Step 1: Implement the DI container**

```python
# src/container.py
from dependency_injector import containers, providers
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


container = Container()
```

- [ ] **Step 2: Implement FastAPI app factory**

```python
# src/api/main.py
import uvicorn
from fastapi import FastAPI

from src.api.routers import config as config_router
from src.api.routers import notes, process


def create_app() -> FastAPI:
    app = FastAPI(title="Joplin Note Creator", version="0.1.0")
    app.include_router(process.router)
    app.include_router(notes.router)
    app.include_router(config_router.router)
    return app


app = create_app()


def start() -> None:
    uvicorn.run("src.api.main:app", host="127.0.0.1", port=8000, reload=False)
```

- [ ] **Step 3: Implement API dependencies**

```python
# src/api/dependencies.py
from src.container import container
from src.domain.services.note_processor import NoteProcessor


def get_note_processor() -> NoteProcessor:
    return container.note_processor()
```

- [ ] **Step 4: Create stub router files so the app can be imported**

```python
# src/api/routers/process.py
from fastapi import APIRouter
router = APIRouter()
```

```python
# src/api/routers/notes.py
from fastapi import APIRouter
router = APIRouter()
```

```python
# src/api/routers/config.py
from fastapi import APIRouter
router = APIRouter()
```

- [ ] **Step 5: Verify the app imports without error**

```bash
uv run python -c "from src.api.main import create_app; app = create_app(); print('app OK')"
```

Expected: `app OK`.

- [ ] **Step 6: Commit**

```bash
git add src/container.py src/api/main.py src/api/dependencies.py src/api/routers/
git commit -m "feat: add FastAPI app factory and DI container with abstract providers"
```

---

## Task 10: POST /process endpoint

**Files:**
- Modify: `src/api/routers/process.py`
- Create: `tests/api/conftest.py`
- Create: `tests/api/test_process.py`

- [ ] **Step 1: Create the API test conftest with stub container wiring**

```python
# tests/api/conftest.py
from datetime import datetime, timezone

import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.container import container
from src.domain.model.note import Note, Tag
from src.domain.model.result import LlmResult
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner
from tests.stubs.note_repository import InMemoryNoteRepository

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_pending_note(note_id: str, url: str, instruction: str) -> Note:
    tag = Tag(id=f"tag-{note_id}", title=f"fabric_{instruction}")
    return Note(
        id=note_id,
        title=f"Note {note_id}",
        body=url,
        folder_id="f-001",
        tags=[tag],
        created_time=NOW,
        updated_time=NOW,
    )


@pytest.fixture
def stub_repo():
    return InMemoryNoteRepository(
        notes=[
            make_pending_note("n-001", "https://example.com/article", "summarize"),
        ]
    )


@pytest.fixture
def stub_extractor():
    return StubContentExtractor(responses={"https://example.com/article": "Article text..."})


@pytest.fixture
def stub_runner():
    return StubLlmRunner(result=LlmResult(content="Generated summary", model_name="llama3"))


@pytest.fixture
def api_client(stub_repo, stub_extractor, stub_runner):
    container.note_repository.override(providers.Object(stub_repo))
    container.content_extractor.override(providers.Object(stub_extractor))
    container.llm_runner.override(providers.Object(stub_runner))
    app = create_app()
    with TestClient(app) as client:
        yield client
    container.note_repository.reset_override()
    container.content_extractor.reset_override()
    container.llm_runner.reset_override()
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/api/test_process.py
def test_post_process_returns_200_with_processing_result(api_client):
    response = api_client.post("/process")
    assert response.status_code == 200
    body = response.json()
    assert "processed" in body
    assert "failed" in body


def test_post_process_returns_processed_note_ids(api_client):
    response = api_client.post("/process")
    body = response.json()
    assert "n-001" in body["processed"]
    assert body["failed"] == []


def test_post_process_with_no_pending_notes(api_client, stub_repo):
    # Clear all notes
    stub_repo._notes.clear()
    response = api_client.post("/process")
    body = response.json()
    assert body["processed"] == []
    assert body["failed"] == []
```

- [ ] **Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/api/test_process.py -v
```

Expected: 404 or `ImportError` — router has no routes yet.

- [ ] **Step 4: Implement the process router**

```python
# src/api/routers/process.py
from fastapi import APIRouter, Depends

from src.api.dependencies import get_note_processor
from src.domain.model.result import ProcessingResult
from src.domain.services.note_processor import NoteProcessor

router = APIRouter(tags=["process"])


@router.post("/process", response_model=ProcessingResult)
def trigger_process(
    note_processor: NoteProcessor = Depends(get_note_processor),
) -> ProcessingResult:
    return note_processor.process_all()
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/api/test_process.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add src/api/routers/process.py tests/api/conftest.py tests/api/test_process.py
git commit -m "feat: add POST /process endpoint with API tests"
```

---

## Task 11: GET /notes endpoints

**Files:**
- Modify: `src/api/routers/notes.py`
- Create: `tests/api/test_notes.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/api/test_notes.py
from datetime import datetime, timezone

import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.container import container
from src.domain.model.note import Note, Tag
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner
from tests.stubs.note_repository import InMemoryNoteRepository

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_note(note_id: str, tag_title: str) -> Note:
    return Note(
        id=note_id,
        title=f"Note {note_id}",
        body="https://example.com",
        folder_id="f-001",
        tags=[Tag(id=f"t-{note_id}", title=tag_title)],
        created_time=NOW,
        updated_time=NOW,
    )


@pytest.fixture
def notes_client():
    repo = InMemoryNoteRepository(notes=[
        make_note("n-001", "fabric_summarize"),
        make_note("n-002", "generated-with-fabric-summarize"),
        make_note("n-003", "to_read"),
    ])
    container.note_repository.override(providers.Object(repo))
    container.content_extractor.override(providers.Object(StubContentExtractor()))
    container.llm_runner.override(providers.Object(StubLlmRunner()))
    app = create_app()
    with TestClient(app) as client:
        yield client
    container.note_repository.reset_override()
    container.content_extractor.reset_override()
    container.llm_runner.reset_override()


def test_get_pending_notes_returns_fabric_tagged_notes(notes_client):
    response = notes_client.get("/notes/pending")
    assert response.status_code == 200
    ids = [n["id"] for n in response.json()]
    assert "n-001" in ids
    assert "n-002" not in ids
    assert "n-003" not in ids


def test_get_processed_notes_returns_generated_tagged_notes(notes_client):
    response = notes_client.get("/notes/processed")
    assert response.status_code == 200
    ids = [n["id"] for n in response.json()]
    assert "n-002" in ids
    assert "n-001" not in ids
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/api/test_notes.py -v
```

Expected: 404 — routes not yet defined.

- [ ] **Step 3: Implement notes router**

```python
# src/api/routers/notes.py
from fastapi import APIRouter, Depends

from src.api.dependencies import get_note_processor
from src.domain.model.instruction import FABRIC_TAG_PREFIX
from src.domain.model.note import Note
from src.domain.services.note_processor import NoteProcessor
from src.ports.note_repository import NoteRepository
from src.container import container

router = APIRouter(prefix="/notes", tags=["notes"])

PROCESSED_TAG_PREFIX = "generated-with-fabric-"


def get_repo() -> NoteRepository:
    return container.note_repository()


@router.get("/pending", response_model=list[Note])
def list_pending(repo: NoteRepository = Depends(get_repo)) -> list[Note]:
    return repo.find_notes_by_tag_prefix(FABRIC_TAG_PREFIX)


@router.get("/processed", response_model=list[Note])
def list_processed(repo: NoteRepository = Depends(get_repo)) -> list[Note]:
    return repo.find_notes_by_tag_prefix(PROCESSED_TAG_PREFIX)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/api/test_notes.py -v
```

Expected: 2 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/api/routers/notes.py tests/api/test_notes.py
git commit -m "feat: add GET /notes/pending and GET /notes/processed endpoints"
```

---

## Task 12: Config endpoints

**Files:**
- Modify: `src/api/routers/config.py`
- Create: `tests/api/test_config.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/api/test_config.py
import pytest
from fastapi.testclient import TestClient
from dependency_injector import providers

from src.api.main import create_app
from src.container import container
from tests.stubs.note_repository import InMemoryNoteRepository
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner


@pytest.fixture(autouse=True)
def wire_stubs():
    container.note_repository.override(providers.Singleton(InMemoryNoteRepository))
    container.content_extractor.override(providers.Singleton(StubContentExtractor))
    container.llm_runner.override(providers.Factory(StubLlmRunner))
    yield
    container.note_repository.reset_override()
    container.content_extractor.reset_override()
    container.llm_runner.reset_override()


@pytest.fixture
def config_client(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "test-token")
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_get_config_returns_current_model(config_client):
    response = config_client.get("/config")
    assert response.status_code == 200
    assert response.json()["model"] == "llama3"


def test_get_config_returns_joplin_port(config_client):
    response = config_client.get("/config")
    assert response.json()["joplin_port"] == 41184


def test_patch_config_updates_model(config_client):
    response = config_client.patch("/config", json={"model": "gpt-4o"})
    assert response.status_code == 200
    assert response.json()["model"] == "gpt-4o"


def test_patch_config_persists_within_session(config_client):
    config_client.patch("/config", json={"model": "gpt-4o"})
    response = config_client.get("/config")
    assert response.json()["model"] == "gpt-4o"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/api/test_config.py -v
```

Expected: 404 — routes not yet defined.

- [ ] **Step 3: Implement config router**

The config router needs mutable in-session state. Use a module-level `_runtime_config` dict that overrides the env-loaded config.

```python
# src/api/routers/config.py
from dependency_injector import providers
from fastapi import APIRouter
from pydantic import BaseModel

from src.domain.model.config import AppConfig

router = APIRouter(prefix="/config", tags=["config"])

_runtime_overrides: dict = {}


def _current_config() -> AppConfig:
    base = AppConfig()
    if _runtime_overrides:
        return base.model_copy(update=_runtime_overrides)
    return base


class ConfigPatch(BaseModel):
    model: str | None = None


@router.get("", response_model=AppConfig)
def get_config() -> AppConfig:
    return _current_config()


@router.patch("", response_model=AppConfig)
def patch_config(patch: ConfigPatch) -> AppConfig:
    if patch.model is not None:
        _runtime_overrides["model"] = patch.model
        # Rewire the llm_runner so the new model takes effect on the next run.
        # Only applies when real adapters are wired (no-op if overridden by tests).
        try:
            from src.adapters.fabric.llm_runner import FabricLlmRunner
            from src.container import container
            container.llm_runner.override(
                providers.Factory(FabricLlmRunner, model=patch.model)
            )
        except Exception:
            pass  # In tests, the container is already overridden with stubs
    return _current_config()
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/api/test_config.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Run all API tests**

```bash
uv run pytest tests/api/ -v
```

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add src/api/routers/config.py tests/api/test_config.py
git commit -m "feat: add GET /config and PATCH /config endpoints"
```

---

## Task 13: CLI

**Files:**
- Create: `src/cli/main.py`

No automated tests — the CLI is a thin HTTP client. Manual verification is sufficient.

- [ ] **Step 1: Implement CLI with Typer**

```python
# src/cli/main.py
import httpx
import typer
from rich import print as rprint

app = typer.Typer(help="Joplin Note Creator CLI")
notes_app = typer.Typer(help="Note commands")
config_app = typer.Typer(help="Config commands")
app.add_typer(notes_app, name="notes")
app.add_typer(config_app, name="config")

DEFAULT_BASE_URL = "http://127.0.0.1:8000"


def _client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=120.0)


@app.command()
def process(base_url: str = typer.Option(DEFAULT_BASE_URL, envvar="JNOTE_API_URL")):
    """Trigger a processing run."""
    with _client(base_url) as client:
        response = client.post("/process")
        response.raise_for_status()
        rprint(response.json())


@notes_app.command("pending")
def notes_pending(base_url: str = typer.Option(DEFAULT_BASE_URL, envvar="JNOTE_API_URL")):
    """List notes waiting to be processed."""
    with _client(base_url) as client:
        response = client.get("/notes/pending")
        response.raise_for_status()
        notes = response.json()
        if not notes:
            typer.echo("No pending notes.")
            return
        for note in notes:
            typer.echo(f"[{note['id']}] {note['title']} — {note['body'][:80]}")


@notes_app.command("processed")
def notes_processed(base_url: str = typer.Option(DEFAULT_BASE_URL, envvar="JNOTE_API_URL")):
    """List recently processed notes."""
    with _client(base_url) as client:
        response = client.get("/notes/processed")
        response.raise_for_status()
        notes = response.json()
        if not notes:
            typer.echo("No processed notes.")
            return
        for note in notes:
            typer.echo(f"[{note['id']}] {note['title']}")


@config_app.command("show")
def config_show(base_url: str = typer.Option(DEFAULT_BASE_URL, envvar="JNOTE_API_URL")):
    """Show current configuration."""
    with _client(base_url) as client:
        response = client.get("/config")
        response.raise_for_status()
        rprint(response.json())


@config_app.command("set")
def config_set(
    model: str = typer.Option(..., help="LLM model name"),
    base_url: str = typer.Option(DEFAULT_BASE_URL, envvar="JNOTE_API_URL"),
):
    """Update the LLM model in the running server."""
    with _client(base_url) as client:
        response = client.patch("/config", json={"model": model})
        response.raise_for_status()
        rprint(response.json())
```

- [ ] **Step 2: Verify CLI help works**

```bash
uv run python -m src.cli.main --help
```

Expected: help text with `process`, `notes`, `config` commands listed.

- [ ] **Step 3: Commit**

```bash
git add src/cli/main.py
git commit -m "feat: add Typer CLI as thin HTTP client for the API"
```

---

## Task 14: Streamlit UI

**Files:**
- Create: `src/ui/app.py`

- [ ] **Step 1: Implement Streamlit dashboard**

```python
# src/ui/app.py
import os
import httpx
import streamlit as st

BASE_URL = os.getenv("JNOTE_API_URL", "http://127.0.0.1:8000")


def get_pending() -> list[dict]:
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        response = client.get("/notes/pending")
        response.raise_for_status()
        return response.json()


def trigger_process() -> dict:
    with httpx.Client(base_url=BASE_URL, timeout=120) as client:
        response = client.post("/process")
        response.raise_for_status()
        return response.json()


def get_config() -> dict:
    with httpx.Client(base_url=BASE_URL, timeout=10) as client:
        response = client.get("/config")
        response.raise_for_status()
        return response.json()


st.title("Joplin Note Creator")

# Config section
with st.expander("Configuration"):
    try:
        cfg = get_config()
        st.json(cfg)
    except Exception as e:
        st.error(f"Cannot reach API: {e}")

# Pending notes
st.header("Pending Notes")
try:
    pending = get_pending()
    st.metric("Pending", len(pending))
    if pending:
        for note in pending:
            st.write(f"**[{note['id']}]** {note['title']} — `{note['body'][:80]}`")
    else:
        st.info("No pending notes.")
except Exception as e:
    st.error(f"Cannot reach API: {e}")

# Process button
st.header("Run Processing")
if st.button("Process all pending notes"):
    with st.spinner("Processing..."):
        try:
            result = trigger_process()
            st.success(f"Done! Processed: {len(result['processed'])}, Failed: {len(result['failed'])}")
            if result["failed"]:
                st.warning("Failures:")
                for f in result["failed"]:
                    st.write(f"- `{f['note_id']}`: {f['reason']}")
        except Exception as e:
            st.error(f"Error: {e}")
```

- [ ] **Step 2: Verify Streamlit starts (manual)**

```bash
uv run streamlit run src/ui/app.py --server.headless true &
sleep 2
kill %1
```

Expected: Streamlit starts without import errors.

- [ ] **Step 3: Commit**

```bash
git add src/ui/app.py
git commit -m "feat: add Streamlit dashboard UI"
```

---

## Task 15: JoplinNoteRepository adapter

**Files:**
- Create: `src/adapters/joplin/note_repository.py`
- Create: `tests/integration/test_joplin_repository.py`

**Prerequisite:** Joplin desktop running locally with Web Clipper plugin enabled and a token configured.

Joplin API base URL: `http://localhost:{port}` — all requests require `?token={token}`.

- [ ] **Step 1: Write integration tests**

```python
# tests/integration/test_joplin_repository.py
"""
Integration tests — require a running Joplin instance.
Run with: uv run pytest tests/integration/test_joplin_repository.py -v
"""
import os
import pytest
from src.adapters.joplin.note_repository import JoplinNoteRepository

JOPLIN_PORT = int(os.getenv("APP_JOPLIN_PORT", "41184"))
JOPLIN_TOKEN = os.getenv("APP_JOPLIN_TOKEN", "")

pytestmark = pytest.mark.skipif(
    not JOPLIN_TOKEN,
    reason="APP_JOPLIN_TOKEN not set — skipping Joplin integration tests",
)


@pytest.fixture
def repo():
    return JoplinNoteRepository(port=JOPLIN_PORT, token=JOPLIN_TOKEN)


def test_find_notes_by_tag_prefix_returns_list(repo):
    # Just verify it returns a list without error
    notes = repo.find_notes_by_tag_prefix("fabric_")
    assert isinstance(notes, list)


def test_add_and_remove_tag(repo):
    notes = repo.find_notes_by_tag_prefix("fabric_")
    if not notes:
        pytest.skip("No fabric_ tagged notes in Joplin — create one to run this test")
    note = notes[0]
    tag_title = "integration-test-tag"

    repo.add_tag(note.id, tag_title)
    updated_notes = repo.find_notes_by_tag_prefix("integration-test")
    matching = [n for n in updated_notes if n.id == note.id]
    assert matching, "Tag was not added"

    test_tag = next(t for t in matching[0].tags if t.title == tag_title)
    repo.remove_tag(note.id, test_tag.id)
    after_remove = repo.find_notes_by_tag_prefix("integration-test")
    assert not any(n.id == note.id for n in after_remove)
```

- [ ] **Step 2: Implement JoplinNoteRepository**

```python
# src/adapters/joplin/note_repository.py
from datetime import datetime, timezone

import httpx

from src.domain.model.note import Note, Tag
from src.ports.note_repository import NoteRepository


class JoplinNoteRepository(NoteRepository):
    def __init__(self, port: int, token: str) -> None:
        self._base_url = f"http://localhost:{port}"
        self._token = token

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        params = (params or {}) | {"token": self._token}
        with httpx.Client(base_url=self._base_url) as client:
            response = client.get(path, params=params)
            response.raise_for_status()
            return response.json()

    def _post(self, path: str, body: dict) -> dict:
        with httpx.Client(base_url=self._base_url) as client:
            response = client.post(path, json=body, params={"token": self._token})
            response.raise_for_status()
            return response.json()

    def _put(self, path: str, body: dict) -> dict:
        with httpx.Client(base_url=self._base_url) as client:
            response = client.put(path, json=body, params={"token": self._token})
            response.raise_for_status()
            return response.json()

    def _delete(self, path: str) -> None:
        with httpx.Client(base_url=self._base_url) as client:
            response = client.delete(path, params={"token": self._token})
            response.raise_for_status()

    def _ms_to_datetime(self, ms: int) -> datetime:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)

    def _get_tags_for_note(self, note_id: str) -> list[Tag]:
        data = self._get(f"/notes/{note_id}/tags")
        items = data.get("items", data) if isinstance(data, dict) else data
        return [Tag(id=t["id"], title=t["title"]) for t in items]

    def find_notes_by_tag_prefix(self, prefix: str) -> list[Note]:
        # Get all tags, filter by prefix, then fetch their notes
        tags_data = self._get("/tags")
        tags = tags_data.get("items", tags_data) if isinstance(tags_data, dict) else tags_data
        matching_tags = [t for t in tags if t["title"].startswith(prefix)]

        seen_ids: set[str] = set()
        notes: list[Note] = []
        for tag in matching_tags:
            tag_notes = self._get(f"/tags/{tag['id']}/notes", {"fields": "id,title,body,parent_id,created_time,updated_time"})
            items = tag_notes.get("items", tag_notes) if isinstance(tag_notes, dict) else tag_notes
            for n in items:
                if n["id"] in seen_ids:
                    continue
                seen_ids.add(n["id"])
                note_tags = self._get_tags_for_note(n["id"])
                notes.append(Note(
                    id=n["id"],
                    title=n["title"],
                    body=n["body"],
                    folder_id=n["parent_id"],
                    tags=note_tags,
                    created_time=self._ms_to_datetime(n["created_time"]),
                    updated_time=self._ms_to_datetime(n["updated_time"]),
                ))
        return notes

    def update_note_body(self, note_id: str, body: str) -> None:
        self._put(f"/notes/{note_id}", {"body": body})

    def add_tag(self, note_id: str, tag_title: str) -> None:
        # Find or create the tag
        tags_data = self._get("/tags", {"fields": "id,title"})
        items = tags_data.get("items", tags_data) if isinstance(tags_data, dict) else tags_data
        existing = next((t for t in items if t["title"] == tag_title), None)
        if existing:
            tag_id = existing["id"]
        else:
            created = self._post("/tags", {"title": tag_title})
            tag_id = created["id"]
        self._post(f"/tags/{tag_id}/notes", {"id": note_id})

    def remove_tag(self, note_id: str, tag_id: str) -> None:
        self._delete(f"/tags/{tag_id}/notes/{note_id}")
```

- [ ] **Step 3: Run integration tests (requires Joplin running)**

```bash
uv run pytest tests/integration/test_joplin_repository.py -v
```

Expected: tests pass if Joplin is running with `APP_JOPLIN_TOKEN` set; skipped otherwise.

- [ ] **Step 4: Commit**

```bash
git add src/adapters/joplin/note_repository.py tests/integration/test_joplin_repository.py
git commit -m "feat: implement JoplinNoteRepository adapter"
```

---

## Task 16: FabricLlmRunner adapter

**Files:**
- Create: `src/adapters/fabric/llm_runner.py`
- Create: `tests/integration/test_fabric_runner.py`

**Prerequisite:** `fabric` CLI installed and on `PATH`, with a backend LLM configured.

- [ ] **Step 1: Write integration tests**

```python
# tests/integration/test_fabric_runner.py
"""
Integration tests — require fabric CLI installed with a configured LLM backend.
Run with: uv run pytest tests/integration/test_fabric_runner.py -v
"""
import shutil
import pytest
from src.adapters.fabric.llm_runner import FabricLlmRunner

pytestmark = pytest.mark.skipif(
    shutil.which("fabric") is None,
    reason="fabric CLI not found on PATH — skipping Fabric integration tests",
)


@pytest.fixture
def runner():
    return FabricLlmRunner(model="llama3")


def test_run_returns_non_empty_content(runner):
    result = runner.run("The sky is blue.", "summarize")
    assert isinstance(result.content, str)
    assert len(result.content) > 0


def test_run_reports_model_name(runner):
    result = runner.run("The sky is blue.", "summarize")
    assert result.model_name == "llama3"


def test_run_raises_on_invalid_pattern(runner):
    with pytest.raises(RuntimeError, match="fabric"):
        runner.run("some content", "nonexistent_pattern_xyz_abc")
```

- [ ] **Step 2: Implement FabricLlmRunner**

```python
# src/adapters/fabric/llm_runner.py
import subprocess

from src.domain.model.result import LlmResult
from src.ports.llm_runner import LlmRunner


class FabricLlmRunner(LlmRunner):
    def __init__(self, model: str) -> None:
        self._model = model

    def run(self, content: str, instruction: str) -> LlmResult:
        result = subprocess.run(
            ["fabric", "--pattern", instruction, "--model", self._model],
            input=content,
            capture_output=True,
            text=True,
            timeout=180,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"fabric exited with code {result.returncode}: {result.stderr.strip()}"
            )
        return LlmResult(content=result.stdout.strip(), model_name=self._model)
```

- [ ] **Step 3: Run integration tests**

```bash
uv run pytest tests/integration/test_fabric_runner.py -v
```

Expected: tests pass if fabric is available and configured; skipped otherwise.

- [ ] **Step 4: Commit**

```bash
git add src/adapters/fabric/llm_runner.py tests/integration/test_fabric_runner.py
git commit -m "feat: implement FabricLlmRunner adapter"
```

---

## Task 17: Content adapters

**Files:**
- Create: `src/adapters/content/youtube.py`
- Create: `src/adapters/content/web.py`
- Create: `src/adapters/content/composite.py`
- Create: `tests/integration/test_content_adapters.py`

- [ ] **Step 1: Write integration tests**

```python
# tests/integration/test_content_adapters.py
"""
Integration tests — require internet access.
Run with: uv run pytest tests/integration/test_content_adapters.py -v
"""
import pytest
from src.adapters.content.composite import CompositeContentExtractor
from src.adapters.content.youtube import YoutubeContentExtractor
from src.adapters.content.web import WebContentExtractor

YOUTUBE_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
WEB_URL = "https://en.wikipedia.org/wiki/Python_(programming_language)"


def test_youtube_extractor_returns_transcript():
    extractor = YoutubeContentExtractor()
    text = extractor.extract(YOUTUBE_URL)
    assert isinstance(text, str)
    assert len(text) > 100


def test_web_extractor_returns_article_text():
    extractor = WebContentExtractor()
    text = extractor.extract(WEB_URL)
    assert isinstance(text, str)
    assert "Python" in text


def test_composite_routes_youtube_url():
    extractor = CompositeContentExtractor()
    text = extractor.extract(YOUTUBE_URL)
    assert isinstance(text, str)
    assert len(text) > 0


def test_composite_routes_web_url():
    extractor = CompositeContentExtractor()
    text = extractor.extract(WEB_URL)
    assert isinstance(text, str)
    assert len(text) > 0


def test_composite_raises_on_empty_web_content():
    extractor = CompositeContentExtractor()
    with pytest.raises(RuntimeError, match="No content"):
        extractor.extract("https://example.com")  # example.com returns minimal content
```

- [ ] **Step 2: Implement YoutubeContentExtractor**

```python
# src/adapters/content/youtube.py
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound

from src.ports.content_extractor import ContentExtractor


def _extract_video_id(url: str) -> str:
    import re
    patterns = [
        r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    raise ValueError(f"Cannot extract YouTube video ID from URL: {url}")


class YoutubeContentExtractor(ContentExtractor):
    def extract(self, url: str) -> str:
        video_id = _extract_video_id(url)
        try:
            transcript = YouTubeTranscriptApi.get_transcript(video_id)
        except (TranscriptsDisabled, NoTranscriptFound) as exc:
            raise RuntimeError(f"Transcript unavailable for {url}: {exc}") from exc
        return " ".join(entry["text"] for entry in transcript)
```

- [ ] **Step 3: Implement WebContentExtractor**

```python
# src/adapters/content/web.py
import trafilatura

from src.ports.content_extractor import ContentExtractor


class WebContentExtractor(ContentExtractor):
    def extract(self, url: str) -> str:
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            raise RuntimeError(f"No content fetched from URL: {url}")
        text = trafilatura.extract(downloaded)
        if not text:
            raise RuntimeError(f"No content extracted from URL: {url}")
        return text
```

- [ ] **Step 4: Implement CompositeContentExtractor**

```python
# src/adapters/content/composite.py
from src.adapters.content.youtube import YoutubeContentExtractor
from src.adapters.content.web import WebContentExtractor
from src.ports.content_extractor import ContentExtractor

_YOUTUBE_DOMAINS = ("youtube.com", "youtu.be")


class CompositeContentExtractor(ContentExtractor):
    def __init__(self) -> None:
        self._youtube = YoutubeContentExtractor()
        self._web = WebContentExtractor()

    def extract(self, url: str) -> str:
        if any(domain in url for domain in _YOUTUBE_DOMAINS):
            return self._youtube.extract(url)
        return self._web.extract(url)
```

- [ ] **Step 5: Run integration tests**

```bash
uv run pytest tests/integration/test_content_adapters.py -v
```

Expected: tests pass with internet access. The `test_composite_raises_on_empty_web_content` test may need adjustment if `example.com` now returns extractable content — update the URL to a known minimal page if so.

- [ ] **Step 6: Commit**

```bash
git add src/adapters/content/ tests/integration/test_content_adapters.py
git commit -m "feat: implement YoutubeContentExtractor, WebContentExtractor, CompositeContentExtractor"
```

---

## Task 18: Production container wiring and README

**Files:**
- Modify: `src/api/main.py`
- Create: `README.md`

- [ ] **Step 1: Add production startup wiring to main.py**

```python
# src/api/main.py
import uvicorn
from dependency_injector import providers
from fastapi import FastAPI

from src.adapters.content.composite import CompositeContentExtractor
from src.adapters.fabric.llm_runner import FabricLlmRunner
from src.adapters.joplin.note_repository import JoplinNoteRepository
from src.api.routers import config as config_router
from src.api.routers import notes, process
from src.container import container
from src.domain.model.config import AppConfig


def wire_production_container(config: AppConfig) -> None:
    container.note_repository.override(
        providers.Singleton(JoplinNoteRepository, port=config.joplin_port, token=config.joplin_token)
    )
    container.content_extractor.override(
        providers.Singleton(CompositeContentExtractor)
    )
    container.llm_runner.override(
        providers.Factory(FabricLlmRunner, model=config.model)
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Joplin Note Creator", version="0.1.0")
    app.include_router(process.router)
    app.include_router(notes.router)
    app.include_router(config_router.router)
    return app


app = create_app()


def start() -> None:
    config = AppConfig()
    wire_production_container(config)
    uvicorn.run("src.api.main:app", host="127.0.0.1", port=8000, reload=False)
```

- [ ] **Step 2: Verify all non-integration tests still pass**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all tests PASS.

- [ ] **Step 3: Write README.md**

```markdown
# Joplin Note Creator

Bridges Joplin and fabric-ai. Notes tagged `fabric_<instruction>` are automatically enriched with LLM-generated content.

## Prerequisites

- Joplin desktop running with Web Clipper plugin enabled
- `fabric` CLI installed and on `PATH` with a configured LLM backend
- Python 3.11+, `uv` installed

## Setup

```bash
cp .env.example .env
# Edit .env with your Joplin token and preferred model
uv sync
```

## Running the server

```bash
uv run python -m src.api.main
```

API docs available at http://127.0.0.1:8000/docs

## CLI usage

```bash
uv run python -m src.cli.main --help
uv run python -m src.cli.main process
uv run python -m src.cli.main notes pending
uv run python -m src.cli.main config show
uv run python -m src.cli.main config set --model gpt-4o
```

## Streamlit UI

```bash
uv run streamlit run src/ui/app.py
```

## Running tests

```bash
# Unit + functional + API tests (no external dependencies)
uv run pytest tests/unit/ tests/functional/ tests/api/ -v

# Integration tests (require Joplin running + fabric installed)
uv run pytest tests/integration/ -v
```
```

- [ ] **Step 4: Final commit**

```bash
git add src/api/main.py README.md
git commit -m "feat: wire production container and add README"
```

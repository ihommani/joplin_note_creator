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

def make_pending_note(note_id, url, instruction):
    tag = Tag(id=f"tag-{note_id}", title=f"fabric_{instruction}")
    return Note(id=note_id, title=f"Note {note_id}", body=url, folder_id="f-001",
                tags=[tag], created_time=NOW, updated_time=NOW)

@pytest.fixture
def stub_repo():
    return InMemoryNoteRepository(notes=[make_pending_note("n-001", "https://example.com/article", "summarize")])

@pytest.fixture
def stub_extractor():
    return StubContentExtractor(responses={"https://example.com/article": "Article text..."})

@pytest.fixture
def stub_runner():
    return StubLlmRunner(result=LlmResult(content="Generated summary", model_name="llama3"))

@pytest.fixture
def api_client(stub_repo, stub_extractor, stub_runner):
    container.note_repository.override(providers.Singleton(lambda: stub_repo))
    container.content_extractor.override(providers.Singleton(lambda: stub_extractor))
    container.llm_runner.override(providers.Factory(lambda: stub_runner))
    with TestClient(create_app()) as client:
        yield client
    container.note_repository.reset_override()
    container.content_extractor.reset_override()
    container.llm_runner.reset_override()

from datetime import datetime, timezone
import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient
from src.api.main import create_app
from src.container import container
from src.domain.model.note import Note, Tag
from src.adapters.joplin.note_repository import JoplinUnavailableError
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner
from tests.stubs.note_repository import InMemoryNoteRepository

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)

def make_note(note_id, tag_title):
    return Note(id=note_id, title=f"Note {note_id}", body="https://example.com",
                folder_id="f-001", tags=[Tag(id=f"t-{note_id}", title=tag_title)],
                created_time=NOW, updated_time=NOW)

@pytest.fixture
def notes_client():
    repo = InMemoryNoteRepository(notes=[
        make_note("n-001", "fabric_summarize"),
        make_note("n-002", "generated-with-fabric-summarize"),
        make_note("n-003", "to_read"),
    ])
    container.note_repository.override(providers.Singleton(lambda: repo))
    container.content_extractor.override(providers.Singleton(lambda: StubContentExtractor()))
    container.llm_runner.override(providers.Factory(lambda: StubLlmRunner()))
    with TestClient(create_app()) as client:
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


def test_pending_notes_returns_503_when_joplin_unavailable():
    class UnavailableRepo:
        def find_notes_by_tag_prefix(self, prefix):
            raise JoplinUnavailableError("http://localhost:41184")

        def update_note_body(self, note_id, body):
            raise JoplinUnavailableError("http://localhost:41184")

        def add_tag(self, note_id, tag_title):
            raise JoplinUnavailableError("http://localhost:41184")

        def remove_tag(self, note_id, tag_id):
            raise JoplinUnavailableError("http://localhost:41184")

    container.note_repository.override(providers.Singleton(lambda: UnavailableRepo()))
    container.content_extractor.override(providers.Singleton(lambda: StubContentExtractor()))
    container.llm_runner.override(providers.Factory(lambda: StubLlmRunner()))
    try:
        with TestClient(create_app(), raise_server_exceptions=False) as client:
            response = client.get("/notes/pending")
        assert response.status_code == 503
        body = response.json()
        assert "Joplin" in body["detail"]
        assert "41184" in body["detail"]
    finally:
        container.note_repository.reset_override()
        container.content_extractor.reset_override()
        container.llm_runner.reset_override()

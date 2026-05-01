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

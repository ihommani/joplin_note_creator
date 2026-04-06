import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient
from src.api.main import create_app
from src.container import container
from tests.stubs.note_repository import InMemoryNoteRepository
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner

@pytest.fixture(autouse=True)
def wire_stubs():
    from src.api.routers import config as config_module
    config_module._runtime_overrides.clear()
    container.note_repository.override(providers.Singleton(InMemoryNoteRepository))
    container.content_extractor.override(providers.Singleton(StubContentExtractor))
    container.llm_runner.override(providers.Factory(StubLlmRunner))
    yield
    config_module._runtime_overrides.clear()
    container.note_repository.reset_override()
    container.content_extractor.reset_override()
    container.llm_runner.reset_override()

@pytest.fixture
def config_client(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "test-token")
    with TestClient(create_app()) as client:
        yield client

def test_get_config_returns_current_model(config_client):
    assert config_client.get("/config").json()["model"] == "llama3"

def test_get_config_returns_joplin_port(config_client):
    assert config_client.get("/config").json()["joplin_port"] == 41184

def test_patch_config_updates_model(config_client):
    response = config_client.patch("/config", json={"model": "gpt-4o"})
    assert response.status_code == 200
    assert response.json()["model"] == "gpt-4o"

def test_patch_config_persists_within_session(config_client):
    config_client.patch("/config", json={"model": "gpt-4o"})
    assert config_client.get("/config").json()["model"] == "gpt-4o"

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
        AppConfig(_env_file=None)


def test_config_requires_token(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.delenv("APP_JOPLIN_TOKEN", raising=False)
    with pytest.raises(ValidationError):
        AppConfig(_env_file=None)


def test_config_preserve_language_defaults_to_false(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.delenv("APP_PRESERVE_LANGUAGE", raising=False)
    config = AppConfig(_env_file=None)
    assert config.preserve_language is False


def test_config_preserve_language_can_be_enabled(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.setenv("APP_PRESERVE_LANGUAGE", "true")
    config = AppConfig(_env_file=None)
    assert config.preserve_language is True


def test_config_workers_defaults_to_1(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.delenv("APP_WORKERS", raising=False)
    config = AppConfig(_env_file=None)
    assert config.workers == 1


def test_config_workers_can_be_set(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.setenv("APP_WORKERS", "4")
    config = AppConfig(_env_file=None)
    assert config.workers == 4


def test_config_workers_rejects_zero(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.setenv("APP_WORKERS", "0")
    with pytest.raises(ValidationError):
        AppConfig(_env_file=None)


def test_config_workers_rejects_negative(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.setenv("APP_WORKERS", "-1")
    with pytest.raises(ValidationError):
        AppConfig(_env_file=None)

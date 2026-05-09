import pytest
from pydantic import ValidationError
from src.domain.model.import_entry import NoteImportEntry


def test_import_entry_stores_all_fields():
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com/article",
        fabric_pattern="summarize",
        notebook="inbox",
        tags=["kubernetes", "networking"],
    )
    assert entry.title == "My Article"
    assert entry.url == "https://example.com/article"
    assert entry.fabric_pattern == "summarize"
    assert entry.notebook == "inbox"
    assert entry.tags == ["kubernetes", "networking"]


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


def test_import_entry_defaults_tags_to_empty_list():
    entry = NoteImportEntry(title="My Article", url="https://example.com", fabric_pattern="summarize")
    assert entry.tags == []


def test_import_entry_stores_tags():
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com",
        fabric_pattern="summarize",
        tags=["kubernetes", "networking"],
    )
    assert entry.tags == ["kubernetes", "networking"]

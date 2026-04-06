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

# tests/integration/test_joplin_repository.py
"""
Integration tests for JoplinNoteRepository.

These tests require a real Joplin instance running at http://localhost:3333
with a valid API token. They are skipped by default unless JOPLIN_INTEGRATION=1
environment variable is set.

Run with: JOPLIN_INTEGRATION=1 pytest tests/integration/test_joplin_repository.py
"""
import os
import pytest
from datetime import datetime, timezone

from src.adapters.joplin.note_repository import JoplinNoteRepository
from src.domain.model.note import Note, Tag


@pytest.fixture
def joplin_config():
    """Get Joplin connection config from environment."""
    port = os.environ.get("JOPLIN_PORT", "3333")
    token = os.environ.get("JOPLIN_TOKEN", "")
    return {
        "base_url": f"http://localhost:{port}",
        "token": token,
    }


@pytest.fixture
def joplin_repo(joplin_config):
    """Create a real JoplinNoteRepository connected to Joplin."""
    return JoplinNoteRepository(
        base_url=joplin_config["base_url"],
        token=joplin_config["token"],
    )


@pytest.mark.integration
def test_finds_notes_by_tag_prefix(joplin_repo):
    """Find notes with tags starting with given prefix."""
    # This test assumes there are notes tagged with "to_read" prefix
    notes = joplin_repo.find_notes_by_tag_prefix("to_read")

    # Verify structure of returned notes
    if notes:
        note = notes[0]
        assert isinstance(note, Note)
        assert note.id
        assert note.title
        assert note.body
        assert note.folder_id
        assert isinstance(note.created_time, datetime)
        assert isinstance(note.updated_time, datetime)


@pytest.mark.integration
def test_finds_multiple_notes_by_tag_prefix(joplin_repo):
    """Find all notes matching a tag prefix."""
    notes = joplin_repo.find_notes_by_tag_prefix("fabric_")

    # Should return a list (possibly empty if no matching tags)
    assert isinstance(notes, list)
    for note in notes:
        assert isinstance(note, Note)


@pytest.mark.integration
def test_finds_no_notes_when_prefix_has_no_matches(joplin_repo):
    """Return empty list when tag prefix matches no tags."""
    notes = joplin_repo.find_notes_by_tag_prefix("nonexistent_prefix_xyz_")

    assert notes == []


@pytest.mark.integration
def test_deduplicates_notes_with_multiple_matching_tags(joplin_repo):
    """If a note has multiple tags matching prefix, include it only once."""
    # This test assumes notes may have multiple fabric_ prefixed tags
    notes = joplin_repo.find_notes_by_tag_prefix("fabric_")

    # Each note should appear once
    note_ids = [n.id for n in notes]
    assert len(note_ids) == len(set(note_ids))


@pytest.mark.integration
def test_includes_all_tags_on_note(joplin_repo):
    """Returned note includes all its tags, not just matching ones."""
    notes = joplin_repo.find_notes_by_tag_prefix("to_read")

    if notes:
        note = notes[0]
        # The note should have all its tags from Joplin
        assert isinstance(note.tags, list)
        for tag in note.tags:
            assert isinstance(tag, Tag)
            assert tag.id
            assert tag.title


@pytest.mark.integration
def test_updates_note_body(joplin_repo):
    """Update a note's body text."""
    # First, find a note to update
    notes = joplin_repo.find_notes_by_tag_prefix("to_read")

    if not notes:
        pytest.skip("No test notes found in Joplin")

    note = notes[0]
    old_body = note.body
    new_body = "Updated body text for integration test"

    try:
        joplin_repo.update_note_body(note.id, new_body)

        # Verify the update by fetching the note again
        updated_notes = joplin_repo.find_notes_by_tag_prefix("to_read")
        updated_note = next((n for n in updated_notes if n.id == note.id), None)
        assert updated_note is not None
        assert updated_note.body == new_body
    finally:
        # Restore original body
        joplin_repo.update_note_body(note.id, old_body)


@pytest.mark.integration
def test_adds_existing_tag_to_note(joplin_repo):
    """Add an existing tag to a note."""
    # Find a note and a tag to add
    notes = joplin_repo.find_notes_by_tag_prefix("to_read")

    if not notes:
        pytest.skip("No test notes found in Joplin")

    note = notes[0]
    test_tag = "test_integration_tag"

    # Check if note already has the tag
    has_tag = any(t.title == test_tag for t in note.tags)

    if not has_tag:
        joplin_repo.add_tag(note.id, test_tag)

        # Verify tag was added
        updated_notes = joplin_repo.find_notes_by_tag_prefix("to_read")
        updated_note = next((n for n in updated_notes if n.id == note.id), None)
        assert updated_note is not None
        assert any(t.title == test_tag for t in updated_note.tags)


@pytest.mark.integration
def test_creates_and_adds_new_tag_to_note(joplin_repo):
    """Create a new tag and add it to a note."""
    notes = joplin_repo.find_notes_by_tag_prefix("to_read")

    if not notes:
        pytest.skip("No test notes found in Joplin")

    note = notes[0]
    new_tag = "newly_created_integration_tag"

    # Remove the tag first if it exists
    existing_tags = joplin_repo.find_notes_by_tag_prefix(new_tag)
    for existing_note in existing_tags:
        for tag in existing_note.tags:
            if tag.title == new_tag:
                joplin_repo.remove_tag(existing_note.id, tag.id)

    # Now add the new tag
    joplin_repo.add_tag(note.id, new_tag)

    # Verify tag was created and added
    updated_notes = joplin_repo.find_notes_by_tag_prefix("to_read")
    updated_note = next((n for n in updated_notes if n.id == note.id), None)
    assert updated_note is not None
    assert any(t.title == new_tag for t in updated_note.tags)


@pytest.mark.integration
def test_removes_tag_from_note(joplin_repo):
    """Remove a tag from a note."""
    notes = joplin_repo.find_notes_by_tag_prefix("to_read")

    if not notes:
        pytest.skip("No test notes found in Joplin")

    # Find a note with multiple tags
    note = notes[0]
    if len(note.tags) < 2:
        pytest.skip("Test note must have at least 2 tags")

    tag_to_remove = note.tags[0]

    joplin_repo.remove_tag(note.id, tag_to_remove.id)

    # Verify tag was removed
    updated_notes = joplin_repo.find_notes_by_tag_prefix("to_read")
    updated_note = next((n for n in updated_notes if n.id == note.id), None)
    assert updated_note is not None
    assert not any(t.id == tag_to_remove.id for t in updated_note.tags)

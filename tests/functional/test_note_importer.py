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


def test_custom_tags_are_applied_alongside_fabric_tag():
    importer, repo = make_importer()
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com",
        fabric_pattern="summarize",
        tags=["kubernetes", "networking"],
    )

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    tag_titles = {t.title for t in note.tags}
    assert "fabric_summarize" in tag_titles
    assert "kubernetes" in tag_titles
    assert "networking" in tag_titles


def test_empty_tags_list_does_not_affect_fabric_tag():
    importer, repo = make_importer()
    entry = NoteImportEntry(
        title="My Article",
        url="https://example.com",
        fabric_pattern="summarize",
        tags=[],
    )

    result = importer.import_all([entry])

    note = repo.get(result.created[0].note_id)
    tag_titles = {t.title for t in note.tags}
    assert tag_titles == {"fabric_summarize"}

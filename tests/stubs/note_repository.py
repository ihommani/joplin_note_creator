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

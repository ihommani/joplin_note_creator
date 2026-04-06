from abc import ABC, abstractmethod
from src.domain.model.note import Note


class NoteRepository(ABC):
    @abstractmethod
    def find_notes_by_tag_prefix(self, prefix: str) -> list[Note]: ...

    @abstractmethod
    def update_note_body(self, note_id: str, body: str) -> None: ...

    @abstractmethod
    def add_tag(self, note_id: str, tag_title: str) -> None: ...

    @abstractmethod
    def remove_tag(self, note_id: str, tag_id: str) -> None: ...

from src.container import container
from src.domain.services.note_importer import NoteImporter
from src.domain.services.note_processor import NoteProcessor


def get_note_processor() -> NoteProcessor:
    return container.note_processor()


def get_note_importer() -> NoteImporter:
    return container.note_importer()

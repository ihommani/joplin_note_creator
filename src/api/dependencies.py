from src.container import container
from src.domain.services.note_processor import NoteProcessor

def get_note_processor() -> NoteProcessor:
    return container.note_processor()

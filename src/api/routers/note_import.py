from fastapi import APIRouter, Depends

from src.api.dependencies import get_note_importer
from src.domain.model.import_entry import NoteImportEntry
from src.domain.model.result import ImportResult
from src.domain.services.note_importer import NoteImporter

router = APIRouter(tags=["import"])


@router.post("/import", response_model=ImportResult)
def trigger_import(
    entries: list[NoteImportEntry],
    note_importer: NoteImporter = Depends(get_note_importer),
) -> ImportResult:
    return note_importer.import_all(entries)

from fastapi import APIRouter, Depends
from src.api.dependencies import get_note_processor
from src.domain.model.result import ProcessingResult
from src.domain.services.note_processor import NoteProcessor

router = APIRouter(tags=["process"])

@router.post("/process", response_model=ProcessingResult)
def trigger_process(note_processor: NoteProcessor = Depends(get_note_processor)) -> ProcessingResult:
    return note_processor.process_all()

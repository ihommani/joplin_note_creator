from fastapi import APIRouter, Depends
from src.domain.model.instruction import FABRIC_TAG_PREFIX
from src.domain.model.note import Note
from src.ports.note_repository import NoteRepository
from src.container import container

router = APIRouter(prefix="/notes", tags=["notes"])
PROCESSED_TAG_PREFIX = "generated-with-fabric-"

def get_repo() -> NoteRepository:
    return container.note_repository()

@router.get("/pending", response_model=list[Note])
def list_pending(repo: NoteRepository = Depends(get_repo)) -> list[Note]:
    return repo.find_notes_by_tag_prefix(FABRIC_TAG_PREFIX)

@router.get("/processed", response_model=list[Note])
def list_processed(repo: NoteRepository = Depends(get_repo)) -> list[Note]:
    return repo.find_notes_by_tag_prefix(PROCESSED_TAG_PREFIX)

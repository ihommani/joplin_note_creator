from pydantic import BaseModel


class LlmResult(BaseModel):
    model_config = {"frozen": True}

    content: str
    model_name: str


class ProcessedNote(BaseModel):
    model_config = {"frozen": True}

    note_id: str
    note_title: str
    instruction: str


class NoteFailure(BaseModel):
    model_config = {"frozen": True}

    note_id: str
    note_title: str
    reason: str


class ProcessingResult(BaseModel):
    model_config = {"frozen": True}

    processed: list[ProcessedNote] = []
    failed: list[NoteFailure] = []


class CreatedNote(BaseModel):
    model_config = {"frozen": True}

    note_id: str
    note_title: str


class ImportFailure(BaseModel):
    model_config = {"frozen": True}

    note_title: str
    url: str
    reason: str


class ImportResult(BaseModel):
    model_config = {"frozen": True}

    created: list[CreatedNote] = []
    failed: list[ImportFailure] = []

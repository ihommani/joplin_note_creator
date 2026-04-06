from pydantic import BaseModel


class LlmResult(BaseModel):
    model_config = {"frozen": True}

    content: str
    model_name: str


class NoteFailure(BaseModel):
    model_config = {"frozen": True}

    note_id: str
    reason: str


class ProcessingResult(BaseModel):
    model_config = {"frozen": True}

    processed: list[str] = []
    failed: list[NoteFailure] = []

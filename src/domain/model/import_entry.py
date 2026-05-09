from pydantic import BaseModel


class NoteImportEntry(BaseModel):
    model_config = {"frozen": True}

    title: str
    url: str
    fabric_pattern: str
    notebook: str = "mailbox"
    tags: list[str] = []

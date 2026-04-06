# src/domain/model/note.py
from datetime import datetime
from pydantic import BaseModel


class Tag(BaseModel):
    model_config = {"frozen": True}

    id: str
    title: str


class Note(BaseModel):
    model_config = {"frozen": True}

    id: str
    title: str
    body: str
    folder_id: str
    tags: list[Tag] = []
    created_time: datetime
    updated_time: datetime

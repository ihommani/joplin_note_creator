from pydantic import BaseModel
from src.domain.model.note import Tag

FABRIC_TAG_PREFIX = "fabric_"


class ProcessingInstruction(BaseModel):
    model_config = {"frozen": True}

    instruction_name: str
    source_tag: Tag

    @classmethod
    def from_tag(cls, tag: Tag) -> "ProcessingInstruction":
        if not tag.title.startswith(FABRIC_TAG_PREFIX):
            raise ValueError(f"Tag '{tag.title}' is not a fabric tag")
        instruction_name = tag.title[len(FABRIC_TAG_PREFIX):]
        if not instruction_name:
            raise ValueError(f"Tag '{tag.title}' has empty instruction name")
        return cls(instruction_name=instruction_name, source_tag=tag)

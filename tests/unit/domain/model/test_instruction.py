import pytest
from src.domain.model.note import Tag
from src.domain.model.instruction import ProcessingInstruction, FABRIC_TAG_PREFIX


def test_fabric_tag_prefix_constant():
    assert FABRIC_TAG_PREFIX == "fabric_"


def test_from_tag_extracts_instruction_name():
    tag = Tag(id="t-001", title="fabric_summarize")
    instruction = ProcessingInstruction.from_tag(tag)
    assert instruction.instruction_name == "summarize"
    assert instruction.source_tag == tag


def test_from_tag_extracts_multi_word_instruction():
    tag = Tag(id="t-001", title="fabric_youtube_summary")
    instruction = ProcessingInstruction.from_tag(tag)
    assert instruction.instruction_name == "youtube_summary"


def test_from_tag_rejects_non_fabric_tag():
    tag = Tag(id="t-001", title="to_read")
    with pytest.raises(ValueError, match="not a fabric tag"):
        ProcessingInstruction.from_tag(tag)


def test_from_tag_rejects_empty_instruction_name():
    tag = Tag(id="t-001", title="fabric_")
    with pytest.raises(ValueError, match="empty instruction name"):
        ProcessingInstruction.from_tag(tag)

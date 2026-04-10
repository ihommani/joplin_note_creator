import pytest
from pydantic import ValidationError
from src.domain.model.result import LlmResult, NoteFailure, ProcessedNote, ProcessingResult


def test_llm_result_stores_content_and_model():
    result = LlmResult(content="Generated text", model_name="llama3")
    assert result.content == "Generated text"
    assert result.model_name == "llama3"


def test_llm_result_requires_content():
    with pytest.raises(ValidationError):
        LlmResult(model_name="llama3")


def test_processed_note_stores_id_title_and_instruction():
    note = ProcessedNote(note_id="n-001", note_title="My Article", instruction="summarize")
    assert note.note_id == "n-001"
    assert note.note_title == "My Article"
    assert note.instruction == "summarize"


def test_note_failure_stores_note_id_title_and_reason():
    failure = NoteFailure(note_id="n-001", note_title="My Article", reason="Transcript unavailable")
    assert failure.note_id == "n-001"
    assert failure.note_title == "My Article"
    assert failure.reason == "Transcript unavailable"


def test_processing_result_defaults_empty():
    result = ProcessingResult()
    assert result.processed == []
    assert result.failed == []


def test_processing_result_stores_processed_and_failed():
    result = ProcessingResult(
        processed=[
            ProcessedNote(note_id="n-001", note_title="Article", instruction="summarize"),
            ProcessedNote(note_id="n-002", note_title="Video", instruction="youtube_summary"),
        ],
        failed=[NoteFailure(note_id="n-003", note_title="Broken", reason="timeout")],
    )
    assert len(result.processed) == 2
    assert len(result.failed) == 1
    assert result.failed[0].note_id == "n-003"

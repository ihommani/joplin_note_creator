import logging
from datetime import datetime, timezone

import pytest

from src.domain.model.note import Note, Tag
from src.domain.model.result import LlmResult
from src.domain.services.note_processor import NoteProcessor
from tests.stubs.content_extractor import StubContentExtractor
from tests.stubs.llm_runner import StubLlmRunner
from tests.stubs.note_repository import InMemoryNoteRepository

LOGGER_NAME = "joplin_note_creator.processor"
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _make_note(note_id: str, tag_title: str = "fabric_summarize") -> Note:
    return Note(
        id=note_id,
        title=f"Note {note_id}",
        body="https://example.com/article",
        folder_id="f-001",
        tags=[Tag(id=f"tag-{note_id}", title=tag_title)],
        created_time=NOW,
        updated_time=NOW,
    )


def _make_processor(notes=None, extractor=None, runner=None) -> NoteProcessor:
    return NoteProcessor(
        note_repository=InMemoryNoteRepository(notes or []),
        content_extractor=extractor or StubContentExtractor(),
        llm_runner=runner or StubLlmRunner(),
    )


class TestNoteProcessorLogging:
    def test_logs_how_many_pending_notes_found(self, caplog):
        notes = [_make_note("n-001"), _make_note("n-002")]
        processor = _make_processor(notes=notes)

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        assert "2 pending notes" in caplog.text

    def test_logs_zero_pending_notes(self, caplog):
        processor = _make_processor()

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        assert "0 pending notes" in caplog.text

    def test_logs_note_title_and_instruction_when_processing_starts(self, caplog):
        note = _make_note("n-001", tag_title="fabric_summarize")
        processor = _make_processor(notes=[note])

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        assert "Note n-001" in caplog.text
        assert "summarize" in caplog.text

    def test_logs_success_for_processed_note(self, caplog):
        note = _make_note("n-001")
        processor = _make_processor(notes=[note])

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        success_records = [r for r in caplog.records if r.levelno == logging.INFO and "Note n-001" in r.message]
        assert len(success_records) >= 1

    def test_logs_warning_on_note_failure(self, caplog):
        note = _make_note("n-001")
        extractor = StubContentExtractor(error=RuntimeError("fetch failed"))
        processor = _make_processor(notes=[note], extractor=extractor)

        with caplog.at_level(logging.WARNING, logger=LOGGER_NAME):
            processor.process_all()

        warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert len(warning_records) == 1
        assert "Note n-001" in warning_records[0].message
        assert "fetch failed" in warning_records[0].message

    def test_logs_processing_summary_at_end(self, caplog):
        notes = [_make_note("n-001"), _make_note("n-002")]
        extractor = StubContentExtractor(error=RuntimeError("fail"))
        processor = _make_processor(notes=notes, extractor=extractor)

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        assert "0 processed" in caplog.text
        assert "2 failed" in caplog.text

    def test_logs_extracted_content_length_at_debug(self, caplog):
        note = _make_note("n-001")
        extractor = StubContentExtractor(responses={"https://example.com/article": "hello world"})
        processor = _make_processor(notes=[note], extractor=extractor)

        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            processor.process_all()

        assert "11" in caplog.text  # len("hello world")

    def test_logs_llm_model_used_at_debug(self, caplog):
        note = _make_note("n-001")
        runner = StubLlmRunner(result=LlmResult(content="summary", model_name="llama3"))
        processor = _make_processor(notes=[note], runner=runner)

        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            processor.process_all()

        assert "llama3" in caplog.text

    def test_per_note_log_lines_carry_note_id(self, caplog):
        note = _make_note("n-001abcde")
        processor = _make_processor(notes=[note])

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        per_note_records = [r for r in caplog.records if getattr(r, "note_id", None) == "n-001abc"]
        assert len(per_note_records) >= 1

    def test_summary_log_lines_carry_default_note_id(self, caplog):
        processor = _make_processor()

        with caplog.at_level(logging.INFO, logger=LOGGER_NAME):
            processor.process_all()

        # "Found 0 pending notes" and "Processing complete" are emitted on the base logger
        summary_records = [r for r in caplog.records if "pending notes" in r.message or "complete" in r.message]
        assert len(summary_records) >= 1
        for record in summary_records:
            assert getattr(record, "note_id", "-") == "-"

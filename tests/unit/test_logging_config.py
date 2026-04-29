import logging

import pytest

from src.logging_config import NoteIdFilter, configure_logging


class TestConfigureLogging:
    def test_info_level_sets_info(self):
        configure_logging("info")
        assert logging.getLogger("joplin_note_creator").level == logging.INFO

    def test_debug_level_sets_debug(self):
        configure_logging("debug")
        assert logging.getLogger("joplin_note_creator").level == logging.DEBUG

    def test_warning_level_sets_warning(self):
        configure_logging("warning")
        assert logging.getLogger("joplin_note_creator").level == logging.WARNING

    def test_silent_level_sets_critical(self):
        configure_logging("silent")
        assert logging.getLogger("joplin_note_creator").level == logging.CRITICAL

    def test_invalid_level_raises_value_error(self):
        with pytest.raises(ValueError, match="Invalid log level"):
            configure_logging("verbose")

    def test_note_id_filter_is_on_root_handler(self):
        configure_logging("info")
        root_handlers = logging.getLogger().handlers
        assert root_handlers, "basicConfig should have installed at least one handler"
        filter_types = [type(f) for h in root_handlers for f in h.filters]
        assert NoteIdFilter in filter_types


class TestNoteIdFilter:
    def test_adds_default_note_id_when_missing(self):
        f = NoteIdFilter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="hello", args=(), exc_info=None,
        )
        f.filter(record)
        assert record.note_id == "-"

    def test_preserves_existing_note_id(self):
        f = NoteIdFilter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="hello", args=(), exc_info=None,
        )
        record.note_id = "abc12345"
        f.filter(record)
        assert record.note_id == "abc12345"

    def test_filter_always_returns_true(self):
        f = NoteIdFilter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="hello", args=(), exc_info=None,
        )
        assert f.filter(record) is True

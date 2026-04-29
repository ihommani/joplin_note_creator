import logging
from unittest.mock import MagicMock, Mock, patch

import httpx
import pytest

from src.adapters.joplin.note_repository import JoplinNoteRepository

LOGGER_NAME = "joplin_note_creator.repository"


class TestJoplinRepositoryLogging:
    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_logs_http_get_requests_at_debug(self, mock_client_class, caplog):
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.get.return_value = Mock(json=lambda: {"items": [], "has_more": False})

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="t")

        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            repo.find_notes_by_tag_prefix("fabric_")

        debug_records = [r for r in caplog.records if r.levelno == logging.DEBUG]
        assert len(debug_records) >= 1
        assert any("GET" in r.message for r in debug_records)

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_logs_http_put_requests_at_debug(self, mock_client_class, caplog):
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.put.return_value = Mock()

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="t")

        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            repo.update_note_body("note-1", "new body")

        debug_records = [r for r in caplog.records if r.levelno == logging.DEBUG]
        assert any("PUT" in r.message for r in debug_records)

    @patch("src.adapters.joplin.note_repository.httpx.Client")
    def test_does_not_log_auth_token(self, mock_client_class, caplog):
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__.return_value = mock_client
        mock_client.get.return_value = Mock(json=lambda: {"items": [], "has_more": False})

        repo = JoplinNoteRepository(base_url="http://localhost:3333", token="secret-token-xyz")

        with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
            repo.find_notes_by_tag_prefix("fabric_")

        assert "secret-token-xyz" not in caplog.text

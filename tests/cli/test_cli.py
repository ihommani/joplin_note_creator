from unittest.mock import MagicMock, patch

import httpx
import pytest
from typer.testing import CliRunner

from src.cli.main import app

runner = CliRunner()

PROCESS_RESPONSE = {
    "processed": [{"note_id": "n-001", "note_title": "My Pending Note", "instruction": "summarize"}],
    "failed": [],
}

PENDING_NOTES_RESPONSE = [
    {
        "id": "n-001",
        "title": "My Pending Note",
        "body": "https://example.com",
        "folder_id": "f-001",
        "tags": [],
        "created_time": "2026-01-01T00:00:00Z",
        "updated_time": "2026-01-01T00:00:00Z",
    }
]

PROCESSED_NOTES_RESPONSE = [
    {
        "id": "n-002",
        "title": "My Processed Note",
        "body": "https://example.com",
        "folder_id": "f-001",
        "tags": [],
        "created_time": "2026-01-01T00:00:00Z",
        "updated_time": "2026-01-01T00:00:00Z",
    }
]

CONFIG_RESPONSE = {
    "model": "claude-3-haiku",
    "joplin_port": 41184,
    "joplin_token": "tok123",
}

UPDATED_CONFIG_RESPONSE = {
    "model": "gpt-4o",
    "joplin_port": 41184,
    "joplin_token": "tok123",
}


def _mock_response(json_data, status_code=200):
    response = MagicMock(spec=httpx.Response)
    response.status_code = status_code
    response.json.return_value = json_data
    response.raise_for_status = MagicMock()
    return response


def test_process_prints_note_title_and_instruction():
    with patch("httpx.Client.request", return_value=_mock_response(PROCESS_RESPONSE)):
        result = runner.invoke(app, ["process"])
    assert result.exit_code == 0
    assert "My Pending Note" in result.output
    assert "summarize" in result.output


def test_process_prints_status_message_before_result():
    with patch("httpx.Client.request", return_value=_mock_response(PROCESS_RESPONSE)):
        result = runner.invoke(app, ["process"])
    assert result.exit_code == 0
    processing_pos = result.output.index("Processing")
    result_pos = result.output.index("My Pending Note")
    assert processing_pos < result_pos


def test_notes_pending_lists_note_titles():
    with patch("httpx.Client.request", return_value=_mock_response(PENDING_NOTES_RESPONSE)):
        result = runner.invoke(app, ["notes", "pending"])
    assert result.exit_code == 0
    assert "My Pending Note" in result.output


def test_notes_processed_lists_note_titles():
    with patch("httpx.Client.request", return_value=_mock_response(PROCESSED_NOTES_RESPONSE)):
        result = runner.invoke(app, ["notes", "processed"])
    assert result.exit_code == 0
    assert "My Processed Note" in result.output


def test_config_show_prints_model_name():
    with patch("httpx.Client.request", return_value=_mock_response(CONFIG_RESPONSE)):
        result = runner.invoke(app, ["config", "show"])
    assert result.exit_code == 0
    assert "claude-3-haiku" in result.output


def test_config_set_model_prints_updated_config():
    with patch("httpx.Client.request", return_value=_mock_response(UPDATED_CONFIG_RESPONSE)):
        result = runner.invoke(app, ["config", "set", "--model", "gpt-4o"])
    assert result.exit_code == 0
    assert "gpt-4o" in result.output


def test_process_exits_nonzero_on_http_error():
    error_response = _mock_response({}, status_code=500)
    error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Server Error", request=MagicMock(), response=error_response
    )
    with patch("httpx.Client.request", return_value=error_response):
        result = runner.invoke(app, ["process"])
    assert result.exit_code != 0


def test_notes_pending_exits_nonzero_on_http_error():
    error_response = _mock_response({}, status_code=500)
    error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Server Error", request=MagicMock(), response=error_response
    )
    with patch("httpx.Client.request", return_value=error_response):
        result = runner.invoke(app, ["notes", "pending"])
    assert result.exit_code != 0


def test_http_error_with_json_detail_shows_detail_message():
    error_response = _mock_response({"detail": "Cannot connect to Joplin at http://localhost:41184. Is the Joplin Web Clipper service running?"}, status_code=503)
    error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "Service Unavailable", request=MagicMock(), response=error_response
    )
    with patch("httpx.Client.request", return_value=error_response):
        result = runner.invoke(app, ["notes", "pending"])
    assert result.exit_code != 0
    assert "Cannot connect to Joplin" in result.output
    assert "41184" in result.output


def test_short_help_flag_works():
    result = runner.invoke(app, ["-h"])
    assert result.exit_code == 0
    assert "Usage" in result.output


def test_base_url_can_be_overridden():
    captured_base_urls = []

    def capture_request(self, method, url, **kwargs):
        captured_base_urls.append(str(self.base_url))
        return _mock_response(PROCESS_RESPONSE)

    with patch("httpx.Client.request", capture_request):
        result = runner.invoke(app, ["--base-url", "http://myserver:9000", "process"])

    assert result.exit_code == 0
    assert any("myserver:9000" in base_url for base_url in captured_base_urls)


def test_notes_pending_shows_helpful_message_when_api_server_unreachable():
    with patch("httpx.Client.request", side_effect=httpx.ConnectError("Connection refused")):
        result = runner.invoke(app, ["notes", "pending"])
    assert result.exit_code != 0
    assert "localhost:8000" in result.output


def test_process_shows_helpful_message_when_api_server_unreachable():
    with patch("httpx.Client.request", side_effect=httpx.ConnectError("Connection refused")):
        result = runner.invoke(app, ["process"])
    assert result.exit_code != 0
    assert "localhost:8000" in result.output

from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from src.api.main import serve_app

runner = CliRunner()


class TestServeCommand:
    def test_default_log_level_is_info(self):
        with patch("src.api.main.uvicorn.run"), patch("src.api.main.configure_logging") as mock_configure:
            runner.invoke(serve_app, [])
        mock_configure.assert_called_once_with("info")

    def test_debug_log_level_is_passed_through(self):
        with patch("src.api.main.uvicorn.run"), patch("src.api.main.configure_logging") as mock_configure:
            runner.invoke(serve_app, ["--log-level", "debug"])
        mock_configure.assert_called_once_with("debug")

    def test_silent_log_level_is_passed_through(self):
        with patch("src.api.main.uvicorn.run"), patch("src.api.main.configure_logging") as mock_configure:
            runner.invoke(serve_app, ["--log-level", "silent"])
        mock_configure.assert_called_once_with("silent")

    def test_warning_log_level_is_passed_through(self):
        with patch("src.api.main.uvicorn.run"), patch("src.api.main.configure_logging") as mock_configure:
            runner.invoke(serve_app, ["--log-level", "warning"])
        mock_configure.assert_called_once_with("warning")

    def test_invalid_log_level_exits_with_error(self):
        with patch("src.api.main.uvicorn.run"):
            result = runner.invoke(serve_app, ["--log-level", "verbose"])
        assert result.exit_code != 0

    def test_logs_worker_count_at_startup(self, caplog):
        import logging
        from unittest.mock import MagicMock

        mock_config = MagicMock()
        mock_config.workers = 1

        with (
            patch("src.api.main.uvicorn.run"),
            patch("src.api.main.configure_logging"),
            patch("src.api.main.AppConfig", return_value=mock_config),
            patch("src.api.main.wire_production_container"),
        ):
            with caplog.at_level(logging.INFO, logger="joplin_note_creator.api"):
                runner.invoke(serve_app, [])

        assert any("worker" in r.message for r in caplog.records)

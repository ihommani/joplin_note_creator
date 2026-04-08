# tests/unit/test_fabric_runner.py
import pytest
from unittest.mock import Mock, patch
import subprocess
from src.adapters.fabric.llm_runner import FabricLlmRunner
from src.domain.model.result import LlmResult


class TestFabricLlmRunnerSuccess:
    def test_run_returns_llm_result_with_content_and_model_name(self):
        """Test successful fabric execution returns correct LlmResult."""
        mock_result = Mock()
        mock_result.stdout = "Generated summary text"
        mock_result.returncode = 0

        with patch("subprocess.run", return_value=mock_result):
            runner = FabricLlmRunner(model="gpt-4")
            result = runner.run(content="Test content", instruction="summarize")

        assert isinstance(result, LlmResult)
        assert result.content == "Generated summary text"
        assert result.model_name == "gpt-4"

    def test_run_calls_fabric_cli_with_correct_args(self):
        """Test that fabric CLI is called with correct arguments."""
        mock_result = Mock()
        mock_result.stdout = "output"
        mock_result.returncode = 0

        with patch("subprocess.run", return_value=mock_result) as mock_run:
            runner = FabricLlmRunner(model="gpt-4")
            runner.run(content="Test content", instruction="summarize")

        mock_run.assert_called_once_with(
            ["fabric-ai", "--pattern", "summarize", "--model", "gpt-4"],
            input="Test content",
            capture_output=True,
            text=True,
            timeout=300,
        )

    def test_run_with_different_model_passes_correct_model(self):
        """Test that different models are passed correctly to fabric."""
        mock_result = Mock()
        mock_result.stdout = "output"
        mock_result.returncode = 0

        with patch("subprocess.run", return_value=mock_result) as mock_run:
            runner = FabricLlmRunner(model="claude-opus")
            runner.run(content="Test content", instruction="extract")

        mock_run.assert_called_once_with(
            ["fabric-ai", "--pattern", "extract", "--model", "claude-opus"],
            input="Test content",
            capture_output=True,
            text=True,
            timeout=300,
        )


class TestFabricLlmRunnerFailure:
    def test_run_raises_runtime_error_on_non_zero_returncode(self):
        """Test that non-zero returncode raises RuntimeError with stderr."""
        mock_result = Mock()
        mock_result.returncode = 1
        mock_result.stderr = "fabric error: pattern not found"

        with patch("subprocess.run", return_value=mock_result):
            runner = FabricLlmRunner(model="gpt-4")

            with pytest.raises(RuntimeError) as exc_info:
                runner.run(content="Test content", instruction="unknown")

            assert "fabric failed: fabric error: pattern not found" in str(exc_info.value)

    def test_run_raises_runtime_error_on_timeout(self):
        """Test that subprocess timeout is caught and re-raised as RuntimeError."""
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("fabric", 300)):
            runner = FabricLlmRunner(model="gpt-4")

            with pytest.raises(RuntimeError) as exc_info:
                runner.run(content="Test content", instruction="summarize")

            assert "fabric failed" in str(exc_info.value)
            assert "timeout" in str(exc_info.value).lower()

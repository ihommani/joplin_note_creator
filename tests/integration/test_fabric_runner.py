import os
import pytest
from src.adapters.fabric.llm_runner import FabricLlmRunner
from src.domain.model.result import LlmResult

MODEL = os.getenv("FABRIC_MODEL", "llama3")


@pytest.mark.integration
def test_fabric_runner_returns_llm_result():
    """fabric CLI is installed and reachable, and runs a pattern."""
    runner = FabricLlmRunner(model=MODEL)
    result = runner.run(content="Hello world.", instruction="summarize")
    assert isinstance(result, LlmResult)
    assert result.model_name == MODEL
    assert len(result.content) > 0


@pytest.mark.integration
def test_fabric_runner_uses_correct_model():
    """Model name injected at construction is reported back in LlmResult."""
    runner = FabricLlmRunner(model=MODEL)
    result = runner.run(content="Short test.", instruction="summarize")
    assert result.model_name == MODEL


@pytest.mark.integration
def test_fabric_runner_raises_on_unknown_pattern():
    """Non-existent fabric pattern causes RuntimeError."""
    runner = FabricLlmRunner(model=MODEL)
    with pytest.raises(RuntimeError, match="fabric failed"):
        runner.run(content="Test content", instruction="this_pattern_does_not_exist_xyz")

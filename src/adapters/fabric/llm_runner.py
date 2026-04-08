# src/adapters/fabric/llm_runner.py
import subprocess
from src.ports.llm_runner import LlmRunner
from src.domain.model.result import LlmResult


class FabricLlmRunner(LlmRunner):
    def __init__(self, model: str):
        self._model = model

    def run(self, content: str, instruction: str) -> LlmResult:
        try:
            result = subprocess.run(
                ["fabric-ai", "--pattern", instruction, "--model", self._model],
                input=content,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("fabric failed: timeout (exceeded 300 seconds)")

        if result.returncode != 0:
            raise RuntimeError(f"fabric failed: {result.stderr}")

        return LlmResult(content=result.stdout, model_name=self._model)

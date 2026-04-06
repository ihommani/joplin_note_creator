from src.domain.model.result import LlmResult
from src.ports.llm_runner import LlmRunner


class StubLlmRunner(LlmRunner):
    def __init__(
        self,
        result: LlmResult | None = None,
        error: Exception | None = None,
    ):
        self._result = result or LlmResult(content="stub content", model_name="stub-model")
        self._error = error

    def run(self, content: str, instruction: str) -> LlmResult:
        if self._error:
            raise self._error
        return self._result

from abc import ABC, abstractmethod
from src.domain.model.result import LlmResult


class LlmRunner(ABC):
    @abstractmethod
    def run(self, content: str, instruction: str) -> LlmResult: ...

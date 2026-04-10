# src/adapters/fabric/llm_runner.py
import subprocess
from pathlib import Path

from src.ports.llm_runner import LlmRunner
from src.domain.model.result import LlmResult


class FabricLlmRunner(LlmRunner):
    CONTEXTS_DIR = Path.home() / ".config" / "fabric" / "contexts"
    PRESERVE_LANGUAGE_CONTEXT = "joplin_preserve_language"
    _PRESERVE_LANGUAGE_CONTENT = (
        "Preserve the native language of the content you're processing. "
        "Do not translate it to another language. "
        "Respond in the same language as the input."
    )

    def __init__(self, model: str, preserve_language: bool = False):
        self._model = model
        self._preserve_language = preserve_language
        if preserve_language:
            self._ensure_context_file()

    def _ensure_context_file(self) -> None:
        context_path = self.CONTEXTS_DIR / self.PRESERVE_LANGUAGE_CONTEXT
        if not context_path.exists():
            context_path.write_text(self._PRESERVE_LANGUAGE_CONTENT)

    def run(self, content: str, instruction: str) -> LlmResult:
        cmd = ["fabric-ai", "--pattern", instruction, "--model", self._model]
        if self._preserve_language:
            cmd += ["--context", self.PRESERVE_LANGUAGE_CONTEXT]
        try:
            result = subprocess.run(
                cmd,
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

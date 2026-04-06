from src.ports.content_extractor import ContentExtractor


class StubContentExtractor(ContentExtractor):
    def __init__(
        self,
        responses: dict[str, str] | None = None,
        error: Exception | None = None,
    ):
        self._responses = responses or {}
        self._error = error

    def extract(self, url: str) -> str:
        if self._error:
            raise self._error
        return self._responses.get(url, f"stub content for {url}")

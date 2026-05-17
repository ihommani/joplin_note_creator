from urllib.parse import urlparse

from src.ports.content_extractor import ContentExtractor


_YOUTUBE_HOSTS = {"www.youtube.com", "youtube.com", "youtu.be"}
_PATREON_HOSTS = {"www.patreon.com", "patreon.com"}


class CompositeContentExtractor(ContentExtractor):
    def __init__(
        self,
        youtube_extractor: ContentExtractor,
        web_extractor: ContentExtractor,
        patreon_extractor: ContentExtractor | None = None,
    ):
        self._youtube = youtube_extractor
        self._web = web_extractor
        self._patreon = patreon_extractor

    def extract(self, url: str) -> str:
        host = urlparse(url).netloc
        if host in _YOUTUBE_HOSTS:
            return self._youtube.extract(url)
        if host in _PATREON_HOSTS and self._patreon is not None:
            return self._patreon.extract(url)
        return self._web.extract(url)

from urllib.parse import urlparse

from src.ports.content_extractor import ContentExtractor


_YOUTUBE_HOSTS = {"www.youtube.com", "youtube.com", "youtu.be"}


class CompositeContentExtractor(ContentExtractor):
    def __init__(self, youtube_extractor: ContentExtractor, web_extractor: ContentExtractor):
        self._youtube = youtube_extractor
        self._web = web_extractor

    def extract(self, url: str) -> str:
        if urlparse(url).netloc in _YOUTUBE_HOSTS:
            return self._youtube.extract(url)
        return self._web.extract(url)

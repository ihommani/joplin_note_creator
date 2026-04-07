import trafilatura

from src.ports.content_extractor import ContentExtractor


class WebContentExtractor(ContentExtractor):
    def extract(self, url: str) -> str:
        downloaded = trafilatura.fetch_url(url)
        if downloaded is None:
            raise RuntimeError(f"Failed to fetch URL: {url}")
        text = trafilatura.extract(downloaded)
        if text is None:
            raise RuntimeError(f"Failed to extract text from URL: {url}")
        return text

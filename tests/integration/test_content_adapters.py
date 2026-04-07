import pytest
from src.adapters.content.youtube import YoutubeContentExtractor
from src.adapters.content.web import WebContentExtractor
from src.adapters.content.composite import CompositeContentExtractor


@pytest.mark.integration
def test_youtube_extractor_fetches_real_transcript():
    """Fetches a real YouTube transcript (requires network + valid video)."""
    extractor = YoutubeContentExtractor()
    # Use a well-known video known to have English captions
    result = extractor.extract("https://www.youtube.com/watch?v=jNQXAC9IVRw")
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.integration
def test_web_extractor_fetches_real_article():
    """Fetches and extracts text from a real web page."""
    extractor = WebContentExtractor()
    result = extractor.extract("https://example.com")
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.integration
def test_composite_routes_youtube_correctly():
    """CompositeContentExtractor delegates YouTube URLs to YoutubeContentExtractor."""
    extractor = CompositeContentExtractor(
        youtube_extractor=YoutubeContentExtractor(),
        web_extractor=WebContentExtractor(),
    )
    result = extractor.extract("https://www.youtube.com/watch?v=jNQXAC9IVRw")
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.integration
def test_composite_routes_web_correctly():
    """CompositeContentExtractor delegates non-YouTube URLs to WebContentExtractor."""
    extractor = CompositeContentExtractor(
        youtube_extractor=YoutubeContentExtractor(),
        web_extractor=WebContentExtractor(),
    )
    result = extractor.extract("https://example.com")
    assert isinstance(result, str)
    assert len(result) > 0

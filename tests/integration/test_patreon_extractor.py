import os
import pytest
from src.adapters.content.patreon import PatreonContentExtractor


@pytest.mark.patreon_integration
def test_patreon_extractor_fetches_real_transcript():
    """Fetches a real Patreon video transcript (requires auth + captions)."""
    url = os.environ.get("PATREON_TEST_URL")
    if not url:
        pytest.skip("Set PATREON_TEST_URL to a Patreon video URL with captions")
    browser = os.environ.get("APP_PATREON_COOKIES_BROWSER", "brave")
    extractor = PatreonContentExtractor(browser)
    result = extractor.extract(url)
    assert isinstance(result, str)
    assert len(result) > 0
    assert "-->" in result

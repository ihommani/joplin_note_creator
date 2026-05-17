# Patreon Content Extractor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `PatreonContentExtractor` that downloads VTT subtitles from Patreon videos via yt-dlp with browser cookie auth, producing a timestamped transcript for the fabric processing pipeline.

**Architecture:** A new `PatreonContentExtractor` class mirrors the existing `YoutubeContentExtractor` pattern — it implements the `ContentExtractor` port and is wired into `CompositeContentExtractor` alongside the YouTube and web extractors. Authentication uses yt-dlp's `--cookies-from-browser` mechanism, configured via `APP_PATREON_COOKIES_BROWSER` in `.env`.

**Tech Stack:** `yt-dlp` (Python API), `urllib.request` (subtitle fetch), `re` (VTT parsing), `pydantic-settings` (config).

---

## File Map

| Action | File |
|---|---|
| Create | `src/adapters/content/patreon.py` |
| Modify | `src/adapters/content/composite.py` |
| Modify | `src/domain/model/config.py` |
| Modify | `src/api/main.py` |
| Modify | `pyproject.toml` |
| Modify | `.env.example` |
| Modify | `README.md` |
| Modify | `tests/unit/test_content_adapters.py` |
| Modify | `tests/integration/conftest.py` |
| Create | `tests/integration/test_patreon_extractor.py` |
| Modify | `pyproject.toml` (pytest markers) |

---

## Task 1: Add yt-dlp dependency

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add yt-dlp to project dependencies**

In `pyproject.toml`, add `"yt-dlp>=2024.1.0"` to the `dependencies` list:

```toml
dependencies = [
    "fastapi>=0.111.0",
    "uvicorn[standard]>=0.30.0",
    "pydantic>=2.7.0",
    "pydantic-settings>=2.3.0",
    "dependency-injector>=4.41.0",
    "typer>=0.12.0",
    "streamlit>=1.35.0",
    "youtube-transcript-api>=0.6.0",
    "trafilatura>=1.9.0",
    "httpx>=0.27.0",
    "yt-dlp>=2024.1.0",
]
```

- [ ] **Step 2: Sync dependencies**

```bash
uv sync
```

Expected: resolves and installs `yt-dlp` without errors.

- [ ] **Step 3: Verify import works**

```bash
uv run python -c "import yt_dlp; print(yt_dlp.version.__version__)"
```

Expected: prints a version string (e.g. `2024.xx.xx`).

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "chore: add yt-dlp dependency"
```

---

## Task 2: Implement `_parse_vtt`

**Files:**
- Create: `src/adapters/content/patreon.py` (skeleton + `_parse_vtt` only)
- Modify: `tests/unit/test_content_adapters.py`

- [ ] **Step 1: Write the failing tests**

Add a new class `TestPatreonContentExtractor` to `tests/unit/test_content_adapters.py`:

```python
from src.adapters.content.patreon import PatreonContentExtractor


class TestPatreonContentExtractor:
    def test_parse_vtt_strips_webvtt_header(self):
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nHello.\n"
        result = PatreonContentExtractor._parse_vtt(vtt)
        assert "WEBVTT" not in result

    def test_parse_vtt_preserves_timestamp_lines(self):
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nHello.\n"
        result = PatreonContentExtractor._parse_vtt(vtt)
        assert "00:00:01.000 --> 00:00:04.000" in result

    def test_parse_vtt_strips_html_markup_from_text(self):
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\n<c>Hello</c>, <b>world</b>.\n"
        result = PatreonContentExtractor._parse_vtt(vtt)
        assert "Hello, world." in result
        assert "<c>" not in result
        assert "<b>" not in result

    def test_parse_vtt_removes_consecutive_duplicate_text(self):
        vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:04.000\nHello there.\n\n"
            "00:00:04.000 --> 00:00:07.000\nHello there.\n\n"
            "00:00:07.000 --> 00:00:10.000\nNew content.\n"
        )
        result = PatreonContentExtractor._parse_vtt(vtt)
        assert result.count("Hello there.") == 1
        assert "00:00:07.000 --> 00:00:10.000" in result

    def test_parse_vtt_drops_timestamp_of_duplicate_cue(self):
        vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:04.000\nHello there.\n\n"
            "00:00:04.000 --> 00:00:07.000\nHello there.\n\n"
            "00:00:07.000 --> 00:00:10.000\nNew content.\n"
        )
        result = PatreonContentExtractor._parse_vtt(vtt)
        assert "00:00:04.000 --> 00:00:07.000" not in result

    def test_parse_vtt_returns_empty_string_for_empty_input(self):
        assert PatreonContentExtractor._parse_vtt("") == ""

    def test_parse_vtt_interleaves_timestamps_and_text(self):
        vtt = (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:04.000\nFirst line.\n\n"
            "00:00:04.000 --> 00:00:07.000\nSecond line.\n"
        )
        result = PatreonContentExtractor._parse_vtt(vtt)
        assert result == (
            "00:00:01.000 --> 00:00:04.000\n"
            "First line.\n"
            "00:00:04.000 --> 00:00:07.000\n"
            "Second line."
        )
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestPatreonContentExtractor -v
```

Expected: `ModuleNotFoundError` — `src.adapters.content.patreon` does not exist yet.

- [ ] **Step 3: Create `src/adapters/content/patreon.py` with `_parse_vtt`**

```python
import re
import urllib.request

import yt_dlp

from src.ports.content_extractor import ContentExtractor


class PatreonContentExtractor(ContentExtractor):
    def __init__(self, browser: str) -> None:
        self._browser = browser

    def extract(self, url: str) -> str:
        raise NotImplementedError

    @staticmethod
    def _parse_vtt(content: str) -> str:
        result = []
        current_timestamp = None
        prev_text = None
        for line in content.splitlines():
            if line.startswith("WEBVTT"):
                continue
            if re.match(r"\d{2}:\d{2}:\d{2}\.\d{3} --> ", line):
                current_timestamp = line
                continue
            if not line.strip():
                continue
            text = re.sub(r"<[^>]+>", "", line).strip()
            if not text:
                continue
            if text == prev_text:
                current_timestamp = None
                continue
            if current_timestamp:
                result.append(current_timestamp)
                current_timestamp = None
            result.append(text)
            prev_text = text
        return "\n".join(result)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestPatreonContentExtractor -v
```

Expected: all 7 `_parse_vtt` tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/adapters/content/patreon.py tests/unit/test_content_adapters.py
git commit -m "feat: add PatreonContentExtractor with VTT parsing"
```

---

## Task 3: Implement `_pick_subtitle_url`

**Files:**
- Modify: `src/adapters/content/patreon.py`
- Modify: `tests/unit/test_content_adapters.py`

- [ ] **Step 1: Write the failing tests**

Add to `TestPatreonContentExtractor` in `tests/unit/test_content_adapters.py`:

```python
    def test_pick_subtitle_url_prefers_manual_over_auto_captions(self):
        info = {
            "subtitles": {"en": [{"ext": "vtt", "url": "https://manual.vtt"}]},
            "automatic_captions": {"en": [{"ext": "vtt", "url": "https://auto.vtt"}]},
        }
        url = PatreonContentExtractor._pick_subtitle_url(info, "https://patreon.com/posts/1")
        assert url == "https://manual.vtt"

    def test_pick_subtitle_url_falls_back_to_auto_captions(self):
        info = {
            "subtitles": {},
            "automatic_captions": {"en": [{"ext": "vtt", "url": "https://auto.vtt"}]},
        }
        url = PatreonContentExtractor._pick_subtitle_url(info, "https://patreon.com/posts/1")
        assert url == "https://auto.vtt"

    def test_pick_subtitle_url_prefers_vtt_format(self):
        info = {
            "subtitles": {
                "en": [
                    {"ext": "ttml", "url": "https://sub.ttml"},
                    {"ext": "vtt", "url": "https://sub.vtt"},
                ]
            },
            "automatic_captions": {},
        }
        url = PatreonContentExtractor._pick_subtitle_url(info, "https://patreon.com/posts/1")
        assert url == "https://sub.vtt"

    def test_pick_subtitle_url_raises_when_no_subtitles(self):
        info = {"subtitles": {}, "automatic_captions": {}}
        with pytest.raises(RuntimeError, match="No subtitles available"):
            PatreonContentExtractor._pick_subtitle_url(info, "https://patreon.com/posts/1")

    def test_pick_subtitle_url_raises_when_keys_missing(self):
        with pytest.raises(RuntimeError, match="No subtitles available"):
            PatreonContentExtractor._pick_subtitle_url({}, "https://patreon.com/posts/1")
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestPatreonContentExtractor::test_pick_subtitle_url_prefers_manual_over_auto_captions -v
```

Expected: `AttributeError` — `_pick_subtitle_url` not defined yet.

- [ ] **Step 3: Add `_pick_subtitle_url` to `PatreonContentExtractor`**

Add the following static method to `PatreonContentExtractor` in `src/adapters/content/patreon.py`:

```python
    @staticmethod
    def _pick_subtitle_url(info: dict, url: str) -> str:
        for source in ("subtitles", "automatic_captions"):
            tracks = info.get(source) or {}
            if not tracks:
                continue
            lang = next(iter(tracks))
            formats = tracks[lang]
            for fmt in formats:
                if fmt.get("ext") == "vtt":
                    return fmt["url"]
            if formats:
                return formats[0]["url"]
        raise RuntimeError(f"No subtitles available for {url}")
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestPatreonContentExtractor -v
```

Expected: all 12 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/adapters/content/patreon.py tests/unit/test_content_adapters.py
git commit -m "feat: add subtitle track selection to PatreonContentExtractor"
```

---

## Task 4: Implement `PatreonContentExtractor.extract()`

**Files:**
- Modify: `src/adapters/content/patreon.py`
- Modify: `tests/unit/test_content_adapters.py`

- [ ] **Step 1: Write the failing tests**

Add to `TestPatreonContentExtractor` in `tests/unit/test_content_adapters.py`:

```python
    def _make_ydl_mock(self, info: dict):
        """Build a mock YoutubeDL context manager returning the given info dict."""
        mock_ydl = MagicMock()
        mock_ydl.__enter__ = MagicMock(return_value=mock_ydl)
        mock_ydl.__exit__ = MagicMock(return_value=False)
        mock_ydl.extract_info.return_value = info
        return mock_ydl

    def _make_urlopen_mock(self, content: str):
        """Build a mock urlopen context manager returning the given VTT string."""
        mock_response = MagicMock()
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)
        mock_response.read.return_value = content.encode("utf-8")
        return mock_response

    def test_extract_returns_parsed_transcript(self):
        info = {
            "subtitles": {"en": [{"ext": "vtt", "url": "https://sub.vtt"}]},
            "automatic_captions": {},
        }
        vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nHello world.\n"
        mock_ydl = self._make_ydl_mock(info)
        mock_response = self._make_urlopen_mock(vtt)

        with patch("src.adapters.content.patreon.yt_dlp.YoutubeDL", return_value=mock_ydl), \
             patch("src.adapters.content.patreon.urllib.request.urlopen", return_value=mock_response):
            extractor = PatreonContentExtractor("brave")
            result = extractor.extract("https://www.patreon.com/posts/123")

        assert "Hello world." in result
        assert "00:00:01.000 --> 00:00:04.000" in result

    def test_extract_raises_on_ydl_failure(self):
        mock_ydl = MagicMock()
        mock_ydl.__enter__ = MagicMock(return_value=mock_ydl)
        mock_ydl.__exit__ = MagicMock(return_value=False)
        mock_ydl.extract_info.side_effect = Exception("auth failed")

        with patch("src.adapters.content.patreon.yt_dlp.YoutubeDL", return_value=mock_ydl):
            extractor = PatreonContentExtractor("brave")
            with pytest.raises(RuntimeError, match="Failed to extract Patreon info"):
                extractor.extract("https://www.patreon.com/posts/123")

    def test_extract_raises_on_fetch_failure(self):
        info = {
            "subtitles": {"en": [{"ext": "vtt", "url": "https://sub.vtt"}]},
            "automatic_captions": {},
        }
        mock_ydl = self._make_ydl_mock(info)

        with patch("src.adapters.content.patreon.yt_dlp.YoutubeDL", return_value=mock_ydl), \
             patch("src.adapters.content.patreon.urllib.request.urlopen",
                   side_effect=Exception("network error")):
            extractor = PatreonContentExtractor("brave")
            with pytest.raises(RuntimeError, match="Failed to fetch subtitle"):
                extractor.extract("https://www.patreon.com/posts/123")
```

Make sure `from unittest.mock import patch, MagicMock` is already imported (it is, from the YouTube tests).

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestPatreonContentExtractor::test_extract_returns_parsed_transcript -v
```

Expected: `NotImplementedError` from `extract()`.

- [ ] **Step 3: Implement `extract()`, `_fetch_info()`, and `_fetch_vtt()` in `patreon.py`**

Replace `def extract(self, url: str) -> str: raise NotImplementedError` and add the two helper methods:

```python
    def extract(self, url: str) -> str:
        info = self._fetch_info(url)
        subtitle_url = self._pick_subtitle_url(info, url)
        vtt_content = self._fetch_vtt(subtitle_url)
        return self._parse_vtt(vtt_content)

    def _fetch_info(self, url: str) -> dict:
        opts = {
            "cookiesfrombrowser": (self._browser,),
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)
        except Exception as exc:
            raise RuntimeError(f"Failed to extract Patreon info: {exc}") from exc

    @staticmethod
    def _fetch_vtt(subtitle_url: str) -> str:
        try:
            with urllib.request.urlopen(subtitle_url) as response:
                return response.read().decode("utf-8")
        except Exception as exc:
            raise RuntimeError(f"Failed to fetch subtitle: {exc}") from exc
```

- [ ] **Step 4: Run all PatreonContentExtractor tests**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestPatreonContentExtractor -v
```

Expected: all 15 tests PASS.

- [ ] **Step 5: Run the full unit test suite to check for regressions**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all PASS.

- [ ] **Step 6: Commit**

```bash
git add src/adapters/content/patreon.py tests/unit/test_content_adapters.py
git commit -m "feat: implement PatreonContentExtractor.extract()"
```

---

## Task 5: Update `CompositeContentExtractor`

**Files:**
- Modify: `src/adapters/content/composite.py`
- Modify: `tests/unit/test_content_adapters.py`

- [ ] **Step 1: Write the failing tests**

Add a new class `TestCompositeContentExtractorWithPatreon` to `tests/unit/test_content_adapters.py`:

```python
class TestCompositeContentExtractorWithPatreon:
    def test_routes_patreon_com_to_patreon_extractor(self):
        youtube_ext = MagicMock()
        web_ext = MagicMock()
        patreon_ext = MagicMock()
        patreon_ext.extract.return_value = "Patreon transcript"

        extractor = CompositeContentExtractor(
            youtube_extractor=youtube_ext,
            web_extractor=web_ext,
            patreon_extractor=patreon_ext,
        )
        result = extractor.extract("https://www.patreon.com/posts/123")

        patreon_ext.extract.assert_called_once_with("https://www.patreon.com/posts/123")
        youtube_ext.extract.assert_not_called()
        web_ext.extract.assert_not_called()
        assert result == "Patreon transcript"

    def test_routes_bare_patreon_com_to_patreon_extractor(self):
        youtube_ext = MagicMock()
        web_ext = MagicMock()
        patreon_ext = MagicMock()
        patreon_ext.extract.return_value = "Patreon transcript"

        extractor = CompositeContentExtractor(
            youtube_extractor=youtube_ext,
            web_extractor=web_ext,
            patreon_extractor=patreon_ext,
        )
        extractor.extract("https://patreon.com/posts/123")
        patreon_ext.extract.assert_called_once()

    def test_falls_back_to_web_when_patreon_extractor_absent(self):
        youtube_ext = MagicMock()
        web_ext = MagicMock()
        web_ext.extract.return_value = "Web content"

        extractor = CompositeContentExtractor(
            youtube_extractor=youtube_ext,
            web_extractor=web_ext,
        )
        result = extractor.extract("https://www.patreon.com/posts/123")

        web_ext.extract.assert_called_once_with("https://www.patreon.com/posts/123")
        assert result == "Web content"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/test_content_adapters.py::TestCompositeContentExtractorWithPatreon -v
```

Expected: `TypeError` — `CompositeContentExtractor.__init__` does not accept `patreon_extractor`.

- [ ] **Step 3: Update `composite.py`**

Replace the full content of `src/adapters/content/composite.py`:

```python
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
```

- [ ] **Step 4: Run all content adapter tests**

```bash
uv run pytest tests/unit/test_content_adapters.py -v
```

Expected: all tests PASS (existing `TestCompositeContentExtractor` tests still pass since `patreon_extractor` is optional).

- [ ] **Step 5: Commit**

```bash
git add src/adapters/content/composite.py tests/unit/test_content_adapters.py
git commit -m "feat: route patreon.com URLs to PatreonContentExtractor in composite"
```

---

## Task 6: Add `patreon_cookies_browser` config and wire up `main.py`

**Files:**
- Modify: `src/domain/model/config.py`
- Modify: `src/api/main.py`
- Modify: `tests/unit/domain/model/test_config.py`

- [ ] **Step 1: Write the failing config test**

Open `tests/unit/domain/model/test_config.py` and add:

```python
def test_patreon_cookies_browser_defaults_to_none(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.delenv("APP_PATREON_COOKIES_BROWSER", raising=False)
    config = AppConfig(_env_file=None)
    assert config.patreon_cookies_browser is None


def test_patreon_cookies_browser_reads_from_env(monkeypatch):
    monkeypatch.setenv("APP_MODEL", "llama3")
    monkeypatch.setenv("APP_JOPLIN_TOKEN", "secret-token")
    monkeypatch.setenv("APP_PATREON_COOKIES_BROWSER", "brave")
    config = AppConfig(_env_file=None)
    assert config.patreon_cookies_browser == "brave"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/unit/domain/model/test_config.py -v
```

Expected: `ValidationError` or `AttributeError` — `patreon_cookies_browser` field not defined.

- [ ] **Step 3: Add the field to `AppConfig`**

In `src/domain/model/config.py`, add `patreon_cookies_browser`:

```python
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    model: str
    joplin_port: int = 41184
    joplin_token: str
    preserve_language: bool = False
    workers: int = Field(default=1, ge=1)
    patreon_cookies_browser: str | None = None
```

- [ ] **Step 4: Run config tests**

```bash
uv run pytest tests/unit/domain/model/test_config.py -v
```

Expected: PASS.

- [ ] **Step 5: Update `wire_production_container` in `main.py`**

In `src/api/main.py`, add the import and update the wiring:

```python
from src.adapters.content.patreon import PatreonContentExtractor
```

Replace the `content_extractor` override block in `wire_production_container`:

```python
    patreon_extractor = (
        PatreonContentExtractor(config.patreon_cookies_browser)
        if config.patreon_cookies_browser
        else None
    )
    container.content_extractor.override(
        providers.Singleton(
            CompositeContentExtractor,
            youtube_extractor=YoutubeContentExtractor(),
            web_extractor=WebContentExtractor(),
            patreon_extractor=patreon_extractor,
        )
    )
```

- [ ] **Step 6: Run the full test suite**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all PASS.

- [ ] **Step 7: Commit**

```bash
git add src/domain/model/config.py src/api/main.py tests/unit/domain/model/test_config.py
git commit -m "feat: add patreon_cookies_browser config and wire PatreonContentExtractor"
```

---

## Task 7: Add integration test

**Files:**
- Modify: `tests/integration/conftest.py`
- Create: `tests/integration/test_patreon_extractor.py`
- Modify: `pyproject.toml` (pytest markers)

- [ ] **Step 1: Register the `patreon_integration` marker in `pyproject.toml`**

In `pyproject.toml`, update the `markers` list:

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
markers = [
    "integration: requires real external services (like Joplin)",
    "patreon_integration: requires Patreon auth and PATREON_TEST_URL",
]
```

- [ ] **Step 2: Update `tests/integration/conftest.py` to skip Patreon tests**

Add the `patreon_integration` marker and its skip guard to the existing conftest:

```python
# tests/integration/conftest.py
import os
import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: requires real external services (like Joplin)"
    )
    config.addinivalue_line(
        "markers", "patreon_integration: requires Patreon auth and PATREON_TEST_URL"
    )


def pytest_collection_modifyitems(config, items):
    if os.environ.get("JOPLIN_INTEGRATION") != "1":
        skip_integration = pytest.mark.skip(reason="Set JOPLIN_INTEGRATION=1 to run")
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(skip_integration)

    if os.environ.get("PATREON_INTEGRATION") != "1":
        skip_patreon = pytest.mark.skip(reason="Set PATREON_INTEGRATION=1 to run")
        for item in items:
            if "patreon_integration" in item.keywords:
                item.add_marker(skip_patreon)
```

- [ ] **Step 3: Create `tests/integration/test_patreon_extractor.py`**

```python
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
```

- [ ] **Step 4: Verify the test is skipped without the flag**

```bash
uv run pytest tests/integration/test_patreon_extractor.py -v
```

Expected: `SKIPPED` with message `Set PATREON_INTEGRATION=1 to run`.

- [ ] **Step 5: Commit**

```bash
git add tests/integration/conftest.py tests/integration/test_patreon_extractor.py pyproject.toml
git commit -m "test: add Patreon integration test with PATREON_INTEGRATION guard"
```

---

## Task 8: Update `.env.example` and `README.md`

**Files:**
- Modify: `.env.example`
- Modify: `README.md`

- [ ] **Step 1: Add the new variable to `.env.example`**

In `.env.example`, add the `APP_PATREON_COOKIES_BROWSER` entry:

```
APP_MODEL=llama3
APP_JOPLIN_PORT=41184
APP_JOPLIN_TOKEN=your_token_here
# APP_PATREON_COOKIES_BROWSER=brave
```

- [ ] **Step 2: Add `APP_PATREON_COOKIES_BROWSER` to the Configuration table in `README.md`**

In the Configuration table, add a new row after `APP_WORKERS`:

```markdown
| `APP_PATREON_COOKIES_BROWSER` | — | Browser for Patreon cookie auth (e.g. `brave`, `firefox`, `chrome`). Patreon extraction is disabled when unset. |
```

- [ ] **Step 3: Add a Patreon section to `README.md`**

Add a new `## Patreon videos` section after the existing YouTube-related content (before `## Prerequisites`):

```markdown
## Patreon videos

Patreon videos with captions are supported via [yt-dlp](https://github.com/yt-dlp/yt-dlp). Authentication uses your browser's live cookie store — no manual export needed.

### Setup

1. Log in to Patreon in your browser.
2. Set `APP_PATREON_COOKIES_BROWSER` in `.env` to your browser name:

```
APP_PATREON_COOKIES_BROWSER=brave
```

Supported values match yt-dlp's `--cookies-from-browser` argument: `brave`, `firefox`, `chrome`, `chromium`, `edge`, `safari`.

3. Use the `youtube_summary` fabric pattern — it works with timestamped transcripts from both YouTube and Patreon:

```bash
uv run joplin-note-creator process
```

### Caveats

- The video must have captions (manually uploaded or auto-generated). Videos without captions will fail with `No subtitles available`.
- yt-dlp reads cookies from the browser profile on disk. The browser does not need to be running, but you must be logged in to Patreon in that browser.
```

- [ ] **Step 4: Run the full test suite one final time**

```bash
uv run pytest tests/unit/ tests/functional/ tests/api/ -v
```

Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add .env.example README.md
git commit -m "docs: document Patreon content extraction and APP_PATREON_COOKIES_BROWSER config"
```

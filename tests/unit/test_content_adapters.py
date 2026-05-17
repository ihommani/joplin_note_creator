import pytest
from unittest.mock import patch, MagicMock

from src.adapters.content.youtube import YoutubeContentExtractor
from src.adapters.content.web import WebContentExtractor
from src.adapters.content.composite import CompositeContentExtractor
from src.adapters.content.patreon import PatreonContentExtractor


class TestYoutubeContentExtractor:
    def _make_mock_snippet(self, text):
        snippet = MagicMock()
        snippet.text = text
        return snippet

    def _make_mock_api(self, snippets):
        """Build a mock YouTubeTranscriptApi instance that returns snippets via list()."""
        mock_transcript = MagicMock()
        mock_transcript.fetch.return_value = snippets
        mock_transcript_list = MagicMock()
        mock_transcript_list.__iter__ = MagicMock(return_value=iter([mock_transcript]))
        mock_api_instance = MagicMock()
        mock_api_instance.list.return_value = mock_transcript_list
        return mock_api_instance

    def test_extracts_transcript_from_youtube_url(self):
        snippets = [self._make_mock_snippet("Hello"), self._make_mock_snippet("world")]
        mock_api_instance = self._make_mock_api(snippets)
        with patch("src.adapters.content.youtube.YouTubeTranscriptApi",
                   return_value=mock_api_instance):
            extractor = YoutubeContentExtractor()
            result = extractor.extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert result == "Hello world"

    def test_extracts_video_id_from_short_url(self):
        snippets = [self._make_mock_snippet("Short")]
        mock_api_instance = self._make_mock_api(snippets)
        with patch("src.adapters.content.youtube.YouTubeTranscriptApi",
                   return_value=mock_api_instance):
            extractor = YoutubeContentExtractor()
            extractor.extract("https://youtu.be/dQw4w9WgXcQ")
        mock_api_instance.list.assert_called_once_with("dQw4w9WgXcQ")

    def test_raises_on_unavailable_transcript(self):
        from youtube_transcript_api import CouldNotRetrieveTranscript
        mock_api_instance = MagicMock()
        mock_api_instance.list.side_effect = CouldNotRetrieveTranscript("dQw4w9WgXcQ")
        with patch("src.adapters.content.youtube.YouTubeTranscriptApi",
                   return_value=mock_api_instance):
            extractor = YoutubeContentExtractor()
            with pytest.raises(RuntimeError, match="Transcript unavailable"):
                extractor.extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    def test_raises_on_unrecognized_youtube_url(self):
        extractor = YoutubeContentExtractor()
        with pytest.raises(ValueError, match="Cannot extract video ID"):
            extractor.extract("https://youtube.com/notavideo")

    def test_removes_sliding_window_overlap_between_snippets(self):
        """Auto-captions use a sliding window: each snippet shares words with the next."""
        snippets = [
            self._make_mock_snippet("Hello and welcome"),
            self._make_mock_snippet("and welcome to this"),
            self._make_mock_snippet("to this channel"),
        ]
        mock_api_instance = self._make_mock_api(snippets)
        with patch("src.adapters.content.youtube.YouTubeTranscriptApi",
                   return_value=mock_api_instance):
            result = YoutubeContentExtractor().extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert result == "Hello and welcome to this channel"

    def test_removes_fully_duplicate_snippet(self):
        snippets = [
            self._make_mock_snippet("Hello world"),
            self._make_mock_snippet("Hello world"),
        ]
        mock_api_instance = self._make_mock_api(snippets)
        with patch("src.adapters.content.youtube.YouTubeTranscriptApi",
                   return_value=mock_api_instance):
            result = YoutubeContentExtractor().extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert result == "Hello world"

    def test_preserves_non_overlapping_snippets(self):
        snippets = [
            self._make_mock_snippet("Hello"),
            self._make_mock_snippet("world"),
        ]
        mock_api_instance = self._make_mock_api(snippets)
        with patch("src.adapters.content.youtube.YouTubeTranscriptApi",
                   return_value=mock_api_instance):
            result = YoutubeContentExtractor().extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert result == "Hello world"


class TestWebContentExtractor:
    def test_extracts_text_from_web_page(self):
        with patch("src.adapters.content.web.trafilatura.fetch_url",
                   return_value="<html>content</html>"), \
             patch("src.adapters.content.web.trafilatura.extract",
                   return_value="Extracted article text"):
            extractor = WebContentExtractor()
            result = extractor.extract("https://example.com/article")
        assert result == "Extracted article text"

    def test_raises_when_fetch_returns_none(self):
        with patch("src.adapters.content.web.trafilatura.fetch_url", return_value=None):
            extractor = WebContentExtractor()
            with pytest.raises(RuntimeError, match="Failed to fetch"):
                extractor.extract("https://example.com/article")

    def test_raises_when_extract_returns_none(self):
        with patch("src.adapters.content.web.trafilatura.fetch_url",
                   return_value="<html></html>"), \
             patch("src.adapters.content.web.trafilatura.extract", return_value=None):
            extractor = WebContentExtractor()
            with pytest.raises(RuntimeError, match="Failed to extract"):
                extractor.extract("https://example.com/article")


class TestCompositeContentExtractor:
    def test_routes_youtube_url_to_youtube_extractor(self):
        youtube_ext = MagicMock()
        youtube_ext.extract.return_value = "YouTube transcript"
        web_ext = MagicMock()

        extractor = CompositeContentExtractor(
            youtube_extractor=youtube_ext, web_extractor=web_ext
        )
        result = extractor.extract("https://www.youtube.com/watch?v=abc")

        youtube_ext.extract.assert_called_once_with("https://www.youtube.com/watch?v=abc")
        web_ext.extract.assert_not_called()
        assert result == "YouTube transcript"

    def test_routes_youtu_be_url_to_youtube_extractor(self):
        youtube_ext = MagicMock()
        youtube_ext.extract.return_value = "YouTube transcript"
        web_ext = MagicMock()

        extractor = CompositeContentExtractor(
            youtube_extractor=youtube_ext, web_extractor=web_ext
        )
        extractor.extract("https://youtu.be/abc")
        youtube_ext.extract.assert_called_once()
        web_ext.extract.assert_not_called()

    def test_routes_non_youtube_url_to_web_extractor(self):
        youtube_ext = MagicMock()
        web_ext = MagicMock()
        web_ext.extract.return_value = "Article text"

        extractor = CompositeContentExtractor(
            youtube_extractor=youtube_ext, web_extractor=web_ext
        )
        result = extractor.extract("https://example.com/article")

        web_ext.extract.assert_called_once_with("https://example.com/article")
        youtube_ext.extract.assert_not_called()
        assert result == "Article text"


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

    def _make_ydl_mock(self, info: dict):
        mock_ydl = MagicMock()
        mock_ydl.__enter__ = MagicMock(return_value=mock_ydl)
        mock_ydl.__exit__ = MagicMock(return_value=False)
        mock_ydl.extract_info.return_value = info
        return mock_ydl

    def _make_urlopen_mock(self, content: str):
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

    def test_detect_flatpak_profile_returns_none_for_unknown_browser(self):
        result = PatreonContentExtractor._detect_flatpak_profile("safari")
        assert result is None

    def test_detect_flatpak_profile_returns_none_when_path_missing(self):
        with patch("src.adapters.content.patreon._FLATPAK_PROFILES",
                   {"brave": MagicMock(exists=MagicMock(return_value=False))}):
            result = PatreonContentExtractor._detect_flatpak_profile("brave")
        assert result is None

    def test_detect_flatpak_profile_returns_path_string_when_exists(self):
        fake_path = MagicMock()
        fake_path.exists.return_value = True
        fake_path.__str__ = MagicMock(return_value="/home/user/.var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser")
        with patch("src.adapters.content.patreon._FLATPAK_PROFILES", {"brave": fake_path}):
            result = PatreonContentExtractor._detect_flatpak_profile("brave")
        assert result == "/home/user/.var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser"

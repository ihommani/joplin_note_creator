import re
import urllib.request
from pathlib import Path

import yt_dlp

from src.ports.content_extractor import ContentExtractor

# Flatpak installs browsers under ~/.var/app/<app-id>/config instead of ~/.config
_FLATPAK_PROFILES: dict[str, Path] = {
    "brave": Path.home() / ".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser",
    "chrome": Path.home() / ".var/app/com.google.Chrome/config/google-chrome",
    "chromium": Path.home() / ".var/app/org.chromium.Chromium/config/chromium",
}


class PatreonContentExtractor(ContentExtractor):
    def __init__(self, browser: str) -> None:
        self._browser = browser

    def extract(self, url: str) -> str:
        info = self._fetch_info(url)
        subtitle_url = self._pick_subtitle_url(info, url)
        vtt_content = self._fetch_vtt(subtitle_url)
        return self._parse_vtt(vtt_content)

    def _fetch_info(self, url: str) -> dict:
        profile = self._detect_flatpak_profile(self._browser)
        cookies = (self._browser, profile) if profile else (self._browser,)
        opts = {
            "cookiesfrombrowser": cookies,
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
    def _detect_flatpak_profile(browser: str) -> str | None:
        path = _FLATPAK_PROFILES.get(browser)
        return str(path) if path and path.exists() else None

    @staticmethod
    def _fetch_vtt(subtitle_url: str) -> str:
        try:
            with urllib.request.urlopen(subtitle_url) as response:
                return response.read().decode("utf-8")
        except Exception as exc:
            raise RuntimeError(f"Failed to fetch subtitle: {exc}") from exc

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

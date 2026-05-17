import os
import re
import tempfile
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
        vtt_content = self._download_subtitle(url)
        return self._parse_vtt(vtt_content)

    def _download_subtitle(self, url: str) -> str:
        profile = self._detect_flatpak_profile(self._browser)
        cookies = (self._browser, profile) if profile else (self._browser,)
        with tempfile.TemporaryDirectory() as tmpdir:
            opts = {
                "cookiesfrombrowser": cookies,
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitlesformat": "vtt",
                "outtmpl": os.path.join(tmpdir, "sub"),
            }
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([url])
            except Exception as exc:
                raise RuntimeError(f"Failed to extract Patreon info: {exc}") from exc
            vtt_files = list(Path(tmpdir).glob("*.vtt"))
            if not vtt_files:
                raise RuntimeError(f"No subtitles available for {url}")
            return vtt_files[0].read_text(encoding="utf-8")

    @staticmethod
    def _detect_flatpak_profile(browser: str) -> str | None:
        path = _FLATPAK_PROFILES.get(browser)
        return str(path) if path and path.exists() else None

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

import re

from src.ports.content_extractor import ContentExtractor


class PatreonContentExtractor(ContentExtractor):
    def __init__(self, browser: str) -> None:
        self._browser = browser

    def extract(self, url: str) -> str:
        raise NotImplementedError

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

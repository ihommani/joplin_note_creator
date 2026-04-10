from urllib.parse import urlparse, parse_qs

from youtube_transcript_api import YouTubeTranscriptApi, CouldNotRetrieveTranscript

from src.ports.content_extractor import ContentExtractor


class YoutubeContentExtractor(ContentExtractor):
    def extract(self, url: str) -> str:
        video_id = self._extract_video_id(url)
        try:
            api = YouTubeTranscriptApi()
            transcript_list = api.list(video_id)
            transcript = next(iter(transcript_list)).fetch()
        except CouldNotRetrieveTranscript as exc:
            raise RuntimeError(f"Transcript unavailable for {video_id}: {exc}") from exc
        return self._join_without_overlaps(transcript)

    @staticmethod
    def _join_without_overlaps(snippets) -> str:
        """Join transcript snippets, removing overlapping words from the sliding window."""
        if not snippets:
            return ""
        result_words = snippets[0].text.split()
        for snippet in snippets[1:]:
            next_words = snippet.text.split()
            overlap = 0
            for n in range(min(len(result_words), len(next_words)), 0, -1):
                if result_words[-n:] == next_words[:n]:
                    overlap = n
                    break
            result_words.extend(next_words[overlap:])
        return " ".join(result_words)

    def _extract_video_id(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.netloc in ("youtu.be",):
            return parsed.path.lstrip("/")
        if parsed.netloc in ("www.youtube.com", "youtube.com"):
            qs = parse_qs(parsed.query)
            if "v" in qs:
                return qs["v"][0]
        raise ValueError(f"Cannot extract video ID from URL: {url}")

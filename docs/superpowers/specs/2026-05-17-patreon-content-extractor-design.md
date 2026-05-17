# Patreon Content Extractor — Design Spec

**Date:** 2026-05-17

## Goal

Extract transcripts from Patreon videos (assumed to have captions) and feed them into the existing fabric processing pipeline, with authentication handled via browser cookies read live by yt-dlp.

## Architecture

A new `PatreonContentExtractor` is added alongside the existing `YoutubeContentExtractor` and `WebContentExtractor`. `CompositeContentExtractor` gains an optional `patreon_extractor` parameter — when present, `patreon.com` URLs route to it; when absent, they fall through to the web extractor. No changes to domain, ports, or services.

## Components

### `src/adapters/content/patreon.py` (new)

One class: `PatreonContentExtractor(ContentExtractor)`.

- Constructor takes `browser: str` (e.g. `"firefox"`, `"chrome"`).
- Calls `yt_dlp.YoutubeDL(opts).extract_info(url, download=False)` — no files written to disk.
- Picks a subtitle track: prefers `info["subtitles"]` (manually uploaded) over `info["automatic_captions"]` (auto-generated). Picks the first available language if multiple are present.
- Fetches the VTT subtitle content via HTTP.
- Calls `_parse_vtt()` to produce a plain-text transcript.
- Raises `RuntimeError` on: no subtitles found, auth failure, or network error fetching the subtitle URL.

yt-dlp options used:
```python
{
    "cookiesfrombrowser": (browser,),
    "quiet": True,
    "no_warnings": True,
    "skip_download": True,
}
```

### `_parse_vtt(content: str) -> str` (private static method)

Converts VTT content to timestamped plain text, preserving cue timing for use by fabric patterns such as `youtube_summary`:

1. Strip the `WEBVTT` header line.
2. Keep timestamp cue lines as-is (raw VTT format: `HH:MM:SS.mmm --> HH:MM:SS.mmm ...`).
3. Strip HTML/VTT inline markup tags (`<[^>]+>`) from text lines only.
4. Strip empty lines.
5. Remove consecutive duplicate text lines (some VTT tracks repeat cues across overlapping time windows).
6. Join remaining lines (timestamps and text interleaved) with newlines.

### `src/adapters/content/composite.py` (updated)

Add optional `patreon_extractor: ContentExtractor | None = None` parameter to `__init__`. Add `patreon.com` and `www.patreon.com` to routing — when `patreon_extractor` is set, route matching URLs to it.

### `src/domain/model/config.py` (updated)

Add:
```python
patreon_cookies_browser: str | None = None
```

Optional field (env var `APP_PATREON_COOKIES_BROWSER`). When unset, Patreon URLs fall through to the web extractor without error.

### `src/api/main.py` (updated)

In `wire_production_container`, conditionally instantiate and wire `PatreonContentExtractor`:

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

### `pyproject.toml` (updated)

Add `yt-dlp` as a Python dependency.

### `README.md` (updated)

- Add `APP_PATREON_COOKIES_BROWSER` to the Configuration table.
- Add a short **Patreon** section under a new "Supported content sources" section (or alongside the existing content-extraction documentation) explaining: Patreon videos with captions are supported when `APP_PATREON_COOKIES_BROWSER` is set, authentication is handled via live browser cookies, and the valid values match yt-dlp's `--cookies-from-browser` argument (e.g. `firefox`, `chrome`, `chromium`, `edge`, `brave`).

## Error Handling

| Situation | Behaviour |
|---|---|
| No subtitles on the video | `RuntimeError("No subtitles available for <url>")` |
| yt-dlp auth failure (expired cookie, browser not found) | Wrap yt-dlp exception: `RuntimeError(f"Failed to extract Patreon transcript: {exc}")` |
| Network failure fetching subtitle URL | Same — wrap and re-raise as `RuntimeError` |

This matches the pattern in `YoutubeContentExtractor` (`RuntimeError(f"Transcript unavailable for {video_id}: {exc}")`).

## Testing

| Test type | What is tested |
|---|---|
| Unit — `_parse_vtt` | Plain text, HTML tag stripping, timestamp lines preserved, consecutive duplicate cues removed |
| Unit — subtitle selection | Manual subtitles preferred over auto-captions; missing subtitles raise `RuntimeError` |
| Integration | Real Patreon URL + real browser cookies, guarded by `PATREON_INTEGRATION=1` env flag (mirrors `JOPLIN_INTEGRATION=1` pattern) |

## Configuration

| Variable | Default | Description |
|---|---|---|
| `APP_PATREON_COOKIES_BROWSER` | `None` | Browser name for yt-dlp cookie extraction (e.g. `firefox`, `chrome`, `brave`). Patreon extraction disabled when unset. |

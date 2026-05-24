import sys
import yt_dlp

def fetch_channel_videos(channel_url: str, output_file: str) -> None:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(channel_url, download=False)

    entries = info.get("entries", [])
    lines = []
    for entry in entries:
        title = entry.get("title", "Unknown")
        video_id = entry.get("id")
        url = f"https://www.youtube.com/watch?v={video_id}"
        lines.append(f"{title}\n{url}\n")

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Written {len(entries)} videos to {output_file}")


if __name__ == "__main__":
    channel = sys.argv[1] if len(sys.argv) > 1 else "https://www.youtube.com/@PasseScience/videos"
    out = sys.argv[2] if len(sys.argv) > 2 else "PasseScience_videos.txt"
    fetch_channel_videos(channel, out)

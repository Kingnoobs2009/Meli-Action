"""Build yt-dlp options for a public, authorized video or playlist."""
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from checked_download import download, run


def command(opts):
    link = opts["video_url"].strip()
    parsed = urlsplit(link)
    if parsed.scheme != "https" or parsed.netloc.lower() not in {"youtube.com", "m.youtube.com", "www.youtube.com", "youtu.be"}:
        raise ValueError("Enter a public HTTPS YouTube URL")
    args = ["yt-dlp", "--ignore-config", "--restrict-filenames", "--retries", "3",
            "--fragment-retries", "3", "-o", "release_files/%(title).90s_%(id)s.%(ext)s"]
    quality = (str(opts.get("desired_quality") or opts.get("video_quality") or "720").strip() or "720").split()[0]
    if opts.get("output_format", "").startswith("mp3"):
        rate = str(opts.get("audio_quality") or quality).removesuffix("kbps")
        if rate not in {"64", "128", "192", "320"}:
            rate = "192"
        args += ["-x", "--audio-format", "mp3", "--audio-quality", rate + "K"]
    else:
        if opts.get("output_format") == "best (auto)":
            quality = "best"
        quality = quality.removesuffix("p")
        if quality not in {"best", "144", "360", "480", "720", "1080", "2160"}:
            raise ValueError("Unsupported video quality")
        cap = "" if quality == "best" else f"[height<={quality}]"
        args += ["-f", f"bv*{cap}+ba/b{cap}/bv{cap}"]
        codec = {"h264 (MP4 compatible)": "avc", "vp9": "vp9", "av1": "av01"}.get(opts.get("video_codec"))
        if codec:
            args += ["-S", "vcodec:" + codec]
        container = "mkv" if codec in {"vp9", "av01"} else "mp4"
        args += ["--merge-output-format", container, "--remux-video", container]
    fragments = str(opts.get("concurrent_fragments", "4"))
    if fragments not in {"1", "4", "8", "16"}:
        raise ValueError("Invalid number of parallel fragments")
    args += ["--concurrent-fragments", fragments]
    items = opts.get("playlist_items", "").strip()
    if not items:
        args.append("--no-playlist")
    elif items == "all":
        args.append("--yes-playlist")
    elif re.fullmatch(r"[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*", items):
        args += ["--yes-playlist", "--playlist-items", items]
    else:
        raise ValueError("Invalid playlist items")
    start, end = opts.get("trim_start"), opts.get("trim_end")
    if start or end:
        for value in (start, end):
            if value and not re.fullmatch(r"[0-9]+(?::[0-9]{1,2}){0,2}(?:\.[0-9]+)?", value):
                raise ValueError("Invalid timestamp")
        args += ["--download-sections", f"*{start or '0'}-{end or 'inf'}", "--force-keyframes-at-cuts"]
    if opts.get("download_subtitles"):
        args += ["--write-subs", "--write-auto-subs", "--sub-langs=" + (opts.get("subtitle_langs") or "en")]
    for key, flag in [("embed_metadata", "--embed-metadata"), ("embed_chapters", "--embed-chapters"),
                      ("write_description", "--write-description")]:
        if opts.get(key):
            args.append(flag)
    if opts.get("sponsorblock"):
        args += ["--sponsorblock-remove", "sponsor,intro,outro,selfpromo,interaction"]
    return args + ["--", link]


def split_files(opts):
    size = int(opts.get("max_part_mb", 90))
    if not 0 <= size <= 1900:
        raise ValueError("Choose a part size between 0 and 1900 MiB")
    if opts.get("upload_method", "").startswith("repository"):
        size = min(size or 90, 90)
    files = [p for p in Path("release_files").iterdir() if p.is_file() and p.stat().st_size]
    if not files:
        raise RuntimeError("No playable output")
    for path in files:
        if size and path.stat().st_size > size * 1024 * 1024:
            subprocess.run(["zip", "-0", "-j", "-s", f"{size}m", str(path) + ".zip", str(path)], check=True)
            path.unlink()


def main():
    options = json.loads(os.environ["OPTIONS"])
    Path("release_files").mkdir(exist_ok=True)
    args = command(options)
    download(args, "release_files", audio_only="-x" in args)
    split_files(options)


if __name__ == "__main__":
    run(main)

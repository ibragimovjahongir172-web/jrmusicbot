"""yt-dlp orqali MP3 / MP4 yuklab olish (ffmpeg kerak)."""
from __future__ import annotations

import glob
import os
import re

from yt_dlp import YoutubeDL

import config
from services.deezer import Track

BAD_WORDS = re.compile(r"remix|live|cover|karaoke|slowed|sped|nightcore|8d|instrumental", re.I)


def _base_opts(out_dir: str) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "retries": 3,
        "socket_timeout": 20,
        "outtmpl": os.path.join(out_dir, "%(id)s.%(ext)s"),
    }
    if config.YT_COOKIES:
        opts["cookiefile"] = config.YT_COOKIES
    return opts


def _pick_url(track: Track, suffix: str) -> str:
    query = f"ytsearch8:{track.artist} - {track.title} {suffix}".strip()
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
    if config.YT_COOKIES:
        opts["cookiefile"] = config.YT_COOKIES
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(query, download=False)
    entries = [e for e in (info or {}).get("entries", []) if e and e.get("id")]
    if not entries:
        raise RuntimeError("Topilmadi")

    def score(e: dict) -> float:
        dur = e.get("duration") or 0
        s = abs(dur - track.duration) if (dur and track.duration) else 60
        title = e.get("title") or ""
        if BAD_WORDS.search(title) and not BAD_WORDS.search(track.title):
            s += 40
        return s

    best = min(entries, key=score)
    return f"https://www.youtube.com/watch?v={best['id']}"


def _find_file(out_dir: str, ext: str) -> str:
    files = glob.glob(os.path.join(out_dir, f"*.{ext}"))
    if not files:
        raise RuntimeError("Fayl yaratilmadi")
    return files[0]


def download_audio(track: Track, out_dir: str) -> str:
    url = _pick_url(track, "audio")
    opts = _base_opts(out_dir)
    opts.update(
        {
            "format": "bestaudio/best",
            "postprocessors": [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
            ],
        }
    )
    with YoutubeDL(opts) as ydl:
        ydl.download([url])
    return _find_file(out_dir, "mp3")


def download_video(track: Track, out_dir: str) -> str:
    url = _pick_url(track, "official video")
    opts = _base_opts(out_dir)
    opts.update(
        {
            "format": "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480][ext=mp4]/b[height<=480]/b",
            "merge_output_format": "mp4",
            "max_filesize": config.MAX_FILE_MB * 1024 * 1024,
        }
    )
    with YoutubeDL(opts) as ydl:
        ydl.download([url])
    return _find_file(out_dir, "mp4")

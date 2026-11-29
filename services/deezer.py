"""Deezer ochiq API (API kalit KERAK EMAS) — qidiruv va metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass

import aiohttp

API = "https://api.deezer.com"
_session: aiohttp.ClientSession | None = None


def session() -> aiohttp.ClientSession:
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
    return _session


async def close() -> None:
    if _session and not _session.closed:
        await _session.close()


@dataclass
class Track:
    id: int
    artist: str
    title: str
    duration: int
    cover: str = ""


def _norm(s: str) -> str:
    return re.sub(r"[^\w]+", " ", s.lower()).strip()


def _to_track(x: dict) -> Track:
    return Track(
        id=int(x["id"]),
        artist=x["artist"]["name"],
        title=x["title"],
        duration=int(x.get("duration", 0)),
        cover=(x.get("album") or {}).get("cover_medium", ""),
    )


async def _get(path: str, **params) -> dict:
    try:
        async with session().get(API + path, params=params) as r:
            return await r.json(content_type=None)
    except Exception:
        return {}


async def get_track(track_id: int) -> Track | None:
    data = await _get(f"/track/{track_id}")
    return _to_track(data) if "id" in data and "artist" in data else None


async def search(query: str) -> tuple[str, list[Track]]:
    """Artist nomi bo'lsa — uning barcha qo'shiqlari, aks holda qo'shiq qidiruvi."""
    nq = _norm(query)
    artists = (await _get("/search/artist", q=query, limit=5)).get("data", [])
    for a in artists:
        if _norm(a["name"]) == nq:
            top = (await _get(f"/artist/{a['id']}/top", limit=100)).get("data", [])
            more = (await _get("/search", q=f'artist:"{a["name"]}"', limit=100)).get("data", [])
            seen, tracks = set(), []
            for x in top + more:
                if _norm((x.get("artist") or {}).get("name", "")) != nq:
                    continue
                key = _norm(x["title"])
                if key in seen:
                    continue
                seen.add(key)
                tracks.append(_to_track(x))
            if tracks:
                return f"🎤 {a['name']} — qo'shiqlari", tracks[:200]

    data = (await _get("/search", q=query, limit=50)).get("data", [])
    return f"🔎 «{query}»", [_to_track(x) for x in data]

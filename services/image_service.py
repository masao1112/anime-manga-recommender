"""Image retrieval, validation, caching, and fallback service for media posters/covers."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from html import escape
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Mapping
import unicodedata

import requests


HERE = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_PATH = HERE / ".cache" / "image_cache.json"

ANILIST_URL = "https://graphql.anilist.co"
JIKAN_BASE_URL = "https://api.jikan.moe/v4"
OPENLIBRARY_COVER_URL = "https://covers.openlibrary.org/b"
TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

INVALID_URL_FRAGMENTS = (
    "questionmark_",
    "qm_50.",
    "apple-touch-icon",
    "noimage",
    "placeholder",
)

POSITIVE_TTL_SECONDS = 30 * 24 * 3600
NEGATIVE_TTL_SECONDS = 24 * 3600


@dataclass(frozen=True)
class ImageResolution:
    """Resolved poster/cover image metadata for a catalog item."""

    url: str
    source: str  # "dataset", "cache", "anilist", "jikan", "openlibrary", "tmdb", "placeholder"
    is_placeholder: bool = False


def normalize_title(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return re.sub(r"[^\w]+", " ", text).strip()


def is_valid_image_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    url = value.strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        return False
    lowered = url.lower()
    return not any(fragment in lowered for fragment in INVALID_URL_FRAGMENTS)


def build_placeholder_data_uri(title: str, media: str = "anime") -> str:
    """Generate a minimalist typographic SVG cover used only when no valid cover exists."""
    clean_title = (title or "Chưa có tên").strip()
    words = clean_title.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= 18:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word[:18]
        if len(lines) == 3:
            break
    if current and len(lines) < 3:
        lines.append(current)
    if not lines:
        lines = ["No Cover"]

    media_label = escape((media or "media").upper())
    text_nodes = "\n".join(
        f'<text x="20" y="{175 + idx * 24}" fill="#D6DCE8" font-family="system-ui, sans-serif" '
        f'font-size="16" font-weight="600">{escape(line)}</text>'
        for idx, line in enumerate(lines)
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 360">'
        "<defs>"
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#1B2232"/>'
        '<stop offset="100%" stop-color="#10141F"/>'
        "</linearGradient>"
        "</defs>"
        '<rect width="240" height="360" fill="url(#bg)"/>'
        '<rect x="14" y="14" width="212" height="332" rx="8" fill="none" stroke="#2D374D" stroke-width="1.5"/>'
        f'<text x="20" y="42" fill="#8B96AE" font-family="system-ui, sans-serif" '
        f'font-size="11" font-weight="600" letter-spacing="1.5">{media_label}</text>'
        f"{text_nodes}"
        '<text x="20" y="328" fill="#647089" font-family="system-ui, sans-serif" font-size="11">'
        "Chưa có ảnh bìa"
        "</text>"
        "</svg>"
    )
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


class _HostRateLimiter:
    """Thread-safe minimum-interval rate limiter and failure circuit breaker per API host."""

    def __init__(self, min_intervals: dict[str, float] | None = None, cooldown_seconds: float = 120.0):
        self._min_intervals = min_intervals or {
            "anilist": 0.7,  # ~85 req/min max (AniList limit is 90/min)
            "jikan": 0.4,    # Jikan limit is ~3 req/sec
            "openlibrary": 0.25,
            "tmdb": 0.1,
        }
        self._cooldown_seconds = cooldown_seconds
        self._lock = threading.Lock()
        self._last_request: dict[str, float] = {}
        self._blocked_until: dict[str, float] = {}
        self._failures: dict[str, int] = {}

    def is_available(self, host: str) -> bool:
        with self._lock:
            return time.monotonic() >= self._blocked_until.get(host, 0.0)

    def acquire(self, host: str) -> bool:
        with self._lock:
            now = time.monotonic()
            if now < self._blocked_until.get(host, 0.0):
                return False
            wait = self._min_intervals.get(host, 0.3) - (now - self._last_request.get(host, 0.0))
            if wait > 0:
                time.sleep(min(wait, 1.5))
            self._last_request[host] = time.monotonic()
            return True

    def record_success(self, host: str) -> None:
        with self._lock:
            self._failures[host] = 0
            self._blocked_until.pop(host, None)

    def record_failure(self, host: str, retry_after: float | None = None) -> None:
        with self._lock:
            count = self._failures.get(host, 0) + 1
            self._failures[host] = count
            if retry_after is not None and retry_after > 0:
                self._blocked_until[host] = time.monotonic() + min(retry_after, 300.0)
            elif count >= 2:
                self._blocked_until[host] = time.monotonic() + self._cooldown_seconds


class ImageService:
    """Resolves accurate cover/poster URLs from dataset fields first, then verified external APIs."""

    def __init__(
        self,
        cache_path: Path | str | None = DEFAULT_CACHE_PATH,
        timeout: tuple[float, float] = (1.5, 3.0),
        session: requests.Session | None = None,
    ):
        self.cache_path = Path(cache_path) if cache_path else None
        self.timeout = timeout
        self._session = session or requests.Session()
        self._session.headers.setdefault("User-Agent", "AnimeMangaRecommender/1.0")
        self._limiter = _HostRateLimiter()
        self._lock = threading.Lock()
        self._cache: dict[str, dict[str, Any]] = self._load_cache()

    def _load_cache(self) -> dict[str, dict[str, Any]]:
        if not self.cache_path or not self.cache_path.is_file():
            return {}
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_cache(self) -> None:
        if not self.cache_path:
            return
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.cache_path)
        except OSError:
            pass

    def _get_cached(self, key: str) -> ImageResolution | None:
        with self._lock:
            entry = self._cache.get(key)
        if not isinstance(entry, dict):
            return None
        expires_at = float(entry.get("expires_at", 0))
        if time.time() > expires_at:
            return None
        url = entry.get("url") or ""
        if url and is_valid_image_url(url):
            return ImageResolution(url=url, source="cache", is_placeholder=False)
        if entry.get("miss"):
            return ImageResolution(url="", source="cache", is_placeholder=True)
        return None

    def _set_cached(self, key: str, url: str | None, source: str) -> None:
        ttl = POSITIVE_TTL_SECONDS if url else NEGATIVE_TTL_SECONDS
        with self._lock:
            self._cache[key] = {
                "url": url or "",
                "source": source,
                "miss": not bool(url),
                "expires_at": time.time() + ttl,
            }
            self._save_cache()

    @staticmethod
    def _extract_year(item: Mapping[str, Any]) -> int | None:
        for field in ("start_year", "year", "release_year", "start_date"):
            val = item.get(field)
            if val is None or (isinstance(val, float) and val != val):
                continue
            match = re.search(r"\b(19\d{2}|20\d{2})\b", str(val))
            if match:
                return int(match.group(1))
        return None

    def resolve_item(self, item: Mapping[str, Any], allow_network: bool = True) -> ImageResolution:
        """Resolve a single item's cover/poster strictly from dataset first, then external APIs."""
        key = str(item.get("key") or f"{item.get('media', 'anime')}:{item.get('item_id', '')}")
        title = str(item.get("title") or "")
        media = str(item.get("media") or "anime").lower()

        dataset_url = item.get("main_picture") or item.get("poster_url") or item.get("cover_url")
        if is_valid_image_url(dataset_url):
            return ImageResolution(url=str(dataset_url).strip(), source="dataset", is_placeholder=False)

        cached = self._get_cached(key)
        if cached is not None:
            if not cached.is_placeholder:
                return cached
            return ImageResolution(
                url=build_placeholder_data_uri(title, media),
                source="placeholder",
                is_placeholder=True,
            )

        if allow_network:
            found = self._fetch_single_external(item)
            if found is not None:
                self._set_cached(key, found.url, found.source)
                return found
            self._set_cached(key, None, "miss")

        return ImageResolution(
            url=build_placeholder_data_uri(title, media),
            source="placeholder",
            is_placeholder=True,
        )

    def resolve_batch(
        self,
        items: list[Mapping[str, Any]],
        allow_network: bool = True,
        max_network_lookups: int = 8,
    ) -> dict[str, ImageResolution]:
        """Resolve a batch of visible items efficiently, batching missing MAL IDs via AniList."""
        results: dict[str, ImageResolution] = {}
        missing: list[Mapping[str, Any]] = []

        for item in items:
            key = str(item.get("key") or f"{item.get('media', 'anime')}:{item.get('item_id', '')}")
            dataset_url = item.get("main_picture") or item.get("poster_url") or item.get("cover_url")
            if is_valid_image_url(dataset_url):
                results[key] = ImageResolution(url=str(dataset_url).strip(), source="dataset", is_placeholder=False)
                continue

            cached = self._get_cached(key)
            if cached is not None:
                if cached.is_placeholder:
                    results[key] = ImageResolution(
                        url=build_placeholder_data_uri(str(item.get("title") or ""), str(item.get("media") or "anime")),
                        source="placeholder",
                        is_placeholder=True,
                    )
                else:
                    results[key] = cached
                continue

            missing.append(item)

        if allow_network and missing:
            to_fetch = missing[:max_network_lookups]
            anilist_hits = self._fetch_anilist_batch(to_fetch)
            for item in to_fetch:
                key = str(item.get("key") or f"{item.get('media', 'anime')}:{item.get('item_id', '')}")
                if key in anilist_hits:
                    hit = anilist_hits[key]
                    self._set_cached(key, hit.url, hit.source)
                    results[key] = hit
                else:
                    fallback = self._fetch_single_fallback(item)
                    if fallback is not None:
                        self._set_cached(key, fallback.url, fallback.source)
                        results[key] = fallback
                    else:
                        self._set_cached(key, None, "miss")
                        results[key] = ImageResolution(
                            url=build_placeholder_data_uri(str(item.get("title") or ""), str(item.get("media") or "anime")),
                            source="placeholder",
                            is_placeholder=True,
                        )

        for item in missing:
            key = str(item.get("key") or f"{item.get('media', 'anime')}:{item.get('item_id', '')}")
            if key not in results:
                results[key] = ImageResolution(
                    url=build_placeholder_data_uri(str(item.get("title") or ""), str(item.get("media") or "anime")),
                    source="placeholder",
                    is_placeholder=True,
                )
        return results

    def _fetch_single_external(self, item: Mapping[str, Any]) -> ImageResolution | None:
        media = str(item.get("media") or "anime").lower()
        if media in ("anime", "manga"):
            batch = self._fetch_anilist_batch([item])
            key = str(item.get("key") or f"{media}:{item.get('item_id', '')}")
            if key in batch:
                return batch[key]
        return self._fetch_single_fallback(item)

    def _fetch_anilist_batch(self, items: list[Mapping[str, Any]]) -> dict[str, ImageResolution]:
        """Batch-query AniList by exact MAL ID and media type to minimize rate-limit usage."""
        mal_items: list[tuple[str, int, str]] = []
        for item in items:
            media = str(item.get("media") or "").lower()
            if media not in ("anime", "manga"):
                continue
            try:
                item_id = int(item.get("item_id"))
            except (TypeError, ValueError):
                continue
            key = str(item.get("key") or f"{media}:{item_id}")
            mal_items.append((key, item_id, media.upper()))

        if not mal_items or not self._limiter.is_available("anilist"):
            return {}
        if not self._limiter.acquire("anilist"):
            return {}

        aliases = [
            f'm{idx}: Media(idMal: {item_id}, type: {media_type}) {{ idMal coverImage {{ extraLarge large }} }}'
            for idx, (_, item_id, media_type) in enumerate(mal_items)
        ]
        query = "query { " + " ".join(aliases) + " }"
        try:
            resp = self._session.post(ANILIST_URL, json={"query": query}, timeout=self.timeout)
            if resp.status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", "60"))
                self._limiter.record_failure("anilist", retry_after=retry_after)
                return {}
            # AniList returns HTTP 404/200 with partial data when some aliases are not found.
            payload = resp.json() if resp.content else {}
            data = payload.get("data") or {}
            if resp.status_code >= 500:
                self._limiter.record_failure("anilist")
                return {}
            self._limiter.record_success("anilist")
        except (requests.RequestException, ValueError):
            self._limiter.record_failure("anilist")
            return {}

        hits: dict[str, ImageResolution] = {}
        for idx, (key, expected_id, _) in enumerate(mal_items):
            node = data.get(f"m{idx}")
            if not isinstance(node, dict):
                continue
            if node.get("idMal") != expected_id:
                continue
            cover = node.get("coverImage") or {}
            url = cover.get("extraLarge") or cover.get("large")
            if is_valid_image_url(url):
                hits[key] = ImageResolution(url=url, source="anilist", is_placeholder=False)
        return hits

    def _fetch_single_fallback(self, item: Mapping[str, Any]) -> ImageResolution | None:
        media = str(item.get("media") or "anime").lower()
        if media in ("anime", "manga"):
            hit = self._fetch_jikan_by_id(item, media)
            if hit is not None:
                return hit
        if media == "book" or item.get("isbn") or item.get("olid"):
            hit = self._fetch_openlibrary(item)
            if hit is not None:
                return hit
        if media in ("movie", "tv") or item.get("tmdb_id"):
            hit = self._fetch_tmdb(item)
            if hit is not None:
                return hit
        return None

    def _fetch_jikan_by_id(self, item: Mapping[str, Any], media: str) -> ImageResolution | None:
        try:
            item_id = int(item.get("item_id"))
        except (TypeError, ValueError):
            return None
        if not self._limiter.acquire("jikan"):
            return None
        url = f"{JIKAN_BASE_URL}/{media}/{item_id}"
        try:
            resp = self._session.get(url, timeout=self.timeout)
            if resp.status_code == 429:
                self._limiter.record_failure("jikan", retry_after=30.0)
                return None
            if resp.status_code == 404:
                self._limiter.record_success("jikan")
                return None
            resp.raise_for_status()
            data = (resp.json() or {}).get("data") or {}
            self._limiter.record_success("jikan")
        except (requests.RequestException, ValueError):
            self._limiter.record_failure("jikan")
            return None

        if data.get("mal_id") != item_id:
            return None
        images = data.get("images") or {}
        jpg = images.get("jpg") or images.get("webp") or {}
        cover_url = jpg.get("large_image_url") or jpg.get("image_url")
        if is_valid_image_url(cover_url):
            return ImageResolution(url=cover_url, source="jikan", is_placeholder=False)
        return None

    def _fetch_openlibrary(self, item: Mapping[str, Any]) -> ImageResolution | None:
        """Verify Open Library cover by exact ISBN or OLID when book identifiers exist."""
        isbn = re.sub(r"[^0-9Xx]", "", str(item.get("isbn") or ""))
        olid = str(item.get("olid") or "").strip()
        if isbn:
            candidate = f"{OPENLIBRARY_COVER_URL}/isbn/{isbn}-L.jpg?default=false"
        elif olid:
            candidate = f"{OPENLIBRARY_COVER_URL}/olid/{olid}-L.jpg?default=false"
        else:
            return None
        if not self._limiter.acquire("openlibrary"):
            return None
        try:
            resp = self._session.head(candidate, timeout=self.timeout, allow_redirects=True)
            self._limiter.record_success("openlibrary")
            if resp.status_code == 200 and is_valid_image_url(candidate):
                return ImageResolution(url=candidate, source="openlibrary", is_placeholder=False)
        except requests.RequestException:
            self._limiter.record_failure("openlibrary")
        return None

    def _fetch_tmdb(self, item: Mapping[str, Any]) -> ImageResolution | None:
        """Fetch TMDB poster only when an explicit TMDB ID or API key + exact title/year match exist."""
        api_key = os.getenv("TMDB_API_KEY", "").strip()
        tmdb_id = item.get("tmdb_id")
        if not api_key or not tmdb_id:
            return None
        media = "tv" if str(item.get("media")).lower() == "tv" else "movie"
        if not self._limiter.acquire("tmdb"):
            return None
        try:
            resp = self._session.get(
                f"{TMDB_API_BASE}/{media}/{tmdb_id}",
                params={"api_key": api_key},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            payload = resp.json() or {}
            self._limiter.record_success("tmdb")
        except (requests.RequestException, ValueError):
            self._limiter.record_failure("tmdb")
            return None

        expected_year = self._extract_year(item)
        release = str(payload.get("release_date") or payload.get("first_air_date") or "")
        if expected_year and release and not release.startswith(str(expected_year)):
            return None
        poster_path = payload.get("poster_path")
        if isinstance(poster_path, str) and poster_path.startswith("/"):
            full = f"{TMDB_IMAGE_BASE}{poster_path}"
            if is_valid_image_url(full):
                return ImageResolution(url=full, source="tmdb", is_placeholder=False)
        return None

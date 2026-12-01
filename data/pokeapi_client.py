"""Cache-first PokeAPI client.

Every response is stored on disk as gzipped JSON, keyed by its API path, so a
rebuild never asks PokeAPI for something it already sent us.
"""

from __future__ import annotations

import gzip
import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_URL = "https://pokeapi.co/api/v2/"
USER_AGENT = "PokeLeague-data/0.1"
LIST_LIMIT = 100_000


class TransientError(Exception):
    """A failure worth retrying: network trouble, rate limiting or a 5xx."""


def http_get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise TransientError(f"HTTP {error.code} for {url}") from error
        raise
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise TransientError(f"{error} for {url}") from error


class PokeApiClient:
    def __init__(
        self,
        cache_dir: str | Path,
        fetch: Callable[[str], dict] = http_get_json,
        *,
        refresh: bool = False,
        attempts: int = 4,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.cache_dir = Path(cache_dir)
        self._fetch = fetch
        self._refresh = refresh
        self._attempts = attempts
        self._sleep = sleep
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, url_or_path: str) -> dict:
        path, query = self._split(url_or_path)
        cache_file = self._cache_file(path, query)
        if not self._refresh and cache_file.exists():
            self._count(hit=True)
            with gzip.open(cache_file, "rt", encoding="utf-8") as f:
                return json.load(f)

        self._count(hit=False)
        url = f"{BASE_URL}{path}/" + (f"?{query}" if query else "")
        data = self._fetch_with_retry(url)
        self._write(cache_file, data)
        return data

    def list_urls(self, resource: str) -> list[str]:
        listing = self.get(f"{resource}?limit={LIST_LIMIT}")
        return [entry["url"] for entry in listing["results"]]

    def fetch_all(self, urls: Iterable[str], workers: int = 8) -> Iterator[dict]:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            yield from pool.map(self.get, urls)

    def _fetch_with_retry(self, url: str) -> dict:
        delay = 1.0
        for attempt in range(1, self._attempts + 1):
            try:
                return self._fetch(url)
            except TransientError:
                if attempt == self._attempts:
                    raise
                self._sleep(delay)
                delay *= 2
        raise AssertionError("unreachable")

    @staticmethod
    def _split(url_or_path: str) -> tuple[str, str]:
        if url_or_path.startswith(("http://", "https://")):
            if not url_or_path.startswith(BASE_URL):
                raise ValueError(f"not a PokeAPI URL: {url_or_path}")
            url_or_path = url_or_path[len(BASE_URL):]
        path, _, query = url_or_path.partition("?")
        return path.strip("/"), query

    def _cache_file(self, path: str, query: str) -> Path:
        name = f"{path}__{query}" if query else path
        return self.cache_dir / f"{name}.json.gz"

    @staticmethod
    def _write(cache_file: Path, data: dict) -> None:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=cache_file.parent, suffix=".tmp")
        with os.fdopen(fd, "wb") as raw, gzip.open(raw, "wt", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, cache_file)

    def _count(self, *, hit: bool) -> None:
        with self._lock:
            if hit:
                self.hits += 1
            else:
                self.misses += 1

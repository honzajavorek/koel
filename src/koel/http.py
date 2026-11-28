import hashlib
import logging
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx2

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36"
)
RETRY_STATUSES = {429, 500, 502, 503, 504}

logger = logging.getLogger(__name__)


class Fetcher:
    """Polite HTTP client: per-host delay, retries with backoff, optional on-disk cache for development."""

    def __init__(self, delays: dict[str, float] | None = None, cache_dir: Path | None = None, retries: int = 3):
        self.client = httpx2.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "cs-CZ,cs;q=0.9"},
            follow_redirects=True,
            timeout=30,
        )
        self.delays = delays or {}
        self.cache_dir = cache_dir
        self.retries = retries
        self._last_request: dict[str, float] = {}
        self._lock = threading.Lock()

    def _wait(self, host: str) -> None:
        delay = self.delays.get(host, 0)
        with self._lock:
            now = time.monotonic()
            next_at = max(now, self._last_request.get(host, 0) + delay)
            self._last_request[host] = next_at
        time.sleep(next_at - now)

    def get(self, url: str, params: list[tuple[str, str]] | None = None) -> str:
        request = self.client.build_request("GET", url, params=params)
        cache_file = None
        if self.cache_dir:
            cache_file = self.cache_dir / (hashlib.sha256(str(request.url).encode()).hexdigest() + ".html")
            if cache_file.exists():
                return cache_file.read_text()

        host = urlsplit(url).hostname or ""
        for attempt in range(self.retries + 1):
            self._wait(host)
            response = self.client.send(request)
            if response.status_code not in RETRY_STATUSES or attempt == self.retries:
                break
            backoff = 2**attempt * 5
            logger.warning("%s returned %d, retrying in %ds", request.url, response.status_code, backoff)
            time.sleep(backoff)
        response.raise_for_status()

        if cache_file:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(response.text)
        return response.text

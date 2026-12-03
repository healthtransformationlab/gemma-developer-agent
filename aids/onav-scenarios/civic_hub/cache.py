"""A small time-limited cache for fetched pages."""
import time


class TTLCache:
    """Values expire ttl_seconds after they are set. clock is injectable so tests need not sleep."""

    def __init__(self, ttl_seconds: float, clock=time.monotonic):
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._data: dict = {}

    def get(self, key, default=None):
        hit = self._data.get(key)
        if hit is None:
            return default
        value, expires = hit
        if self._clock() >= expires:
            del self._data[key]
            return default
        return value

    def set(self, key, value) -> None:
        self._data[key] = (value, self._clock() + self.ttl_seconds)

    def __len__(self) -> int:
        now = self._clock()
        return sum(1 for _, expires in self._data.values() if expires > now)


def cached_get(client, url: str, cache: TTLCache) -> str:
    """The page's text, fetched with client only when the cache has no live copy."""
    text = cache.get(url)
    if text is None:
        response = client.get(url)
        response.raise_for_status()
        text = response.text
        cache.set(url, text)
    return text

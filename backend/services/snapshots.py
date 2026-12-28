from collections import OrderedDict
from threading import Lock
from time import monotonic

from backend.services.contracts import Article


class RecentSnapshots:
    """Bounded, process-local handoff from news search to first analysis."""

    def __init__(self, *, capacity=1000, ttl_seconds=1800):
        self.capacity = capacity
        self.ttl_seconds = ttl_seconds
        self._entries = OrderedDict()
        self._lock = Lock()

    def remember(self, articles: list[Article]):
        with self._lock:
            expires_at = monotonic() + self.ttl_seconds
            for article in articles:
                key = article.id
                self._entries[key] = (expires_at, article)
                self._entries.move_to_end(key)
                if len(self._entries) > self.capacity:
                    self._entries.popitem(last=False)

    def get(self, article_id: str):
        with self._lock:
            entry = self._entries.get(article_id)
            if entry is None:
                return None
            expires_at, article = entry
            if expires_at <= monotonic():
                del self._entries[article_id]
                return None
            return article

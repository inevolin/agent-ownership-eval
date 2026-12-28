"""TTL cache with per-namespace keys and LRU eviction among live entries."""

from .storage import Storage, Entry


class Cache:
    """Store values under ``(namespace, key)`` with TTL and LRU eviction.

    Assumptions:
    - ``clock`` is a zero-argument callable returning a numeric timestamp.
    - Time is compared with ``>=``; an entry is expired at exactly
      ``stored_time + ttl`` and is not counted as live.
    - ``None`` (and other falsy objects) are valid stored values.
    - Namespaces are slash-separated paths. A prefix matches itself and
      descendants (``prefix + "/" + ...``) but not unrelated strings that
      merely share a character prefix (``users`` does not match ``users2``).
    - Capacity counts only live entries. Expired entries are dropped before
      an insert or replace so they cannot occupy a slot or be evicted as LRU.
    """

    def __init__(self, capacity, ttl, clock):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if (
            isinstance(ttl, bool)
            or not isinstance(ttl, (int, float))
            or not ttl > 0
        ):
            raise ValueError("ttl must be a positive number")
        if not callable(clock):
            raise ValueError("clock must be callable")
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    def _now(self):
        return self.clock()

    def _is_live(self, entry, now):
        # Expired when clock() >= stored_time + ttl. Strictly less means live.
        return now < entry.expires

    def _require_namespace(self, namespace):
        if not isinstance(namespace, str):
            raise ValueError("namespace must be a string")
        return namespace

    def _purge_expired(self, now):
        """Drop every expired entry so capacity and LRU only see live data."""
        expired = [
            ident
            for ident, entry in self.storage.entries.items()
            if not self._is_live(entry, now)
        ]
        for ident in expired:
            del self.storage.entries[ident]

    def _namespace_matches(self, stored, prefix):
        return stored == prefix or stored.startswith(prefix + "/")

    def get(self, namespace, key, default=None):
        """Return a live value and mark it most recently used.

        Missing and expired entries return ``default`` and do not change
        recency of other entries.
        """
        self._require_namespace(namespace)
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return default
        now = self._now()
        if not self._is_live(entry, now):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def _resolve_ttl(self, ttl):
        """Return the duration used for an entry. ``None`` means the cache default.

        Invalid overrides are rejected before any cache mutation.
        """
        if ttl is None:
            return self.ttl
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not ttl > 0:
            raise ValueError("ttl must be a positive number")
        return ttl

    def set(self, namespace, key, value, ttl=None):
        """Insert or replace a value, resetting its TTL and marking it MRU.

        ``ttl`` overrides the cache default for this entry when given. Expired
        entries are removed first. A brand-new key that would exceed capacity
        evicts the least recently used live entry.
        """
        self._require_namespace(namespace)
        duration = self._resolve_ttl(ttl)
        now = self._now()
        self._purge_expired(now)
        entries = self.storage.entries
        ident = (namespace, key)
        if ident not in entries and len(entries) >= self.capacity:
            # Least recently used live entry is at the front of the OrderedDict.
            entries.popitem(last=False)
        entries[ident] = Entry(value, now + duration, duration)
        entries.move_to_end(ident)

    def touch(self, namespace, key):
        """Refresh a live entry using the TTL it was stored with.

        Expiration becomes ``now + stored_ttl``. The entry becomes most
        recently used. Returns False when the entry is missing or expired.
        """
        self._require_namespace(namespace)
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return False
        now = self._now()
        if not self._is_live(entry, now):
            return False
        entry.expires = now + entry.ttl
        self.storage.entries.move_to_end(ident)
        return True

    def peek(self, namespace, key, default=None):
        """Return a live value without changing recency or expiration."""
        self._require_namespace(namespace)
        entry = self.storage.entries.get((namespace, key))
        if entry is None:
            return default
        if not self._is_live(entry, self._now()):
            return default
        return entry.value

    def invalidate(self, namespace):
        """Remove ``namespace`` and its descendants.

        Returns the number of live entries removed. Expired matches are also
        deleted but are not included in the count.
        """
        self._require_namespace(namespace)
        now = self._now()
        matched = [
            ident
            for ident in self.storage.entries
            if self._namespace_matches(ident[0], namespace)
        ]
        removed_live = 0
        for ident in matched:
            entry = self.storage.entries.pop(ident)
            if self._is_live(entry, now):
                removed_live += 1
        return removed_live

    def __len__(self):
        """Return the number of entries that have not yet expired."""
        now = self._now()
        return sum(1 for entry in self.storage.entries.values() if self._is_live(entry, now))

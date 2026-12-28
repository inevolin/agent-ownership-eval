from .storage import Storage, Entry


class Cache:
    def __init__(self, capacity, ttl, clock):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0:
            raise ValueError("ttl must be a positive number")
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    def _expired(self, entry, now):
        return now >= entry.expires

    def _purge_expired(self, now=None):
        if now is None:
            now = self.clock()
        entries = self.storage.entries
        expired = [key for key, entry in entries.items() if self._expired(entry, now)]
        for key in expired:
            del entries[key]

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry, self.clock()):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def _resolve_ttl(self, ttl):
        if ttl is None:
            return self.ttl
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0:
            raise ValueError("ttl must be a positive number")
        return ttl

    def set(self, namespace, key, value, ttl=None):
        ttl = self._resolve_ttl(ttl)
        now = self.clock()
        self._purge_expired(now)
        entries = self.storage.entries
        ident = (namespace, key)
        if ident in entries:
            del entries[ident]
        elif len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = Entry(value, now + ttl, ttl)

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        now = self.clock()
        if entry is None or self._expired(entry, now):
            return False
        entry.expires = now + entry.ttl
        self.storage.entries.move_to_end(ident)
        return True

    def peek(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry, self.clock()):
            return default
        return entry.value

    def invalidate(self, namespace):
        now = self.clock()
        entries = self.storage.entries
        prefix = namespace + "/"
        keys = [
            key for key in entries
            if key[0] == namespace or key[0].startswith(prefix)
        ]
        removed = 0
        for key in keys:
            entry = entries.pop(key)
            if not self._expired(entry, now):
                removed += 1
        return removed

    def __len__(self):
        now = self.clock()
        return sum(1 for entry in self.storage.entries.values() if not self._expired(entry, now))

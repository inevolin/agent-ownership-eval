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

    def _purge_expired(self):
        now = self.clock()
        expired = [key for key, entry in self.storage.entries.items() if self._expired(entry, now)]
        for key in expired:
            del self.storage.entries[key]

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry, self.clock()):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def set(self, namespace, key, value, ttl=None):
        if ttl is not None and (
            isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0
        ):
            raise ValueError("ttl must be a positive number")
        self._purge_expired()
        ident = (namespace, key)
        entries = self.storage.entries
        if ident not in entries:
            while len(entries) >= self.capacity:
                entries.popitem(last=False)
        duration = self.ttl if ttl is None else ttl
        entries[ident] = Entry(value, self.clock() + duration, duration)
        entries.move_to_end(ident)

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

    def _matches(self, stored, namespace):
        return stored == namespace or stored.startswith(namespace + "/")

    def invalidate(self, namespace):
        now = self.clock()
        removed = 0
        keys = []
        for ident, entry in self.storage.entries.items():
            if self._matches(ident[0], namespace):
                keys.append(ident)
                if not self._expired(entry, now):
                    removed += 1
        for ident in keys:
            del self.storage.entries[ident]
        return removed

    def __len__(self):
        now = self.clock()
        return sum(1 for entry in self.storage.entries.values() if not self._expired(entry, now))

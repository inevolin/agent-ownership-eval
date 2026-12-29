from .storage import Entry, Storage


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

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._is_expired(entry):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def peek(self, namespace, key, default=None):
        entry = self.storage.entries.get((namespace, key))
        if entry is None or self._is_expired(entry):
            return default
        return entry.value

    def set(self, namespace, key, value, ttl=None):
        ttl = self._resolve_ttl(ttl)
        self._purge_expired()
        entries = self.storage.entries
        ident = (namespace, key)
        if ident not in entries and len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = Entry(value, self.clock(), ttl)
        entries.move_to_end(ident)

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._is_expired(entry):
            return False
        entry.stored_at = self.clock()
        self.storage.entries.move_to_end(ident)
        return True

    def invalidate(self, namespace):
        now = self.clock()
        entries = self.storage.entries
        removed = 0
        keys = [ident for ident in entries if self._in_namespace(ident[0], namespace)]
        for ident in keys:
            entry = entries.pop(ident)
            if now < entry.stored_at + entry.ttl:
                removed += 1
        return removed

    def __len__(self):
        now = self.clock()
        return sum(1 for entry in self.storage.entries.values() if now < entry.stored_at + entry.ttl)

    def _resolve_ttl(self, ttl):
        if ttl is None:
            return self.ttl
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0:
            raise ValueError("ttl must be a positive number")
        return ttl

    def _is_expired(self, entry, now=None):
        if now is None:
            now = self.clock()
        return now >= entry.stored_at + entry.ttl

    def _purge_expired(self):
        now = self.clock()
        entries = self.storage.entries
        expired = [ident for ident, entry in entries.items() if now >= entry.stored_at + entry.ttl]
        for ident in expired:
            del entries[ident]

    @staticmethod
    def _in_namespace(entry_namespace, namespace):
        if entry_namespace == namespace:
            return True
        prefix = namespace + "/"
        return entry_namespace.startswith(prefix)

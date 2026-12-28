from .storage import Storage, Entry


class Cache:
    def __init__(self, capacity, ttl, clock):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not ttl > 0:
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

    def set(self, namespace, key, value):
        now = self.clock()
        self._purge_expired(now)
        entries = self.storage.entries
        ident = (namespace, key)
        if ident in entries:
            del entries[ident]
        elif len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = Entry(value, now + self.ttl)

    def invalidate(self, namespace):
        now = self.clock()
        entries = self.storage.entries
        keys = [k for k in entries if self._in_namespace(k[0], namespace)]
        removed = 0
        for key in keys:
            entry = entries.pop(key)
            if now < entry.expires:
                removed += 1
        return removed

    def __len__(self):
        now = self.clock()
        return sum(1 for entry in self.storage.entries.values() if now < entry.expires)

    def _is_expired(self, entry, now=None):
        if now is None:
            now = self.clock()
        return now >= entry.expires

    def _purge_expired(self, now):
        entries = self.storage.entries
        expired = [k for k, entry in entries.items() if now >= entry.expires]
        for key in expired:
            del entries[key]

    @staticmethod
    def _in_namespace(stored, namespace):
        return stored == namespace or stored.startswith(namespace + "/")

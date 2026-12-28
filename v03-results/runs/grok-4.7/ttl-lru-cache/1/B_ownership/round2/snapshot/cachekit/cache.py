from .storage import Storage, Entry


class Cache:
    def __init__(self, capacity, ttl, clock):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        _validate_ttl(ttl)
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def peek(self, namespace, key, default=None):
        entry = self.storage.entries.get((namespace, key))
        if entry is None or self._expired(entry):
            return default
        return entry.value

    def set(self, namespace, key, value, ttl=None):
        if ttl is None:
            ttl = self.ttl
        else:
            _validate_ttl(ttl)
        now = self.clock()
        self._purge_expired(now)
        entries = self.storage.entries
        ident = (namespace, key)
        expires = now + ttl
        entry = Entry(value, expires, ttl)
        if ident in entries:
            entries[ident] = entry
            entries.move_to_end(ident)
            return
        if len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = entry

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return False
        now = self.clock()
        if now >= entry.expires:
            return False
        entry.expires = now + entry.ttl
        self.storage.entries.move_to_end(ident)
        return True

    def invalidate(self, namespace):
        now = self.clock()
        entries = self.storage.entries
        keys = [ident for ident in entries if self._in_namespace(ident[0], namespace)]
        removed = 0
        for ident in keys:
            entry = entries.pop(ident)
            if now < entry.expires:
                removed += 1
        return removed

    def __len__(self):
        now = self.clock()
        return sum(1 for entry in self.storage.entries.values() if now < entry.expires)

    def _expired(self, entry, now=None):
        if now is None:
            now = self.clock()
        return now >= entry.expires

    def _purge_expired(self, now=None):
        if now is None:
            now = self.clock()
        entries = self.storage.entries
        expired = [ident for ident, entry in entries.items() if now >= entry.expires]
        for ident in expired:
            del entries[ident]

    @staticmethod
    def _in_namespace(namespace, prefix):
        return namespace == prefix or namespace.startswith(prefix + "/")


def _validate_ttl(ttl):
    if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not ttl > 0:
        raise ValueError("ttl must be a positive number")

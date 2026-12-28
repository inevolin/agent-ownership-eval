from .storage import Storage, Entry


def _valid_ttl(ttl):
    return not isinstance(ttl, bool) and isinstance(ttl, (int, float)) and ttl > 0


class Cache:
    def __init__(self, capacity, ttl, clock):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if not _valid_ttl(ttl):
            raise ValueError("ttl must be a positive number")
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    def _expired(self, entry):
        return self.clock() >= entry.expires

    def _purge_expired(self):
        entries = self.storage.entries
        expired = [key for key, entry in entries.items() if self._expired(entry)]
        for key in expired:
            del entries[key]

    def _live(self, ident):
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry):
            return None
        return entry

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self._live(ident)
        if entry is None:
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def peek(self, namespace, key, default=None):
        entry = self._live((namespace, key))
        if entry is None:
            return default
        return entry.value

    def set(self, namespace, key, value, ttl=None):
        if ttl is None:
            ttl = self.ttl
        elif not _valid_ttl(ttl):
            raise ValueError("ttl must be a positive number")
        self._purge_expired()
        entries = self.storage.entries
        ident = (namespace, key)
        if ident not in entries and len(entries) >= self.capacity:
            entries.popitem(last=False)
        now = self.clock()
        entries[ident] = Entry(value, now + ttl, ttl)
        entries.move_to_end(ident)

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self._live(ident)
        if entry is None:
            return False
        entry.expires = self.clock() + entry.ttl
        self.storage.entries.move_to_end(ident)
        return True

    def invalidate(self, namespace):
        entries = self.storage.entries
        prefix = namespace + "/"
        removed = 0
        for key in [k for k in entries if k[0] == namespace or k[0].startswith(prefix)]:
            entry = entries.pop(key)
            if not self._expired(entry):
                removed += 1
        return removed

    def __len__(self):
        return sum(1 for entry in self.storage.entries.values() if not self._expired(entry))

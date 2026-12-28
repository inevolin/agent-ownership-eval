from .storage import Storage, Entry


class Cache:
    def __init__(self, capacity, ttl, clock):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self._validate_ttl(ttl)
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    @staticmethod
    def _validate_ttl(ttl):
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not ttl > 0:
            raise ValueError("ttl must be a positive number")

    def _expired(self, entry, now):
        return now >= entry.expires

    def _purge(self, now):
        expired = [
            key
            for key, entry in self.storage.entries.items()
            if self._expired(entry, now)
        ]
        for key in expired:
            del self.storage.entries[key]

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return default
        now = self.clock()
        if self._expired(entry, now):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def set(self, namespace, key, value, ttl=None):
        if ttl is None:
            ttl = self.ttl
        else:
            self._validate_ttl(ttl)
        now = self.clock()
        self._purge(now)
        entries = self.storage.entries
        ident = (namespace, key)
        if ident not in entries and len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = Entry(value, now + ttl, ttl)
        entries.move_to_end(ident)

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return False
        now = self.clock()
        if self._expired(entry, now):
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

    def _in_namespace(self, namespace, target):
        return namespace == target or namespace.startswith(target + "/")

    def invalidate(self, namespace):
        now = self.clock()
        entries = self.storage.entries
        keys = [key for key in entries if self._in_namespace(key[0], namespace)]
        removed = 0
        for key in keys:
            entry = entries.pop(key)
            if not self._expired(entry, now):
                removed += 1
        return removed

    def __len__(self):
        now = self.clock()
        return sum(
            1
            for entry in self.storage.entries.values()
            if not self._expired(entry, now)
        )

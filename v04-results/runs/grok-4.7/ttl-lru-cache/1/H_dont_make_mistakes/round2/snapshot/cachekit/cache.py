from .storage import Storage, Entry


class Cache:
    def __init__(self, capacity, ttl, clock):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self._validate_ttl(ttl)
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    @staticmethod
    def _validate_ttl(ttl):
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not (ttl > 0):
            raise ValueError("ttl must be a positive number")

    def _is_expired(self, entry, now):
        return now >= entry.expires

    def _purge_expired(self, now):
        expired = [
            key
            for key, entry in self.storage.entries.items()
            if self._is_expired(entry, now)
        ]
        for key in expired:
            del self.storage.entries[key]

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return default
        now = self.clock()
        if self._is_expired(entry, now):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def set(self, namespace, key, value, ttl=None):
        if ttl is None:
            ttl = self.ttl
        else:
            self._validate_ttl(ttl)
        now = self.clock()
        self._purge_expired(now)
        entries = self.storage.entries
        ident = (namespace, key)
        if ident in entries:
            entries[ident] = Entry(value, now + ttl, ttl)
            entries.move_to_end(ident)
            return
        if len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = Entry(value, now + ttl, ttl)

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return False
        now = self.clock()
        if self._is_expired(entry, now):
            return False
        entry.expires = now + entry.ttl
        self.storage.entries.move_to_end(ident)
        return True

    def peek(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None:
            return default
        now = self.clock()
        if self._is_expired(entry, now):
            return default
        return entry.value

    def _in_namespace(self, entry_namespace, namespace):
        return entry_namespace == namespace or entry_namespace.startswith(namespace + "/")

    def invalidate(self, namespace):
        now = self.clock()
        removed_live = 0
        to_delete = []
        for ident, entry in self.storage.entries.items():
            if self._in_namespace(ident[0], namespace):
                to_delete.append(ident)
                if not self._is_expired(entry, now):
                    removed_live += 1
        for ident in to_delete:
            del self.storage.entries[ident]
        return removed_live

    def __len__(self):
        now = self.clock()
        return sum(
            1
            for entry in self.storage.entries.values()
            if not self._is_expired(entry, now)
        )

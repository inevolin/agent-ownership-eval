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

    def _expired(self, entry):
        return self.clock() >= entry.expires

    def _purge_expired(self):
        entries = self.storage.entries
        dead = [key for key, entry in entries.items() if self._expired(entry)]
        for key in dead:
            del entries[key]

    def get(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry):
            return default
        self.storage.entries.move_to_end(ident)
        return entry.value

    def _check_ttl(self, ttl):
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or ttl <= 0:
            raise ValueError("ttl must be a positive number")

    def set(self, namespace, key, value, ttl=None):
        if ttl is None:
            ttl = self.ttl
        else:
            self._check_ttl(ttl)
        self._purge_expired()
        entries = self.storage.entries
        ident = (namespace, key)
        if ident in entries:
            del entries[ident]
        elif len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[ident] = Entry(value, self.clock() + ttl, ttl)

    def touch(self, namespace, key):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry):
            return False
        entry.expires = self.clock() + entry.ttl
        self.storage.entries.move_to_end(ident)
        return True

    def peek(self, namespace, key, default=None):
        ident = (namespace, key)
        entry = self.storage.entries.get(ident)
        if entry is None or self._expired(entry):
            return default
        return entry.value

    def _in_namespace(self, stored, namespace):
        return stored == namespace or stored.startswith(namespace + "/")

    def invalidate(self, namespace):
        entries = self.storage.entries
        keys = [key for key in entries if self._in_namespace(key[0], namespace)]
        removed = 0
        for key in keys:
            if not self._expired(entries[key]):
                removed += 1
            del entries[key]
        return removed

    def __len__(self):
        self._purge_expired()
        return len(self.storage.entries)

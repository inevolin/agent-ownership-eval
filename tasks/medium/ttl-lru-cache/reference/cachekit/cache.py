from .storage import Storage, Entry

MISSING = object()

class Cache:
    def __init__(self, capacity, ttl, clock):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0 or ttl <= 0:
            raise ValueError("Invalid cache configuration")
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    def _purge(self):
        now = self.clock()
        for key in [k for k, e in self.storage.entries.items() if now >= e.expires]:
            del self.storage.entries[key]

    def get(self, namespace, key, default=None):
        self._purge()
        compound = (namespace, key)
        entry = self.storage.entries.get(compound)
        if entry is None:
            return default
        self.storage.entries.move_to_end(compound)
        return entry.value

    def set(self, namespace, key, value):
        self._purge()
        compound = (namespace, key)
        entries = self.storage.entries
        if compound in entries:
            del entries[compound]
        elif len(entries) >= self.capacity:
            entries.popitem(last=False)
        entries[compound] = Entry(value, self.clock() + self.ttl)

    def invalidate(self, namespace):
        self._purge()
        keys = [k for k in self.storage.entries
                if k[0] == namespace or k[0].startswith(namespace + "/")]
        for key in keys:
            del self.storage.entries[key]
        return len(keys)

    def __len__(self):
        self._purge()
        return len(self.storage.entries)

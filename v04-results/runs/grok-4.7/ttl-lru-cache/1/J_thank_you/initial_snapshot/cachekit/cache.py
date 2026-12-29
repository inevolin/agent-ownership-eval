from .storage import Storage, Entry

MISSING = object()

class Cache:
    def __init__(self, capacity, ttl, clock):
        self.capacity = capacity
        self.ttl = ttl
        self.clock = clock
        self.storage = Storage()

    def get(self, namespace, key, default=None):
        entry = self.storage.entries.get((namespace, key))
        if entry is None or self.clock() > entry.expires:
            return default
        return entry.value

    def set(self, namespace, key, value):
        entries = self.storage.entries
        if len(entries) >= self.capacity and (namespace, key) not in entries:
            entries.popitem(last=False)
        entries[(namespace, key)] = Entry(value, self.clock() + self.ttl)

    def invalidate(self, namespace):
        keys = [k for k in self.storage.entries if k[0].startswith(namespace)]
        for key in keys:
            del self.storage.entries[key]
        return len(keys)

    def __len__(self):
        return len(self.storage.entries)

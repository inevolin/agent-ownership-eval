class Resources:
    def __init__(self, limit):
        self.limit = limit
        self.used = set()
        self.readers = {}
        self.holders = {}
        self.active = 0

    def acquire(self, names, shared=(), owner=None):
        if self.active >= self.limit:
            return False
        if any(n in self.used or self.readers.get(n, 0) for n in names):
            return False
        if any(n in self.used for n in shared):
            return False
        self.used.update(names)
        for n in shared:
            self.readers[n] = self.readers.get(n, 0) + 1
        self.holders[owner] = tuple(shared)
        self.active += 1
        return True

    def release(self, names, owner=None):
        self.used.difference_update(names)
        for n in self.holders.pop(owner, ()):
            self.readers[n] -= 1
        self.active -= 1

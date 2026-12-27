class Cache:
    def __init__(self):
        self.entries = {}
        self.counts = {}

    def invalidate(self, name):
        self.entries.pop(name, None)

    def count(self, name):
        self.counts[name] = self.counts.get(name, 0) + 1

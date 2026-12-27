class Resources:
    def __init__(self, limit):
        self.limit = limit
        self.used = set()
        self.active = 0

    def acquire(self, names):
        if self.active >= self.limit:
            return False
        for n in names:
            if n in self.used:
                return False
            self.used.add(n)
        self.active += 1
        return True

    def release(self, names):
        self.used.difference_update(names)
        self.active -= 1

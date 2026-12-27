from .codec import clone

class Versions:
    def __init__(self):
        self.data = {}
        self.seq = 0
        self.key_versions = {}
        self.email_versions = {}
        self.history = {0: {}}

    def apply(self, seq, changes):
        for key, value in changes.items():
            old = self.data.get(key)
            if old is not None and old[1] is not None:
                self.email_versions[old[1]] = seq
            if value is None:
                self.data.pop(key, None)
            else:
                self.data[key] = list(value)
                if value[1] is not None:
                    self.email_versions[value[1]] = seq
            self.key_versions[key] = seq
        self.seq = seq
        self.history[seq] = clone(self.data)

    def snapshot(self):
        return clone(self.data), self.seq

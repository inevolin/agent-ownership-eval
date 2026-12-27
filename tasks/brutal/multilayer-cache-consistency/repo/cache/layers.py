from .copying import clone
from .entries import Entry

class Layers:
    def __init__(self, clock):
        self.clock = clock
        self.l1 = {}
        self.l2 = {}

    def get(self, key):
        now = self.clock()
        for layer in (self.l1, self.l2):
            if key in layer:
                entry = layer[key]
                if now <= entry.expires and entry.value:
                    if layer is self.l2:
                        self.l1[key] = clone(entry)
                        self.l1[key].expires = now + 10
                    return clone(entry)
                del layer[key]
        return None

    def put(self, key, exists, value, ttl):
        entry = Entry(exists, clone(value), self.clock() + ttl)
        self.l1[key] = clone(entry)
        self.l2[key] = clone(entry)

    def remove(self, key):
        self.l1.pop(key, None)
        self.l2.pop(key, None)

    def clear(self, tenant):
        for layer in (self.l1, self.l2):
            for key in list(layer):
                if key[0] == tenant:
                    del layer[key]

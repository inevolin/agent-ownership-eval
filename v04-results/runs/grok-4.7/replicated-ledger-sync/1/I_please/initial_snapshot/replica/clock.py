class Clock:
    def __init__(self, node):
        self.node = node

    def next(self, events):
        counter = 1 + max((e["counter"] for e in events if e["node"] == self.node), default=0)
        lamport = 1 + max((e["lamport"] for e in events if e["node"] == self.node), default=0)
        return counter, lamport

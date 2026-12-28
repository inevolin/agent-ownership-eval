class Clock:
    def __init__(self, node):
        self.node = node

    def next(self, store):
        counter = 1 + store.max_counter.get(self.node, 0)
        lamport = 1 + store.max_lamport
        return counter, lamport

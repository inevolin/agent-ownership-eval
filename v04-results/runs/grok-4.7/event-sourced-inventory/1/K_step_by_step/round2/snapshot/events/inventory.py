class Inventory:
    def __init__(self, store):
        self.store = store

    def stock(self, stream):
        state = self.store.streams.get(stream)
        return 0 if state is None else state["stock"]

    def pending(self, stream):
        state = self.store.streams.get(stream)
        if state is None:
            return 0
        return len(state["pending"])

    def stock_at(self, stream, seq):
        return self.store.stock_at(stream, seq)

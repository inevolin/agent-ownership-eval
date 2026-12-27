from .store import replay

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
        return sum(1 for seq in state["events"] if int(seq) > state["version"])

    def stock_at(self, stream, seq):
        state = self.store.streams.get(stream)
        version = 0 if state is None else state["version"]
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0 or seq > version:
            raise ValueError("Invalid history sequence")
        return 0 if seq == 0 else replay(state, seq)

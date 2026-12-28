from .store import stock_through


class Inventory:
    def __init__(self, store):
        self.store = store

    def stock(self, stream):
        state = self.store.streams.get(stream)
        return 0 if state is None else state["stock"]

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        state = self.store.streams.get(stream)
        version = 0 if state is None else state["version"]
        if seq > version:
            raise ValueError("Sequence beyond applied version")
        if seq == 0 or state is None:
            return 0
        return stock_through(state, seq)

    def pending(self, stream):
        state = self.store.streams.get(stream)
        if state is None:
            return 0
        return sum(1 for seq in state["events"] if int(seq) > state["version"])

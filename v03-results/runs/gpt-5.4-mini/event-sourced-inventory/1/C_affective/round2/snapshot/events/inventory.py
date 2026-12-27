class Inventory:
    def __init__(self, store):
        self.store = store

    def stock(self, stream):
        state = self.store.streams.get(stream)
        return 0 if state is None else state["stock"]

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int):
            raise ValueError("Invalid sequence")
        if seq < 0:
            raise ValueError("Invalid sequence")
        state = self.store.streams.get(stream)
        if state is None:
            if seq == 0:
                return 0
            raise ValueError("Unknown stream")
        if seq == 0:
            return 0
        if seq > state["applied"]:
            raise ValueError("Sequence beyond applied version")
        return self.store._rebuild(state, seq)

    def pending(self, stream):
        state = self.store.streams.get(stream)
        if state is None:
            return 0
        return sum(1 for seq in state["events"] if seq > state["applied"])

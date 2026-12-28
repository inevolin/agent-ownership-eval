from .models import replay_stock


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
        return sum(1 for seq in state["pending"] if int(seq) > state["applied"])

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        state = self.store.streams.get(stream)
        applied = 0 if state is None else state["applied"]
        if seq > applied:
            raise ValueError("Sequence beyond applied version")
        if seq == 0 or state is None:
            return 0
        return replay_stock(state["history"], seq)

from .store import replay_stock


class Inventory:
    def __init__(self, store):
        self.store = store

    def stock(self, stream):
        state = self.store.streams.get(stream)
        return 0 if state is None else state["stock"]

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        if seq == 0:
            return 0
        state = self.store.streams.get(stream)
        if state is None or seq > state["version"]:
            raise ValueError("Sequence is beyond the applied version")
        return replay_stock(state["history"], seq)

    def pending(self, stream):
        state = self.store.streams.get(stream)
        if state is None:
            return 0
        version = state["version"]
        return sum(1 for seq in state["events"] if int(seq) > version)

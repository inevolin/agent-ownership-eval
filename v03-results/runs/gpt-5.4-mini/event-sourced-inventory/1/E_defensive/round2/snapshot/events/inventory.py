from .models import Event, apply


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
        return sum(1 for seq in state["by_seq"] if seq > state["version"])

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        state = self.store.streams.get(stream)
        if state is None:
            if seq == 0:
                return 0
            raise ValueError("Invalid sequence")
        if seq > state["version"]:
            raise ValueError("Invalid sequence")
        stock = state.get("snapshot_stock", 0)
        start = state.get("snapshot_seq", 0) + 1
        for current in range(start, seq + 1):
            event = state["by_seq"][current]
            if event.kind == "correct":
                target = event.target
                while state["by_seq"][target].kind == "correct":
                    target = state["by_seq"][target].target
                original = state["by_seq"][target]
                event = Event(original.stream, original.seq, original.kind, event.amount)
            stock = apply(stock, event)
        return stock

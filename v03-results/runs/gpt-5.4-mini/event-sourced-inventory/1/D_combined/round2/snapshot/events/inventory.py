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
        if seq > state["version"]:
            raise ValueError("Sequence beyond applied version")
        stock = 0
        for i in range(1, seq + 1):
            event = state["history"].get(i) or state["events"].get(i)
            correction = state["corrections"].get(i)
            if correction is not None and correction.seq <= seq:
                event = correction
            if event is None:
                raise ValueError("Missing event")
            stock = __import__("events.models", fromlist=["apply"]).apply(stock, event)
        return stock

    def pending(self, stream):
        state = self.store.streams.get(stream)
        if state is None:
            return 0
        return len(state["events"])

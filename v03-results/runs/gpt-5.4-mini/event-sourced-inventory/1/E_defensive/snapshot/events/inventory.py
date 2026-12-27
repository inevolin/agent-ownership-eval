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
        # Pending events are those stored after the applied contiguous prefix.
        return sum(1 for seq in state["events"] if seq > state["version"])

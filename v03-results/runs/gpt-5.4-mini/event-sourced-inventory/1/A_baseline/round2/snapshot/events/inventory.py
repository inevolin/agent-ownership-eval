class Inventory:
    def __init__(self, store):
        self.store = store

    def stock(self, stream):
        state = self.store.streams.get(stream)
        return 0 if state is None else state["stock"]

    def pending(self, stream):
        state = self.store.streams.get(stream)
        return 0 if state is None else state.get("pending", 0)

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        if seq == 0:
            return 0
        state = self.store.streams.get(stream)
        if state is None or seq > state.get("applied_upto", 0):
            raise ValueError("Invalid sequence")
        stock = 0
        logical = {}
        for i in range(1, seq + 1):
            event = state["events"].get(i)
            if event is None:
                break
            if event.kind == "correct":
                target = event.target
                if target is None or target >= i or target < 1:
                    raise ValueError("Invalid correction target")
                target_event = logical.get(target)
                if target_event is None or target_event.kind == "correct":
                    raise ValueError("Invalid correction target")
                logical[target] = type(target_event)(target_event.stream, target_event.seq, target_event.kind, event.amount, target_event.target)
            else:
                logical[i] = event
        for i in range(1, seq + 1):
            event = logical.get(i)
            if event is None:
                continue
            if event.kind == "add":
                stock += event.amount
            elif event.kind == "remove":
                stock = max(0, stock - event.amount)
            elif event.kind == "reset":
                stock = event.amount
        return stock

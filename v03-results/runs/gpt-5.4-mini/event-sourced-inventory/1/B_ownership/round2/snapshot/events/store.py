import copy


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        staged = {}
        for event in batch:
            state = staged.setdefault(event.stream, self._empty_state())
            existing = self.streams.get(event.stream)
            existing_record = self._get_record(existing, event.seq)
            staged_record = state["events"].get(event.seq)
            record = self._record(event)
            if staged_record is not None:
                if staged_record != record:
                    raise ValueError("Conflicting duplicate event")
                continue
            if existing_record is not None:
                if existing_record != record:
                    raise ValueError("Conflicting duplicate event")
                continue
            state["events"][event.seq] = record

        for stream, state in staged.items():
            current = copy.deepcopy(self.streams.get(stream, self._empty_state()))
            current["events"].update(state["events"])
            self.streams[stream] = self._recompute(current)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state.get("applied", 0)
        if applied <= 0:
            return
        state["snapshot"] = state.get("stock", 0)
        state["events"] = {seq: record for seq, record in state["events"].items() if seq > applied}

    def export(self):
        return copy.deepcopy({"streams": self.streams})

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = copy.deepcopy(data["streams"])
        return store

    def _empty_state(self):
        return {"events": {}, "applied": 0, "stock": 0, "snapshot": 0}

    def _record(self, event):
        return (event.seq, event.kind, event.amount, getattr(event, "target", None))

    def _get_record(self, state, seq):
        if state is None:
            return None
        return state.get("events", {}).get(seq)

    def _recompute(self, state):
        events = state.get("events", {})
        applied = 0
        order = []
        logical = {}
        corrections = {}
        while (applied + 1) in events:
            applied += 1
            seq, kind, amount, target = events[applied]
            if kind == "correct":
                if target >= seq or target < 1:
                    raise ValueError("Invalid correction target")
                target_record = logical.get(target)
                if target_record is None or target_record[1] == "correct":
                    raise ValueError("Invalid correction target")
                if not self._valid_amount_for_kind(target_record[1], amount):
                    raise ValueError("Invalid amount")
                corrections[target] = (seq, amount)
                logical[target] = (target, target_record[1], amount, target_record[3])
            else:
                logical[seq] = (seq, kind, amount, target)
                order.append(seq)
        state["applied"] = applied
        state["stock"] = self._stock_from_logical(logical, applied)
        state["corrections"] = corrections
        return state

    def _stock_from_logical(self, logical, upto):
        stock = 0
        for seq in range(1, upto + 1):
            _, kind, amount, _ = logical[seq]
            if kind == "add":
                stock += amount
            elif kind == "remove":
                stock = max(0, stock - amount)
            elif kind == "reset":
                stock = amount
        return stock

    def _stock_at(self, state, seq):
        logical = {}
        for i in range(1, seq + 1):
            record = state["events"][i]
            _, kind, amount, target = record
            if kind == "correct":
                logical[target] = (target, logical[target][1], amount, logical[target][3])
            else:
                logical[i] = record
        return self._stock_from_logical(logical, seq)

    def _valid_amount_for_kind(self, kind, amount):
        if isinstance(amount, bool) or not isinstance(amount, int):
            return False
        if kind == "reset":
            return amount >= 0
        return amount > 0

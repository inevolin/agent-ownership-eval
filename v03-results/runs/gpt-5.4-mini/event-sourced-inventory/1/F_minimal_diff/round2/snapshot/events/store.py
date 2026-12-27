import json
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _new_state(self):
        return {"events": {}, "applied": {}, "version": 0, "stock": 0, "corrections": {}}

    def _recompute_stock(self, state):
        stock = 0
        effective = {}
        for seq in range(1, state["version"] + 1):
            event = state["events"].get(seq) or state["applied"].get(seq)
            if event is None:
                break
            if event.kind == "correct":
                effective[event.target] = event
                continue
            eff = effective.get(seq, event)
            stock = apply(stock, eff)
        state["stock"] = stock

    def _maybe_apply(self, state):
        changed = True
        while changed:
            changed = False
            next_seq = state["version"] + 1
            event = state["events"].get(next_seq)
            if event is None:
                return
            if event.kind == "correct":
                target = event.target
                if target not in state["applied"]:
                    raise ValueError
                target_event = state["applied"][target]
                if target_event.kind == "correct":
                    raise ValueError
                valid_amount = target_event.kind == "reset" and event.amount >= 0 or target_event.kind in ("add", "remove") and event.amount >= 1
                if not valid_amount:
                    raise ValueError
                state["applied"][next_seq] = event
                state["version"] = next_seq
                del state["events"][next_seq]
                state["corrections"][target] = event
                self._recompute_stock(state)
                changed = True
                continue
            state["applied"][next_seq] = event
            state["version"] = next_seq
            del state["events"][next_seq]
            state["stock"] = apply(state["stock"], event)
            changed = True

    def append(self, events):
        batch = list(events)
        staged = {}
        for event in batch:
            if event.stream not in staged:
                state = self.streams.get(event.stream, self._new_state())
                staged[event.stream] = {"state": state, "events": {}}
            stage = staged[event.stream]
            if event.seq in stage["events"]:
                if stage["events"][event.seq] != event:
                    raise ValueError
                continue
            stage["events"][event.seq] = event
        updates = {}
        for stream, stage in staged.items():
            current = self.streams.get(stream, self._new_state())
            current = {"events": dict(current["events"]), "applied": dict(current["applied"]), "version": current["version"], "stock": current["stock"], "corrections": dict(current["corrections"])}
            for seq, event in stage["events"].items():
                if seq in current["applied"]:
                    if current["applied"][seq] != event:
                        raise ValueError
                elif seq in current["events"]:
                    if current["events"][seq] != event:
                        raise ValueError
                else:
                    current["events"][seq] = event
            self._maybe_apply(current)
            updates[stream] = current
        self.streams.update(updates)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is not None:
            state["applied"].clear()

    def export(self):
        return {"streams": {stream: {"stock": state["stock"], "version": state["version"], "events": dict(state["events"]), "applied": dict(state["applied"]), "corrections": dict(state["corrections"])} for stream, state in self.streams.items()}}

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = {stream: {"stock": state["stock"], "version": state["version"], "events": dict(state.get("events", {})), "applied": dict(state.get("applied", {})), "corrections": dict(state.get("corrections", {}))} for stream, state in data["streams"].items()}
        return store

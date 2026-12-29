from .models import Event


def _blank_state():
    return {"stock": 0, "version": 0, "events": {}, "seen": {}}


def _payload(event):
    return [event.kind, event.amount]


def _apply_payload(stock, kind, amount):
    if kind == "add":
        return stock + amount
    if kind == "remove":
        return max(0, stock - amount)
    return amount


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")

        # Validate the whole batch before mutating so conflicts store nothing.
        planned = {}
        for event in batch:
            incoming = _payload(event)
            seq_map = planned.setdefault(event.stream, {})
            if event.seq in seq_map:
                if seq_map[event.seq] != incoming:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                if list(state["seen"][event.seq]) != incoming:
                    raise ValueError("Conflicting event")
                continue
            seq_map[event.seq] = incoming

        touched = []
        for stream, seq_map in planned.items():
            if not seq_map:
                continue
            state = self.streams.setdefault(stream, _blank_state())
            for seq, payload in seq_map.items():
                state["seen"][seq] = list(payload)
                state["events"][seq] = list(payload)
            touched.append(stream)
        for stream in touched:
            _apply_available(self.streams[stream])

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        # Snapshot is stock + version. Drop applied payloads; keep fingerprints in seen.
        state["events"] = {
            seq: list(payload)
            for seq, payload in state["events"].items()
            if int(seq) > version
        }

    def export(self):
        exported = {"streams": {}}
        for name, state in self.streams.items():
            exported["streams"][name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {str(seq): list(payload) for seq, payload in state["events"].items()},
                "seen": {str(seq): list(payload) for seq, payload in state["seen"].items()},
            }
        return exported

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("streams"), dict):
            raise ValueError("Invalid export")
        store = cls()
        for name, state in data["streams"].items():
            if not isinstance(name, str) or not name:
                raise ValueError("Invalid stream")
            if not isinstance(state, dict):
                raise ValueError("Invalid export")
            restored = {
                "stock": _nonneg_int(state.get("stock", 0)),
                "version": _nonneg_int(state.get("version", 0)),
                "events": _copy_seq_map(state.get("events", {})),
                "seen": _copy_seq_map(state.get("seen", {})),
            }
            # Keep replay consistent if a contiguous event is still stored ahead of version.
            _apply_available(restored)
            store.streams[name] = restored
        return store


def _apply_available(state):
    events = state["events"]
    while state["version"] + 1 in events:
        seq = state["version"] + 1
        kind, amount = events[seq]
        state["stock"] = _apply_payload(state["stock"], kind, amount)
        state["version"] = seq


def _nonneg_int(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("Invalid snapshot")
    return value


def _copy_seq_map(raw):
    copied = {}
    if not isinstance(raw, dict):
        raise ValueError("Invalid export")
    for seq, payload in raw.items():
        number = _positive_seq(seq)
        if not isinstance(payload, (list, tuple)) or len(payload) != 2:
            raise ValueError("Invalid event payload")
        kind, amount = payload
        if kind not in ("add", "remove", "reset"):
            raise ValueError("Invalid event kind")
        minimum = 0 if kind == "reset" else 1
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
            raise ValueError("Invalid amount")
        copied[number] = [kind, amount]
    return copied


def _positive_seq(seq):
    if isinstance(seq, bool):
        raise ValueError("Invalid sequence")
    if isinstance(seq, int):
        number = seq
    elif isinstance(seq, str) and seq.isdigit():
        number = int(seq)
    else:
        raise ValueError("Invalid sequence")
    if number < 1:
        raise ValueError("Invalid sequence")
    return number

import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order
from .state import assert_valid_history, effects_discarded


class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}

    def merge(self, events):
        incoming = []
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            incoming.append(event)
        pending = {}
        restores = {}
        for event in incoming:
            key = event["id"]
            if key in pending or key in restores:
                previous = pending[key] if key in pending else restores[key]
                if canonical(previous) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            if key in self.events:
                if canonical(self.events[key]) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            if key in self.tombstones:
                if canonical(self.tombstones[key]) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                restores[key] = event
                continue
            pending[key] = event
        if pending or restores:
            combined = dict(self.events)
            combined.update(pending)
            combined.update(restores)
            assert_valid_history(combined.values())
            for key, event in restores.items():
                if not effects_discarded(combined.values(), event):
                    pending[key] = event
            self.events.update(pending)
            for key in pending:
                self.tombstones.pop(key, None)
        return incoming

    def compact(self):
        retained = list(self.events.values())
        for event in retained:
            if effects_discarded(retained, event):
                self.tombstones[event["id"]] = self.events.pop(event["id"])

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

    def known(self):
        return list(self.events.values()) + list(self.tombstones.values())

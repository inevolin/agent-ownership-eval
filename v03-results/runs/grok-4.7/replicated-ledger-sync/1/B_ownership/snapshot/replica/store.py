import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order
from .state import assert_valid_history

class Store:
    def __init__(self):
        self.events = {}

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = pending.get(key, self.events.get(key))
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            combined = dict(self.events)
            combined.update(pending)
            assert_valid_history(combined.values())
        self.events.update(pending)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

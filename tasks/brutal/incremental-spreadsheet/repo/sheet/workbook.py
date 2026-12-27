from .engine import Engine
from .subscriptions import Subscriptions
from .parser import Formula, parse
from .lexer import valid_name
from .values import capture, public

class Workbook:
    def __init__(self):
        self.engine = Engine()
        self.subscriptions = Subscriptions()

    def _snapshot(self):
        return [(item, public(capture(lambda item=item: self.engine.read(item[0]))))
                for item in self.subscriptions.items if item[2]]

    def _apply(self, updates):
        before = self._snapshot()
        for name, value in updates.items():
            if value is DELETE:
                self.engine.definitions.pop(name, None)
            else:
                self.engine.definitions[name] = value
            self.engine.cache.invalidate(name)
        changes = []
        for item, old in before:
            new = public(capture(lambda item=item: self.engine.read(item[0])))
            changes.append((item, old, new))
        self.subscriptions.enqueue(changes)

    def batch(self, updates):
        prepared = {}
        for name, value in updates.items():
            if not valid_name(name):
                raise ValueError("Invalid cell name")
            if isinstance(value, Formula):
                parse(value.text)
            elif value is not None and type(value) is not int:
                raise ValueError("Invalid cell value")
            prepared[name] = value
        for name, value in prepared.items():
            self._apply({name: value})

    def set(self, name, value):
        self.batch({name: value})

    def delete(self, name):
        self._apply({name: DELETE})

    def get(self, name):
        return self.engine.read(name)

    def evaluate_count(self, name):
        return self.engine.cache.counts.get(name, 0)

    def subscribe(self, name, callback):
        return self.subscriptions.add(name, callback)

DELETE = object()

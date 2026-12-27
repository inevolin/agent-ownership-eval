from contextlib import contextmanager
import copy
from .engine import Engine
from .subscriptions import Subscriptions
from .parser import Formula, parse
from .lexer import valid_name
from .values import capture, public

class Workbook:
    def __init__(self):
        self.engine = Engine()
        self.subscriptions = Subscriptions()
        self.depth = 0
        self.transaction_before = None

    def _snapshot(self):
        return [(item, public(capture(lambda item=item: self.engine.read(item[0]))))
                for item in self.subscriptions.items if item[2]]

    def _apply(self, updates):
        if self.depth:
            for name, value in updates.items():
                if value is DELETE:
                    self.engine.definitions.pop(name, None)
                else:
                    self.engine.definitions[name] = value
                self.engine.cache.invalidate(name)
            return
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

    @contextmanager
    def transaction(self):
        saved_defs = dict(self.engine.definitions)
        saved_cache = copy.deepcopy(self.engine.cache.entries)
        if self.depth == 0:
            self.transaction_before = self._snapshot()
        self.depth += 1
        try:
            yield self
        except BaseException:
            self.engine.definitions = saved_defs
            self.engine.cache.entries = saved_cache
            self.depth -= 1
            if self.depth == 0:
                self.transaction_before = None
            raise
        else:
            self.depth -= 1
            if self.depth == 0:
                before = self.transaction_before
                self.transaction_before = None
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
        self._apply(prepared)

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

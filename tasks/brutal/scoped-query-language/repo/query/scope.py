from .errors import QueryError

class Cell:
    def __init__(self, value):
        self.value = value

class Scope:
    def __init__(self, parent=None):
        self.parent = parent
        self.values = {}

    def find(self, name):
        if name in self.values:
            return self.values[name]
        if self.parent is not None:
            return self.parent.find(name)
        raise QueryError("Unknown name: " + name)

    def define(self, name, value):
        self.values[name] = Cell(value)
        return value

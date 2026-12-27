import copy
from .parser import parse
from .scope import Scope
from .evaluate import statement
from .errors import QueryError

class Engine:
    def __init__(self):
        self.scope = Scope()

    def run(self, text):
        program = parse(text)
        results = []
        for node in program:
            saved = copy.deepcopy(self.scope)
            try:
                results.append(statement(node, self.scope))
            except QueryError:
                self.scope = saved
                raise
        return results

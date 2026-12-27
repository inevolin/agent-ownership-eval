from .parser import Formula, parse
from .cache import Cache
from .expression import evaluate
from .errors import CycleError
from .values import capture, unwrap

class Engine:
    def __init__(self):
        self.definitions = {}
        self.cache = Cache()
        self.visiting = []

    def read(self, name):
        if name in self.visiting:
            raise CycleError("Cycle involving " + name)
        if name not in self.definitions:
            return None
        self.visiting.append(name)
        try:
            cached = self.cache.entries.get(name)
            if cached is not None:
                unchanged = True
                for dep, old in cached["deps"].items():
                    current = capture(lambda dep=dep: self.read(dep))
                    if current != old:
                        unchanged = False
                        break
                if unchanged and cached["result"][0] == "ok":
                    return unwrap(cached["result"])
            deps = {}
            def dependency(dep):
                result = capture(lambda: self.read(dep))
                deps[dep] = result
                return unwrap(result)
            definition = self.definitions[name]
            self.cache.count(name)
            if isinstance(definition, Formula):
                result = capture(lambda: evaluate(parse(definition.text), dependency))
            else:
                result = ("ok", definition)
            self.cache.entries[name] = {"deps": deps, "result": result}
            return unwrap(result)
        finally:
            self.visiting.pop()

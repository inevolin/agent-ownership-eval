from .copying import clone
from .layers import Layers
from .graph import Graph
from .generations import Generations
from .validation import check_ttl

class Service:
    def __init__(self, backend, clock):
        self.backend = backend
        self.layers = Layers(clock)
        self.graph = Graph()
        self.generations = Generations()

    def _invalidate(self, key):
        affected = self.graph.affected(key)
        self.generations.bump(affected)
        for item in affected:
            self.layers.remove(item)

    def put(self, tenant, key, value):
        version = self.backend.write(tenant, key, value)
        self._invalidate((tenant, "record", key))
        return version

    def delete(self, tenant, key):
        version = self.backend.delete(tenant, key)
        self._invalidate((tenant, "record", key))
        return version

    def invalidate(self, tenant, kind, name, version):
        if kind not in ("record", "view"):
            raise ValueError("Invalid kind")
        key = (tenant, kind, name)
        if self.generations.accept(key, version):
            self._invalidate(key)
            return True
        return False

    def clear(self, tenant):
        self.generations.clear(tenant)
        self.layers.clear(tenant)

    def define_view(self, tenant, name, dependencies):
        self.graph.define(tenant, name, dependencies)

    def _record(self, tenant, key, ttl):
        check_ttl(ttl)
        item = (tenant, "record", key)
        entry = self.layers.get(item)
        if entry is not None:
            return entry.exists, clone(entry.value)
        token = self.generations.token(item)
        exists, value, _ = self.backend.read(tenant, key)
        if token == self.generations.token(item):
            self.layers.put(item, exists, value, ttl)
        return exists, clone(value)

    def get(self, tenant, key, ttl=10):
        exists, value = self._record(tenant, key, ttl)
        if not exists:
            raise KeyError(key)
        return value

    def _view(self, tenant, name, ttl):
        check_ttl(ttl)
        item = (tenant, "view", name)
        deps = self.graph.views[item]
        entry = self.layers.get(item)
        if entry is not None:
            return clone(entry.value)
        while True:
            token = self.generations.token(item)
            deps = self.graph.views[item]
            values = []
            for _, kind, dep in deps:
                if kind == "record":
                    exists, value = self._record(tenant, dep, ttl)
                    values.append(value if exists else None)
                else:
                    values.append(self._view(tenant, dep, ttl))
            if token == self.generations.token(item):
                self.layers.put(item, True, values, ttl)
                return clone(values)

    def redefine_view(self, tenant, name, dependencies):
        key = (tenant, "view", name)
        if key not in self.graph.views:
            raise KeyError(name)
        deps = self.graph.validate(tenant, dependencies)
        affected = self.graph.affected(key)
        if any(dep in affected for dep in deps):
            raise ValueError("Cycle")
        self.graph.views[key] = deps
        self._invalidate(key)

    def remove_view(self, tenant, name):
        key = (tenant, "view", name)
        if key not in self.graph.views:
            raise KeyError(name)
        if any(key in deps for deps in self.graph.views.values()):
            raise ValueError("View is referenced")
        self._invalidate(key)
        del self.graph.views[key]

    def view(self, tenant, name, ttl=10):
        return self._view(tenant, name, ttl)

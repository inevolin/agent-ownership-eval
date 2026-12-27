from .copying import clone

class Backend:
    def __init__(self):
        self.data = {}
        self.versions = {}
        self.hook = None
        self.reads = 0

    def read(self, tenant, key):
        self.reads += 1
        k = (tenant, key)
        result = (k in self.data, clone(self.data.get(k)), self.versions.get(k, 0))
        if self.hook is not None:
            hook = self.hook
            self.hook = None
            hook()
        return result

    def write(self, tenant, key, value):
        k = (tenant, key)
        self.data[k] = clone(value)
        self.versions[k] = self.versions.get(k, 0) + 1
        return self.versions[k]

    def delete(self, tenant, key):
        k = (tenant, key)
        self.data.pop(k, None)
        self.versions[k] = self.versions.get(k, 0) + 1
        return self.versions[k]

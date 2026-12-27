class Generations:
    def __init__(self):
        self.items = {}
        self.tenants = {}
        self.events = {}

    def token(self, key):
        return (self.tenants.get(key[0], 0), self.items.get(key, 0))

    def bump(self, keys):
        for key in keys:
            self.items[key] = self.items.get(key, 0) + 1

    def clear(self, tenant):
        self.tenants[tenant] = self.tenants.get(tenant, 0) + 1

    def accept(self, key, version):
        if version <= self.events.get(key, 0):
            return False
        self.events[key] = version
        return True

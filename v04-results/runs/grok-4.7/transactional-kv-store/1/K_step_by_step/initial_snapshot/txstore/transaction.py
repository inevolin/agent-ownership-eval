from .errors import ConflictError

DELETED = object()

class Transaction:
    def __init__(self, store):
        self.store = store
        self.writes = {}
        self.status = "active"

    def get(self, key, default=None):
        if key in self.writes:
            value = self.writes[key]
            return default if value is DELETED else value
        return self.store.state.data.get(key, default)

    def set(self, key, value):
        self.writes[key] = value

    def delete(self, key):
        self.writes[key] = DELETED

    def scan(self, prefix=""):
        return sorted((k,v) for k,v in self.store.state.data.items() if k.startswith(prefix))

    def commit(self):
        for key, value in self.writes.items():
            if value is DELETED:
                self.store.state.data.pop(key,None)
            else:
                self.store.state.data[key] = value
        self.status = "committed"
        return True

    def rollback(self):
        self.status = "rolled_back"

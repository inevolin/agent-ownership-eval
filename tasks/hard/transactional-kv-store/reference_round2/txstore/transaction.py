from .errors import ConflictError

DELETED = object()

class Transaction:
    def __init__(self, store):
        self.store = store
        self.snapshot = dict(store.state.data)
        self.version = store.state.version
        self.reads = set()
        self.writes = {}
        self.scans = set()
        self.status = "active"
        self.savepoints = {}

    def _check(self):
        if self.status != "active":
            raise RuntimeError("Transaction is finished")

    def get(self, key, default=None):
        self._check()
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
            return default if value is DELETED else value
        return self.snapshot.get(key, default)

    def set(self, key, value):
        self._check()
        self.writes[key] = value

    def delete(self, key):
        self._check()
        self.writes[key] = DELETED

    def scan(self, prefix=""):
        self._check()
        self.scans.add(prefix)
        data = dict(self.snapshot)
        for key, value in self.writes.items():
            if value is DELETED:
                data.pop(key, None)
            else:
                data[key] = value
        return sorted((key,value) for key,value in data.items() if key.startswith(prefix))

    def savepoint(self, name):
        self._check()
        if not isinstance(name, str) or not name:
            raise ValueError("Invalid savepoint name")
        self.savepoints[name] = dict(self.writes)

    def rollback_to(self, name):
        self._check()
        if not isinstance(name, str) or not name:
            raise ValueError("Invalid savepoint name")
        if name not in self.savepoints:
            raise KeyError(name)
        self.writes = dict(self.savepoints[name])
        names = list(self.savepoints)
        for later in names[names.index(name) + 1:]:
            del self.savepoints[later]

    def release(self, name):
        self._check()
        if not isinstance(name, str) or not name:
            raise ValueError("Invalid savepoint name")
        if name not in self.savepoints:
            raise KeyError(name)
        del self.savepoints[name]

    def commit(self):
        self._check()
        with self.store.lock:
            state = self.store.state
            changed = {key for key, version in state.versions.items() if version > self.version}
            conflict = bool(changed.intersection(self.reads | set(self.writes)))
            if not conflict:
                conflict = any(key.startswith(prefix) for key in changed for prefix in self.scans)
            if conflict:
                self.status = "aborted"
                raise ConflictError("Transaction conflict")
            if self.writes:
                state.version += 1
                for key, value in self.writes.items():
                    if value is DELETED:
                        state.data.pop(key, None)
                    else:
                        state.data[key] = value
                    state.versions[key] = state.version
            self.status = "committed"
            return True

    def rollback(self):
        if self.status in ("rolled_back","aborted"):
            return
        self._check()
        self.status = "rolled_back"

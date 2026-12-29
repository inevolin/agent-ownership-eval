from .errors import ConflictError

DELETED = object()


class Transaction:
    def __init__(self, store):
        self.store = store
        self.snapshot = dict(store.state.data)
        self.snapshot_version = store.state.version
        self.writes = {}
        self.reads = set()
        self.scans = []
        self.savepoints = {}
        self.savepoint_order = []
        self.status = "active"

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def _check_key(self, key):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

    def get(self, key, default=None):
        self._ensure_active()
        self._check_key(key)
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
            return default if value is DELETED else value
        return self.snapshot.get(key, default)

    def set(self, key, value):
        self._ensure_active()
        self._check_key(key)
        self.writes[key] = value

    def delete(self, key):
        self._ensure_active()
        self._check_key(key)
        self.writes[key] = DELETED

    def scan(self, prefix=""):
        self._ensure_active()
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        self.scans.append(prefix)
        visible = {}
        for key, value in self.snapshot.items():
            if key.startswith(prefix):
                visible[key] = value
        for key, value in self.writes.items():
            if key.startswith(prefix):
                if value is DELETED:
                    visible.pop(key, None)
                else:
                    visible[key] = value
        return sorted(visible.items())

    def _check_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        self._ensure_active()
        self._check_savepoint_name(name)
        if name not in self.savepoints:
            self.savepoint_order.append(name)
        self.savepoints[name] = dict(self.writes)

    def rollback_to(self, name):
        self._ensure_active()
        self._check_savepoint_name(name)
        if name not in self.savepoints:
            raise KeyError(name)
        self.writes = dict(self.savepoints[name])
        index = self.savepoint_order.index(name)
        for later in self.savepoint_order[index + 1 :]:
            del self.savepoints[later]
        self.savepoint_order = self.savepoint_order[: index + 1]

    def release(self, name):
        self._ensure_active()
        self._check_savepoint_name(name)
        if name not in self.savepoints:
            raise KeyError(name)
        del self.savepoints[name]
        self.savepoint_order.remove(name)

    def commit(self):
        self._ensure_active()
        with self.store.lock:
            state = self.store.state
            conflict_keys = self.reads | self.writes.keys()
            for key in conflict_keys:
                if state.versions.get(key, 0) > self.snapshot_version:
                    self.status = "aborted"
                    raise ConflictError(f"conflict on {key!r}")
            if self.scans:
                for key, version in state.versions.items():
                    if version <= self.snapshot_version:
                        continue
                    if any(key.startswith(prefix) for prefix in self.scans):
                        self.status = "aborted"
                        raise ConflictError(f"conflict on scan range for {key!r}")
            if self.writes:
                state.version += 1
                version = state.version
                new_data = dict(state.data)
                for key, value in self.writes.items():
                    if value is DELETED:
                        new_data.pop(key, None)
                    else:
                        new_data[key] = value
                    state.versions[key] = version
                state.data = new_data
            self.status = "committed"
            return True

    def rollback(self):
        if self.status in ("rolled_back", "aborted"):
            return
        if self.status != "active":
            raise RuntimeError("transaction is finished")
        self.status = "rolled_back"

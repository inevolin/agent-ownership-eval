from .errors import ConflictError

DELETED = object()


class Transaction:
    def __init__(self, store):
        self.store = store
        self.writes = {}
        self.reads = set()
        self.scans = []
        self.savepoints = {}
        self.savepoint_order = []
        self.status = "active"
        self.snapshot = dict(store.state.data)
        self.snapshot_version = store.state.version

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        self._ensure_active()
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
            return default if value is DELETED else value
        return self.snapshot.get(key, default)

    def set(self, key, value):
        self._ensure_active()
        self.writes[key] = value

    def delete(self, key):
        self._ensure_active()
        self.writes[key] = DELETED

    def scan(self, prefix=""):
        self._ensure_active()
        self.scans.append(prefix)
        merged = {
            k: v for k, v in self.snapshot.items() if k.startswith(prefix)
        }
        for key, value in self.writes.items():
            if not key.startswith(prefix):
                continue
            if value is DELETED:
                merged.pop(key, None)
            else:
                merged[key] = value
        return sorted(merged.items())

    def _validate_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        self._ensure_active()
        self._validate_savepoint_name(name)
        self.savepoints[name] = dict(self.writes)
        if name not in self.savepoint_order:
            self.savepoint_order.append(name)

    def rollback_to(self, name):
        self._ensure_active()
        self._validate_savepoint_name(name)
        if name not in self.savepoints:
            raise KeyError(name)
        self.writes = dict(self.savepoints[name])
        index = self.savepoint_order.index(name)
        for later in self.savepoint_order[index + 1 :]:
            del self.savepoints[later]
        del self.savepoint_order[index + 1 :]

    def release(self, name):
        self._ensure_active()
        self._validate_savepoint_name(name)
        if name not in self.savepoints:
            raise KeyError(name)
        del self.savepoints[name]
        self.savepoint_order.remove(name)

    def commit(self):
        self._ensure_active()
        with self.store.lock:
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            state = self.store.state
            conflict = False
            for key in self.reads:
                if state.versions.get(key, 0) > self.snapshot_version:
                    conflict = True
                    break
            if not conflict:
                for key in self.writes:
                    if state.versions.get(key, 0) > self.snapshot_version:
                        conflict = True
                        break
            if not conflict and self.scans:
                for ver, key in state.changes:
                    if ver <= self.snapshot_version:
                        continue
                    if any(key.startswith(prefix) for prefix in self.scans):
                        conflict = True
                        break
            if conflict:
                self.status = "aborted"
                raise ConflictError()
            if self.writes:
                state.version += 1
                version = state.version
                for key, value in self.writes.items():
                    if value is DELETED:
                        state.data.pop(key, None)
                    else:
                        state.data[key] = value
                    state.versions[key] = version
                    state.changes.append((version, key))
            self.status = "committed"
            return True

    def rollback(self):
        if self.status in ("rolled_back", "aborted"):
            return
        if self.status != "active":
            raise RuntimeError("transaction is finished")
        self.status = "rolled_back"

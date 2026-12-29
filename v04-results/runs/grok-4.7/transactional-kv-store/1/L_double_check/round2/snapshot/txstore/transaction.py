from .errors import ConflictError

DELETED = object()


class Transaction:
    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.reads = set()
        self.scans = []
        self.savepoints = []
        self.status = "active"

    def get(self, key, default=None):
        self._check_active()
        self._check_key(key)
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
            return default if value is DELETED else value
        if key in self.snapshot:
            return self.snapshot[key]
        return default

    def set(self, key, value):
        self._check_active()
        self._check_key(key)
        self.writes[key] = value

    def delete(self, key):
        self._check_active()
        self._check_key(key)
        self.writes[key] = DELETED

    def scan(self, prefix=""):
        self._check_active()
        self._check_key(prefix)
        self.scans.append(prefix)
        merged = {
            key: value
            for key, value in self.snapshot.items()
            if key.startswith(prefix)
        }
        for key, value in self.writes.items():
            if not key.startswith(prefix):
                continue
            if value is DELETED:
                merged.pop(key, None)
            else:
                merged[key] = value
        return sorted(merged.items())

    def commit(self):
        with self.store.lock:
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            state = self.store.state
            if self._has_conflict(state):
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
            self.status = "committed"
            return True

    def rollback(self):
        with self.store.lock:
            if self.status in ("rolled_back", "aborted"):
                return
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            self.status = "rolled_back"

    def savepoint(self, name):
        self._check_active()
        self._check_savepoint_name(name)
        saved = dict(self.writes)
        for i, (existing, _) in enumerate(self.savepoints):
            if existing == name:
                self.savepoints[i] = (name, saved)
                return
        self.savepoints.append((name, saved))

    def rollback_to(self, name):
        self._check_active()
        self._check_savepoint_name(name)
        for i, (existing, writes) in enumerate(self.savepoints):
            if existing == name:
                self.writes = dict(writes)
                del self.savepoints[i + 1 :]
                return
        raise KeyError(name)

    def release(self, name):
        self._check_active()
        self._check_savepoint_name(name)
        for i, (existing, _) in enumerate(self.savepoints):
            if existing == name:
                del self.savepoints[i]
                return
        raise KeyError(name)

    def _has_conflict(self, state):
        snapshot_version = self.snapshot_version
        versions = state.versions
        for key in self.reads:
            if versions.get(key, 0) > snapshot_version:
                return True
        for key in self.writes:
            if versions.get(key, 0) > snapshot_version:
                return True
        if self.scans:
            for key, version in versions.items():
                if version <= snapshot_version:
                    continue
                if any(key.startswith(prefix) for prefix in self.scans):
                    return True
        return False

    def _check_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    @staticmethod
    def _check_key(key):
        if not isinstance(key, str):
            raise TypeError("keys must be strings")

    @staticmethod
    def _check_savepoint_name(name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

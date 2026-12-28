from .errors import ConflictError

DELETED = object()


class Transaction:
    def __init__(self, store, snap_data, snap_versions):
        self.store = store
        self.snap_data = snap_data
        self.snap_versions = snap_versions
        self.writes = {}
        self.reads = set()
        self.scans = set()
        self.savepoints = []
        self.status = "active"

    def _check_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is not active")

    def _validate_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        with self.store.lock:
            self._check_active()
            self._validate_savepoint_name(name)
            snapshot = dict(self.writes)
            for i, (existing, _) in enumerate(self.savepoints):
                if existing == name:
                    self.savepoints[i] = (name, snapshot)
                    return
            self.savepoints.append((name, snapshot))

    def rollback_to(self, name):
        with self.store.lock:
            self._check_active()
            self._validate_savepoint_name(name)
            for i, (existing, writes) in enumerate(self.savepoints):
                if existing == name:
                    self.writes = dict(writes)
                    del self.savepoints[i + 1 :]
                    return
            raise KeyError(name)

    def release(self, name):
        with self.store.lock:
            self._check_active()
            self._validate_savepoint_name(name)
            for i, (existing, _) in enumerate(self.savepoints):
                if existing == name:
                    del self.savepoints[i]
                    return
            raise KeyError(name)

    def get(self, key, default=None):
        with self.store.lock:
            self._check_active()
            self.reads.add(key)
            if key in self.writes:
                value = self.writes[key]
                return default if value is DELETED else value
            if key in self.snap_data:
                return self.snap_data[key]
            return default

    def set(self, key, value):
        with self.store.lock:
            self._check_active()
            self.writes[key] = value

    def delete(self, key):
        with self.store.lock:
            self._check_active()
            self.writes[key] = DELETED

    def scan(self, prefix=""):
        with self.store.lock:
            self._check_active()
            self.scans.add(prefix)
            visible = {}
            for key, value in self.snap_data.items():
                if key.startswith(prefix):
                    visible[key] = value
            for key, value in self.writes.items():
                if not key.startswith(prefix):
                    continue
                if value is DELETED:
                    visible.pop(key, None)
                else:
                    visible[key] = value
            return sorted(visible.items())

    def _conflicts(self):
        versions = self.store.state.versions

        def changed(key):
            return versions.get(key, 0) != self.snap_versions.get(key, 0)

        for key in self.reads:
            if changed(key):
                return True
        for key in self.writes:
            if changed(key):
                return True
        if not self.scans:
            return False

        candidates = set(versions)
        candidates.update(self.snap_versions)
        for key in candidates:
            if not changed(key):
                continue
            for prefix in self.scans:
                if key.startswith(prefix):
                    return True
        return False

    def commit(self):
        with self.store.lock:
            self._check_active()
            if self._conflicts():
                self.status = "aborted"
                raise ConflictError()
            data = self.store.state.data
            versions = self.store.state.versions
            for key, value in self.writes.items():
                versions[key] = versions.get(key, 0) + 1
                if value is DELETED:
                    data.pop(key, None)
                else:
                    data[key] = value
            self.status = "committed"
            return True

    def rollback(self):
        with self.store.lock:
            if self.status in ("rolled_back", "aborted"):
                return
            if self.status != "active":
                raise RuntimeError("transaction is not active")
            self.status = "rolled_back"

from .errors import ConflictError

DELETED = object()


class Transaction:
    def __init__(self, store):
        # Caller (Store.begin) holds the store lock so the snapshot is consistent.
        self.store = store
        self.writes = {}
        self.reads = set()
        self.scan_prefixes = set()
        # Ordered savepoints: later entries were created after earlier ones.
        # Re-saving a name drops the previous entry and appends a new one.
        self.savepoints = []
        self.status = "active"
        self.snapshot_version = store.state.version
        self.snapshot = dict(store.state.data)

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError(f"transaction is {self.status}")

    def get(self, key, default=None):
        with self.store.lock:
            self._ensure_active()
            if key in self.writes:
                value = self.writes[key]
                return default if value is DELETED else value
            self.reads.add(key)
            return self.snapshot.get(key, default)

    def set(self, key, value):
        with self.store.lock:
            self._ensure_active()
            self.writes[key] = value

    def delete(self, key):
        with self.store.lock:
            self._ensure_active()
            self.writes[key] = DELETED

    def scan(self, prefix=""):
        with self.store.lock:
            self._ensure_active()
            self.scan_prefixes.add(prefix)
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

    def _check_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def _find_savepoint(self, name):
        for index, (saved_name, _) in enumerate(self.savepoints):
            if saved_name == name:
                return index
        raise KeyError(name)

    def savepoint(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            self.savepoints = [
                (saved_name, writes)
                for saved_name, writes in self.savepoints
                if saved_name != name
            ]
            self.savepoints.append((name, dict(self.writes)))

    def rollback_to(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            index = self._find_savepoint(name)
            _, writes = self.savepoints[index]
            # Restore a copy so later local writes do not mutate the savepoint.
            # Reads and scans stay: they still participate in conflict detection.
            self.writes = dict(writes)
            del self.savepoints[index + 1 :]

    def release(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            index = self._find_savepoint(name)
            del self.savepoints[index]

    def _changed_since_snapshot(self, key):
        return self.store.state.versions.get(key, 0) > self.snapshot_version

    def _validate(self):
        for key in self.reads:
            if self._changed_since_snapshot(key):
                raise ConflictError(f"read conflict on {key!r}")
        for key in self.writes:
            if self._changed_since_snapshot(key):
                raise ConflictError(f"write conflict on {key!r}")
        if not self.scan_prefixes:
            return
        for key, version in self.store.state.versions.items():
            if version <= self.snapshot_version:
                continue
            if any(key.startswith(prefix) for prefix in self.scan_prefixes):
                raise ConflictError(f"scan conflict on {key!r}")

    def _apply(self):
        state = self.store.state
        state.version += 1
        version = state.version
        for key, value in self.writes.items():
            if value is DELETED:
                state.data.pop(key, None)
            else:
                state.data[key] = value
            # Record the write even when the value is unchanged or the key was
            # already absent so later transactions can detect the conflict.
            state.versions[key] = version

    def commit(self):
        with self.store.lock:
            self._ensure_active()
            try:
                self._validate()
            except ConflictError:
                self.status = "aborted"
                raise
            if self.writes:
                self._apply()
            self.status = "committed"
            return True

    def rollback(self):
        with self.store.lock:
            if self.status in ("rolled_back", "aborted"):
                return
            if self.status != "active":
                raise RuntimeError(f"transaction is {self.status}")
            self.status = "rolled_back"

from .errors import ConflictError

# Distinguishes a deleted key from a stored value of None.
DELETED = object()


def _check_key(key):
    if not isinstance(key, str):
        raise TypeError("key must be a string")


def _check_value(value):
    if value is None or isinstance(value, (str, bool, int, float)):
        return
    raise TypeError("value must be a string, number, boolean, or None")


class Transaction:
    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.reads = set()
        self.scan_prefixes = []
        # Insertion-ordered map of savepoint name -> copy of local writes.
        # Replacing a name updates that snapshot in place and keeps its position,
        # so rollback_to still discards only savepoints created after it.
        self.savepoints = {}
        self.status = "active"

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        with self.store.lock:
            self._ensure_active()
            _check_key(key)
            if key in self.writes:
                value = self.writes[key]
                return default if value is DELETED else value
            self.reads.add(key)
            if key in self.snapshot:
                return self.snapshot[key]
            return default

    def set(self, key, value):
        with self.store.lock:
            self._ensure_active()
            _check_key(key)
            _check_value(value)
            self.writes[key] = value

    def delete(self, key):
        with self.store.lock:
            self._ensure_active()
            _check_key(key)
            self.writes[key] = DELETED

    def scan(self, prefix=""):
        with self.store.lock:
            self._ensure_active()
            _check_key(prefix)
            self.scan_prefixes.append(prefix)
            visible = dict(self.snapshot)
            for key, value in self.writes.items():
                if value is DELETED:
                    visible.pop(key, None)
                else:
                    visible[key] = value
            return sorted(
                (key, value)
                for key, value in visible.items()
                if key.startswith(prefix)
            )

    def _check_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            self.savepoints[name] = dict(self.writes)

    def rollback_to(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            if name not in self.savepoints:
                raise KeyError(name)
            # Restore writes only. Reads and scans already performed still
            # participate in conflict detection, and the snapshot is unchanged.
            self.writes = dict(self.savepoints[name])
            names = list(self.savepoints)
            for later in names[names.index(name) + 1:]:
                del self.savepoints[later]

    def release(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            if name not in self.savepoints:
                raise KeyError(name)
            del self.savepoints[name]

    def _conflicts(self):
        versions = self.store.state.versions
        snapshot_version = self.snapshot_version
        watched = self.reads | set(self.writes)
        for key in watched:
            if versions.get(key, 0) > snapshot_version:
                return True
        if not self.scan_prefixes:
            return False
        for key, version in versions.items():
            if version <= snapshot_version:
                continue
            for prefix in self.scan_prefixes:
                if key.startswith(prefix):
                    return True
        return False

    def _apply(self):
        if not self.writes:
            return
        state = self.store.state
        data = dict(state.data)
        versions = dict(state.versions)
        version = state.version + 1
        for key, value in self.writes.items():
            if value is DELETED:
                data.pop(key, None)
            else:
                data[key] = value
            versions[key] = version
        state.data = data
        state.versions = versions
        state.version = version

    def commit(self):
        with self.store.lock:
            self._ensure_active()
            if self._conflicts():
                self.status = "aborted"
                raise ConflictError("transaction conflict")
            self._apply()
            self.status = "committed"
            return True

    def rollback(self):
        with self.store.lock:
            if self.status in ("rolled_back", "aborted"):
                return
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            self.status = "rolled_back"

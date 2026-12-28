import threading

from .errors import ConflictError

_DELETED = object()


def _check_key(key):
    if not isinstance(key, str):
        raise TypeError("key must be a string")


def _check_value(value):
    if value is None or isinstance(value, (str, bool, int, float)):
        return
    raise TypeError("value must be a string, number, boolean, or None")


def _check_savepoint_name(name):
    if not isinstance(name, str) or name == "":
        raise ValueError("savepoint name must be a nonempty string")


class Transaction:
    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.reads = set()
        self.scan_prefixes = set()
        self.savepoints = []
        self.status = "active"
        self._lock = threading.Lock()

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        with self._lock:
            self._ensure_active()
            _check_key(key)
            self.reads.add(key)
            if key in self.writes:
                value = self.writes[key]
                return default if value is _DELETED else value
            return self.snapshot.get(key, default)

    def set(self, key, value):
        with self._lock:
            self._ensure_active()
            _check_key(key)
            _check_value(value)
            self.writes[key] = value

    def delete(self, key):
        with self._lock:
            self._ensure_active()
            _check_key(key)
            self.writes[key] = _DELETED

    def scan(self, prefix=""):
        with self._lock:
            self._ensure_active()
            _check_key(prefix)
            self.scan_prefixes.add(prefix)
            merged = dict(self.snapshot)
            for key, value in self.writes.items():
                if value is _DELETED:
                    merged.pop(key, None)
                else:
                    merged[key] = value
            return sorted(
                (key, value)
                for key, value in merged.items()
                if key.startswith(prefix)
            )

    def savepoint(self, name):
        with self._lock:
            self._ensure_active()
            _check_savepoint_name(name)
            self.savepoints = [(n, writes) for n, writes in self.savepoints if n != name]
            self.savepoints.append((name, dict(self.writes)))

    def rollback_to(self, name):
        with self._lock:
            self._ensure_active()
            _check_savepoint_name(name)
            for index, (saved_name, writes) in enumerate(self.savepoints):
                if saved_name == name:
                    self.writes = dict(writes)
                    del self.savepoints[index + 1 :]
                    return
            raise KeyError(name)

    def release(self, name):
        with self._lock:
            self._ensure_active()
            _check_savepoint_name(name)
            for index, (saved_name, _writes) in enumerate(self.savepoints):
                if saved_name == name:
                    del self.savepoints[index]
                    return
            raise KeyError(name)

    def commit(self):
        with self._lock:
            self._ensure_active()
            with self.store.lock:
                if self._has_conflict():
                    self.status = "aborted"
                    raise ConflictError("transaction conflict")
                self._apply()
                self.status = "committed"
                return True

    def rollback(self):
        with self._lock:
            if self.status == "active":
                self.status = "rolled_back"
            elif self.status in ("rolled_back", "aborted"):
                return
            else:
                raise RuntimeError("transaction is finished")

    def _has_conflict(self):
        versions = self.store.state.versions
        snapshot_version = self.snapshot_version
        for key in self.reads:
            if versions.get(key, 0) > snapshot_version:
                return True
        for key in self.writes:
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
        state.version += 1
        version = state.version
        for key, value in self.writes.items():
            if value is _DELETED:
                state.data.pop(key, None)
            else:
                state.data[key] = value
            state.versions[key] = version

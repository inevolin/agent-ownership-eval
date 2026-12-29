from .errors import ConflictError

_DELETED = object()


def _require_str_key(key):
    if not isinstance(key, str):
        raise TypeError("keys must be strings")


def _require_value(value):
    if value is None or isinstance(value, (str, bool, int, float)):
        return
    raise TypeError("values must be strings, numbers, booleans, or None")


class Transaction:
    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.reads = set()
        self.scan_prefixes = set()
        self.status = "active"
        # Ordered savepoints: name -> copy of local writes at that point.
        self._savepoints = {}
        self._savepoint_order = []

    def _require_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        self._ensure_active()
        self._require_savepoint_name(name)
        if name not in self._savepoints:
            self._savepoint_order.append(name)
        self._savepoints[name] = dict(self.writes)

    def rollback_to(self, name):
        self._ensure_active()
        self._require_savepoint_name(name)
        if name not in self._savepoints:
            raise KeyError(name)
        self.writes = dict(self._savepoints[name])
        index = self._savepoint_order.index(name)
        for later in self._savepoint_order[index + 1 :]:
            del self._savepoints[later]
        del self._savepoint_order[index + 1 :]

    def release(self, name):
        self._ensure_active()
        self._require_savepoint_name(name)
        if name not in self._savepoints:
            raise KeyError(name)
        del self._savepoints[name]
        self._savepoint_order.remove(name)

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        self._ensure_active()
        _require_str_key(key)
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
            return default if value is _DELETED else value
        return self.snapshot.get(key, default)

    def set(self, key, value):
        self._ensure_active()
        _require_str_key(key)
        _require_value(value)
        self.writes[key] = value

    def delete(self, key):
        self._ensure_active()
        _require_str_key(key)
        self.writes[key] = _DELETED

    def scan(self, prefix=""):
        self._ensure_active()
        _require_str_key(prefix)
        self.scan_prefixes.add(prefix)
        visible = {
            key: value
            for key, value in self.snapshot.items()
            if key.startswith(prefix)
        }
        for key, value in self.writes.items():
            if not key.startswith(prefix):
                continue
            if value is _DELETED:
                visible.pop(key, None)
            else:
                visible[key] = value
        return sorted(visible.items())

    def commit(self):
        with self.store.lock:
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            state = self.store.state
            if self._has_conflict(state):
                self.status = "aborted"
                raise ConflictError("transaction conflict")
            if self.writes:
                state.version += 1
                version = state.version
                for key, value in self.writes.items():
                    if value is _DELETED:
                        state.data.pop(key, None)
                    else:
                        state.data[key] = value
                    # Keep a version even when deleting a missing key so later
                    # readers and scans observe the write.
                    state.versions[key] = version
            self.status = "committed"
            return True

    def _has_conflict(self, state):
        snap = self.snapshot_version

        def changed(key):
            return state.versions.get(key, 0) > snap

        if any(changed(key) for key in self.reads):
            return True
        if any(changed(key) for key in self.writes):
            return True
        if not self.scan_prefixes:
            return False
        for key, version in state.versions.items():
            if version <= snap:
                continue
            if any(key.startswith(prefix) for prefix in self.scan_prefixes):
                return True
        return False

    def rollback(self):
        with self.store.lock:
            if self.status in ("rolled_back", "aborted"):
                return
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            self.status = "rolled_back"

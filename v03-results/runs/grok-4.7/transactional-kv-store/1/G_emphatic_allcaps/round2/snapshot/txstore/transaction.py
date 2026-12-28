from .errors import ConflictError

_DELETED = object()


def _check_key(key):
    if not isinstance(key, str):
        raise TypeError("keys must be strings")


class Transaction:
    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.reads = set()
        self.scans = []
        self.savepoints = {}
        self.savepoint_order = []
        self.status = "active"

    def _check_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        self._ensure_active()
        self._check_savepoint_name(name)
        self.savepoints[name] = dict(self.writes)
        if name not in self.savepoint_order:
            self.savepoint_order.append(name)

    def rollback_to(self, name):
        self._ensure_active()
        self._check_savepoint_name(name)
        if name not in self.savepoints:
            raise KeyError(name)
        self.writes = dict(self.savepoints[name])
        index = self.savepoint_order.index(name)
        for later in self.savepoint_order[index + 1 :]:
            del self.savepoints[later]
        del self.savepoint_order[index + 1 :]

    def release(self, name):
        self._ensure_active()
        self._check_savepoint_name(name)
        if name not in self.savepoints:
            raise KeyError(name)
        del self.savepoints[name]
        self.savepoint_order.remove(name)

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        self._ensure_active()
        _check_key(key)
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
            return default if value is _DELETED else value
        return self.snapshot.get(key, default)

    def set(self, key, value):
        self._ensure_active()
        _check_key(key)
        self.writes[key] = value

    def delete(self, key):
        self._ensure_active()
        _check_key(key)
        self.writes[key] = _DELETED

    def scan(self, prefix=""):
        self._ensure_active()
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        self.scans.append(prefix)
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
            if self._has_conflict():
                self.status = "aborted"
                raise ConflictError("transaction conflict")
            if self.writes:
                state = self.store.state
                state.version += 1
                version = state.version
                for key, value in self.writes.items():
                    state.versions[key] = version
                    if value is _DELETED:
                        state.data.pop(key, None)
                    else:
                        state.data[key] = value
            self.status = "committed"
            return True

    def _has_conflict(self):
        versions = self.store.state.versions
        snapshot_version = self.snapshot_version
        for key in self.reads:
            if versions.get(key, 0) > snapshot_version:
                return True
        for key in self.writes:
            if versions.get(key, 0) > snapshot_version:
                return True
        if not self.scans:
            return False
        for key, version in versions.items():
            if version <= snapshot_version:
                continue
            if any(key.startswith(prefix) for prefix in self.scans):
                return True
        return False

    def rollback(self):
        with self.store.lock:
            if self.status == "active":
                self.status = "rolled_back"
            elif self.status == "committed":
                raise RuntimeError("transaction is finished")
            # already rolled back or aborted by a failed commit

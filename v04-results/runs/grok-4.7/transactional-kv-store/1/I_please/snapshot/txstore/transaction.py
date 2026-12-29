from .errors import ConflictError

_DELETED = object()
_MISSING = object()


def _same_value(left, right):
    if left is _MISSING or right is _MISSING:
        return left is right
    return type(left) is type(right) and left == right


class Transaction:
    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.read_set = set()
        self.scan_prefixes = set()
        self.status = "active"

    def _require_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is not active")

    def get(self, key, default=None):
        self._require_active()
        if key in self.writes:
            value = self.writes[key]
            return default if value is _DELETED else value
        self.read_set.add(key)
        return self.snapshot.get(key, default)

    def set(self, key, value):
        self._require_active()
        self.writes[key] = value

    def delete(self, key):
        self._require_active()
        self.writes[key] = _DELETED

    def scan(self, prefix=""):
        self._require_active()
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
                raise RuntimeError("transaction is not active")
            state = self.store.state
            if self._has_conflict(state):
                self.status = "aborted"
                raise ConflictError("transaction conflict")
            changed = []
            for key, value in self.writes.items():
                new_value = _MISSING if value is _DELETED else value
                old_value = state.data[key] if key in state.data else _MISSING
                if not _same_value(old_value, new_value):
                    changed.append((key, value))
            if changed:
                state.version += 1
                version = state.version
                for key, value in changed:
                    state.versions[key] = version
                    if value is _DELETED:
                        state.data.pop(key, None)
                    else:
                        state.data[key] = value
            self.status = "committed"
            return True

    def _has_conflict(self, state):
        watched = self.read_set.union(self.writes)
        for key in watched:
            if state.versions.get(key, 0) > self.snapshot_version:
                return True
        if not self.scan_prefixes:
            return False
        for key, version in state.versions.items():
            if version <= self.snapshot_version:
                continue
            for prefix in self.scan_prefixes:
                if key.startswith(prefix):
                    return True
        return False

    def rollback(self):
        with self.store.lock:
            if self.status == "active":
                self.status = "rolled_back"
            elif self.status in ("rolled_back", "aborted"):
                return
            else:
                raise RuntimeError("transaction is not active")

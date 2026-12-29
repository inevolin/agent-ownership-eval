import numbers

from .errors import ConflictError

DELETED = object()


def _check_key(key):
    if not isinstance(key, str):
        raise TypeError("keys must be strings")


def _check_value(value):
    if value is None or isinstance(value, str) or isinstance(value, bool):
        return
    if isinstance(value, numbers.Number):
        return
    raise TypeError("values must be immutable strings, numbers, booleans, or None")


class Transaction:
    def __init__(self, store):
        self.store = store
        self.writes = {}
        self.reads = set()
        self.scan_prefixes = set()
        self.savepoints = {}
        self.savepoint_order = []
        self.status = "active"
        with store.lock:
            self.snapshot = dict(store.state.data)
            self.snapshot_version = store.state.version

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        _check_key(key)
        with self.store.lock:
            self._ensure_active()
            if key in self.writes:
                value = self.writes[key]
                return default if value is DELETED else value
            self.reads.add(key)
            if key in self.snapshot:
                return self.snapshot[key]
            return default

    def set(self, key, value):
        _check_key(key)
        _check_value(value)
        with self.store.lock:
            self._ensure_active()
            self.writes[key] = value

    def delete(self, key):
        _check_key(key)
        with self.store.lock:
            self._ensure_active()
            self.writes[key] = DELETED

    def scan(self, prefix=""):
        _check_key(prefix)
        with self.store.lock:
            self._ensure_active()
            self.scan_prefixes.add(prefix)
            merged = dict(self.snapshot)
            for key, value in self.writes.items():
                if value is DELETED:
                    merged.pop(key, None)
                else:
                    merged[key] = value
            return sorted(
                (key, value)
                for key, value in merged.items()
                if key.startswith(prefix)
            )

    def _has_conflict(self):
        write_keys = set(self.writes)
        for version, keys in self.store.state.change_log:
            if version <= self.snapshot_version:
                continue
            if keys & self.reads or keys & write_keys:
                return True
            for prefix in self.scan_prefixes:
                if any(key.startswith(prefix) for key in keys):
                    return True
        return False

    def commit(self):
        with self.store.lock:
            self._ensure_active()
            if self._has_conflict():
                self.status = "aborted"
                raise ConflictError("transaction conflicted with a concurrent commit")
            if self.writes:
                state = self.store.state
                state.version += 1
                for key, value in self.writes.items():
                    if value is DELETED:
                        state.data.pop(key, None)
                    else:
                        state.data[key] = value
                state.change_log.append((state.version, frozenset(self.writes)))
            self.status = "committed"
            return True

    def rollback(self):
        with self.store.lock:
            if self.status in ("rolled_back", "aborted"):
                return
            if self.status != "active":
                raise RuntimeError("transaction is finished")
            self.status = "rolled_back"

    def _check_savepoint_name(self, name):
        if not isinstance(name, str) or name == "":
            raise ValueError("savepoint name must be a nonempty string")

    def savepoint(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            self.savepoints[name] = dict(self.writes)
            if name not in self.savepoint_order:
                self.savepoint_order.append(name)

    def rollback_to(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            if name not in self.savepoints:
                raise KeyError(name)
            index = self.savepoint_order.index(name)
            for later in self.savepoint_order[index + 1 :]:
                del self.savepoints[later]
            self.savepoint_order = self.savepoint_order[: index + 1]
            self.writes = dict(self.savepoints[name])

    def release(self, name):
        with self.store.lock:
            self._ensure_active()
            self._check_savepoint_name(name)
            if name not in self.savepoints:
                raise KeyError(name)
            del self.savepoints[name]
            self.savepoint_order.remove(name)

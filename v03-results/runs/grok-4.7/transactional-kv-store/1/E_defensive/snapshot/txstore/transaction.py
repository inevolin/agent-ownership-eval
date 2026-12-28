from .errors import ConflictError

# Sentinel for a delete in the local write buffer. Distinct from None, which
# is a valid stored value.
DELETED = object()

_ALLOWED_VALUE_TYPES = (str, int, float, bool, type(None))


def _validate_key(key):
    """Keys must be strings. Other types are rejected before they touch state."""
    if not isinstance(key, str):
        raise TypeError("key must be a string")


def _validate_value(value):
    """Values are immutable strings, numbers, booleans, or None.

    bool is checked explicitly even though it is a subclass of int so the
    accepted set stays obvious. Containers and other objects are rejected.
    """
    if not isinstance(value, _ALLOWED_VALUE_TYPES):
        raise TypeError("value must be a str, number, bool, or None")


class Transaction:
    """Optimistic transaction over a consistent snapshot of a Store.

    Reads and scans are validated at commit time. A commit succeeds only if
    every key this transaction read or wrote is unchanged since the snapshot,
    and no key matching a scan prefix was inserted, updated, or deleted by a
    later commit. That is the serializability rule required by the store.
    """

    def __init__(self, store, snapshot, snapshot_version):
        self.store = store
        self.snapshot = snapshot
        self.snapshot_version = snapshot_version
        self.writes = {}
        self.reads = set()
        self.scan_prefixes = []
        self.status = "active"

    def _ensure_active(self):
        if self.status != "active":
            raise RuntimeError("transaction is finished")

    def get(self, key, default=None):
        """Return the transaction's latest view of ``key``.

        Own writes win over the snapshot. A local delete yields ``default``.
        ``None`` is a real value and is not replaced by ``default``. A missing
        key is still recorded as a read so a later insert conflicts.
        """
        _validate_key(key)
        with self.store.lock:
            self._ensure_active()
            self.reads.add(key)
            if key in self.writes:
                value = self.writes[key]
                return default if value is DELETED else value
            return self.snapshot.get(key, default)

    def set(self, key, value):
        """Buffer a write. Equal values still count as writes."""
        _validate_key(key)
        _validate_value(value)
        with self.store.lock:
            self._ensure_active()
            self.writes[key] = value

    def delete(self, key):
        """Buffer a delete. Deleting a missing key still counts as a write."""
        _validate_key(key)
        with self.store.lock:
            self._ensure_active()
            self.writes[key] = DELETED

    def scan(self, prefix=""):
        """Return sorted ``(key, value)`` pairs visible to this transaction.

        The result merges the snapshot with local writes. Recording ``prefix``
        makes a later commit fail if any matching key changed after the
        snapshot, including insertion of a key that was absent.
        """
        _validate_key(prefix)
        with self.store.lock:
            self._ensure_active()
            self.scan_prefixes.append(prefix)
            visible = {}
            for key, value in self.snapshot.items():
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

    def _has_conflict(self):
        """True if a committed transaction invalidated this snapshot.

        Checked under the store lock. A key conflicts when its committed
        version is newer than the snapshot. A scan conflicts when any key
        written after the snapshot matches a recorded prefix.
        """
        state = self.store.state
        watched = self.reads | set(self.writes)
        for key in watched:
            if state.versions.get(key, 0) > self.snapshot_version:
                return True
        if not self.scan_prefixes:
            return False
        for version in range(self.snapshot_version + 1, state.version + 1):
            for key in state.history.get(version, ()):
                for prefix in self.scan_prefixes:
                    if key.startswith(prefix):
                        return True
        return False

    def _apply(self):
        """Install buffered writes and publish them for later conflict checks.

        Version is bumped even when the new value equals the old one and when
        a delete removes nothing, because both still count as writes.
        """
        state = self.store.state
        new_version = state.version + 1
        written = set(self.writes)
        for key, value in self.writes.items():
            if value is DELETED:
                state.data.pop(key, None)
            else:
                state.data[key] = value
            state.versions[key] = new_version
        state.version = new_version
        state.history[new_version] = written

    def commit(self):
        """Commit atomically. Return True, or raise ConflictError and abort.

        Nothing is published if validation fails. A finished transaction
        cannot be committed again.
        """
        with self.store.lock:
            self._ensure_active()
            if self._has_conflict():
                self.status = "aborted"
                raise ConflictError("transaction conflicted with a later commit")
            if self.writes:
                self._apply()
            self.status = "committed"
            return True

    def rollback(self):
        """Abort an active transaction. Repeat calls after abort are no-ops.

        Rolling back a committed transaction is not allowed.
        """
        with self.store.lock:
            if self.status == "active":
                self.status = "rolled_back"
                return
            if self.status in ("rolled_back", "aborted"):
                return
            raise RuntimeError("transaction is finished")

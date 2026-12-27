import threading
from .wal import Wal
from .recovery import recover
from .checkpoint import write_checkpoint
from .transaction import Transaction
from .indexes import check_unique
from .errors import ConflictError
from .codec import clone

class Database:
    def __init__(self, wal=None):
        self.wal = wal if wal is not None else Wal()
        self.lock = threading.RLock()
        self.versions = recover(self.wal)

    def begin(self):
        with self.lock:
            return Transaction(self)

    def _commit(self, tx):
        with self.lock:
            try:
                v = self.versions
                for key in tx.reads | set(tx.writes):
                    if v.key_versions.get(key, 0) > tx.seq:
                        raise ConflictError("Key conflict: " + key)
                for email in tx.email_reads:
                    if v.email_versions.get(email, 0) > tx.seq:
                        raise ConflictError("Email conflict: " + email)
                if not tx.writes:
                    return True
                check_unique(tx.view())
                seq = v.seq + 1
                record = {"type": "commit", "seq": seq, "changes": clone(tx.writes)}
                before = len(self.wal.records)
                try:
                    self.wal.append(record)
                except Exception:
                    persisted = len(self.wal.records) == before + 1 and self.wal.records[-1] == record
                    if not persisted:
                        raise
                v.apply(seq, record["changes"])
                return True
            finally:
                tx.active = False

    def restore_to(self, seq):
        with self.lock:
            v = self.versions
            if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0 or seq > v.seq:
                raise ValueError("Invalid restore sequence")
            target = v.history[seq]
            changes = {}
            for key in set(v.data) | set(target):
                if v.data.get(key) != target.get(key):
                    changes[key] = clone(target.get(key))
            if not changes:
                # Preserve a new sequence even when the restored state is identical.
                record = {"type": "commit", "seq": v.seq + 1, "changes": {}}
            else:
                record = {"type": "commit", "seq": v.seq + 1, "changes": changes}
            before = len(self.wal.records)
            try:
                self.wal.append(record)
            except Exception:
                if not (len(self.wal.records) == before + 1 and self.wal.records[-1] == record):
                    raise
            v.apply(record["seq"], record["changes"])

    def checkpoint(self):
        with self.lock:
            write_checkpoint(self.wal, self.versions)

import threading
from contextlib import contextmanager

from .state import State
from .transaction import Transaction


class Store:
    """Thread-safe key-value store with serializable optimistic transactions.

    ``begin`` captures a snapshot under the store lock. Commits are serialized
    on the same lock so concurrent transactions cannot publish partial or
    non-serializable updates.
    """

    def __init__(self):
        self.state = State()
        # RLock so a transaction method can re-enter while the store holds it.
        self.lock = threading.RLock()

    def begin(self):
        """Start a transaction on a consistent snapshot of committed data."""
        with self.lock:
            # Shallow copy is enough: stored values are immutable.
            snapshot = dict(self.state.data)
            return Transaction(self, snapshot, self.state.version)

    @contextmanager
    def transaction(self):
        """Commit on a normal exit and roll back if the body raises.

        If the body already committed or rolled back, this does not commit or
        roll back again. A conflict raised by the automatic commit is propagated
        after the transaction has been aborted.
        """
        tx = self.begin()
        try:
            yield tx
            if tx.status == "active":
                tx.commit()
        except BaseException:
            if tx.status == "active":
                tx.rollback()
            raise

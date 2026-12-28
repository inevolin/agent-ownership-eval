import threading
from contextlib import contextmanager
from .state import State
from .transaction import Transaction

class Store:
    def __init__(self):
        self.state = State()
        self.lock = threading.RLock()

    def begin(self):
        with self.lock:
            snap_data = dict(self.state.data)
            snap_versions = dict(self.state.versions)
            return Transaction(self, snap_data, snap_versions)

    @contextmanager
    def transaction(self):
        tx = self.begin()
        try:
            yield tx
            tx.commit()
        except BaseException:
            if tx.status == "active":
                tx.rollback()
            raise

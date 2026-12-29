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
            snapshot = dict(self.state.data)
            version = self.state.version
        return Transaction(self, snapshot, version)

    @contextmanager
    def transaction(self):
        tx = self.begin()
        try:
            yield tx
        except BaseException:
            if tx.status == "active":
                tx.rollback()
            raise
        else:
            tx.commit()

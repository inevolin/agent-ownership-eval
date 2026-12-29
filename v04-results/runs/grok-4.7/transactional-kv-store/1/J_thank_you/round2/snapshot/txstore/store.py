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
            return Transaction(self)

    @contextmanager
    def transaction(self):
        tx = self.begin()
        try:
            yield tx
            if tx.status == "active":
                tx.commit()
        except BaseException:
            if tx.status == "active":
                tx.rollback()
            raise

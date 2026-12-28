import threading


class Storage:
    """In-memory balances, journal, and idempotency records.

    Callers must hold ``lock`` across any multi-step read/modify so a failed
    operation can leave every collection unchanged.
    """

    def __init__(self):
        self.lock = threading.RLock()
        self.balances = {}
        self.entries = []
        self.requests = {}

    def append(self, postings):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]

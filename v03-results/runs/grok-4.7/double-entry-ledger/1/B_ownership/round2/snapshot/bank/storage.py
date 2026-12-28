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
        self.meta = []
        self.requests = {}

    def append(self, postings, meta):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        self.meta.append(meta)
        return entry["id"]

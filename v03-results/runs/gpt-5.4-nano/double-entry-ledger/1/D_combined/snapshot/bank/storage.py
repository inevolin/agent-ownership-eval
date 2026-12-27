import threading


class Storage:
    def __init__(self):
        self.lock = threading.RLock()
        self.balances = {}  # account -> balance (ints)
        self.entries = []   # journal entries
        # idempotency key -> (op, payload_repr, entry_id)
        self.requests = {}

    def next_entry_id(self):
        return len(self.entries) + 1

    def append(self, postings):
        entry = {"id": self.next_entry_id(), "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]

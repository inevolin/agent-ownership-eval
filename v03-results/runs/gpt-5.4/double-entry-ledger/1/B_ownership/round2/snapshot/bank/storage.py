import threading
from copy import deepcopy


class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        self.lock = threading.RLock()

    def append(self, postings):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]

    def snapshot_balances(self):
        return dict(self.balances)

    def snapshot_entries(self):
        return deepcopy(self.entries)

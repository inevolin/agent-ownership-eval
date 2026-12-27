from threading import RLock


class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        self.lock = RLock()

    def append(self, postings):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]

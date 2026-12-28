class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        self.meta = []
        self.reversed_ids = set()

    def append(self, postings, kind, transfers=None):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        self.meta.append({"kind": kind, "transfers": transfers})
        return entry["id"]

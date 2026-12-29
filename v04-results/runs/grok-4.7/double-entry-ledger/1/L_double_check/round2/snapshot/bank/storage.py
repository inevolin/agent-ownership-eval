class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        self.kinds = []
        self.origins = []
        self.reversed_ids = set()

    def append(self, postings, kind, transfers=None):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        self.kinds.append(kind)
        self.origins.append(transfers)
        return entry["id"]

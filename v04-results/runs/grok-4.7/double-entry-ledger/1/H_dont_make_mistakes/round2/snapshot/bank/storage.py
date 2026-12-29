class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.kinds = []
        self.requests = {}
        self.reversed = set()

    def append(self, postings, kind):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        self.kinds.append(kind)
        return entry["id"]

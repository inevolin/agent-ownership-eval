from .codec import clone
from .indexes import lookup

class Transaction:
    def __init__(self, db):
        self.db = db
        self.snapshot, self.seq = db.versions.snapshot()
        self.writes = {}
        self.reads = set()
        self.email_reads = set()
        self.savepoints = {}
        self.active = True

    def check(self):
        if not self.active:
            raise RuntimeError("Transaction is finished")

    def view(self):
        data = clone(self.snapshot)
        for key, value in self.writes.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = list(value)
        return data

    def get(self, key):
        self.check()
        self.reads.add(key)
        if key in self.writes:
            value = self.writes[key]
        else:
            value = self.snapshot.get(key)
        return None if value is None else value[0]

    def put(self, key, value, email=None):
        self.check()
        self.writes[key] = [value, email]

    def delete(self, key):
        self.check()
        self.writes[key] = None

    def by_email(self, email):
        self.check()
        self.email_reads.add(email)
        return lookup(self.view(), email)

    def savepoint(self, name):
        self.check()
        if name in self.savepoints:
            names = list(self.savepoints)
            for later in names[names.index(name):]:
                del self.savepoints[later]
        self.savepoints[name] = clone(self.writes)

    def rollback_to(self, name):
        self.check()
        if name not in self.savepoints:
            raise KeyError(name)
        names = list(self.savepoints)
        self.writes = clone(self.savepoints[name])
        for later in names[names.index(name) + 1:]:
            del self.savepoints[later]

    def release(self, name):
        self.check()
        if name not in self.savepoints:
            raise KeyError(name)
        del self.savepoints[name]

    def commit(self):
        self.check()
        return self.db._commit(self)

    def rollback(self):
        self.check()
        self.active = False

from .codec import clone

class Wal:
    def __init__(self):
        self.records = []

    def append(self, record):
        self.records.append(clone(record))

    def replace(self, record):
        self.records = [clone(record)]

    def truncate_torn(self):
        if self.records:
            self.records[-1] = {"torn": True}

from collections import OrderedDict
from dataclasses import dataclass


@dataclass
class Entry:
    value: object
    stored_at: float
    ttl: float

    @property
    def expires(self):
        return self.stored_at + self.ttl


class Storage:
    def __init__(self):
        self.entries = OrderedDict()

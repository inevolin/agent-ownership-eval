from collections import OrderedDict
from dataclasses import dataclass


@dataclass
class Entry:
    value: object
    stored_at: float
    ttl: float


class Storage:
    def __init__(self):
        self.entries = OrderedDict()

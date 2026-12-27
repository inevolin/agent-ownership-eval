from collections import OrderedDict
from dataclasses import dataclass

@dataclass
class Entry:
    value: object
    expires: float
    ttl: float = 0

class Storage:
    def __init__(self):
        self.entries = OrderedDict()

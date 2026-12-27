from dataclasses import dataclass
from typing import Any

@dataclass
class Entry:
    exists: bool
    value: Any
    expires: float

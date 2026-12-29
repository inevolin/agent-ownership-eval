from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Event:
    stream: str
    seq: int
    kind: str
    amount: int
    target: Optional[int] = None

    def __post_init__(self):
        if not isinstance(self.stream, str) or not self.stream:
            raise ValueError("Invalid stream")
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ValueError("Invalid sequence")
        if self.kind not in ("add", "remove", "reset", "correct"):
            raise ValueError("Invalid event kind")
        if isinstance(self.amount, bool) or not isinstance(self.amount, int):
            raise ValueError("Invalid amount")
        if self.kind == "correct":
            if (
                isinstance(self.target, bool)
                or not isinstance(self.target, int)
                or self.target < 1
                or self.target >= self.seq
            ):
                raise ValueError("Invalid correction target")
            # Amount validity depends on the target event's kind, which may not
            # be known until the correction is applied. Negative amounts can
            # never be valid.
            if self.amount < 0:
                raise ValueError("Invalid amount")
        else:
            if self.target is not None:
                raise ValueError("Invalid correction target")
            minimum = 0 if self.kind == "reset" else 1
            if self.amount < minimum:
                raise ValueError("Invalid amount")


def apply_amount(stock, kind, amount):
    if kind == "add":
        return stock + amount
    if kind == "remove":
        return max(0, stock - amount)
    if kind == "reset":
        return amount
    return stock


def apply(stock, event):
    return apply_amount(stock, event.kind, event.amount)

from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    stream: str
    seq: int
    kind: str
    amount: int

    def __post_init__(self):
        # Events are immutable and strictly validated so stores can safely
        # use them as the canonical representation of an append request.
        if not isinstance(self.stream, str) or not self.stream:
            raise ValueError("Invalid stream")
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ValueError("Invalid sequence")
        if self.kind not in ("add", "remove", "reset"):
            raise ValueError("Invalid event kind")
        minimum = 0 if self.kind == "reset" else 1
        if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < minimum:
            raise ValueError("Invalid amount")


def apply(stock, event):
    if event.kind == "add":
        return stock + event.amount
    if event.kind == "remove":
        # Removal is saturating: excess removals are discarded.
        return max(0, stock - event.amount)
    return event.amount

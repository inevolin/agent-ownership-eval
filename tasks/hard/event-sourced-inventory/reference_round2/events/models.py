from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    stream: str
    seq: int
    kind: str
    amount: int
    target: int | None = None

    def __post_init__(self):
        if not isinstance(self.stream, str) or not self.stream:
            raise ValueError("Invalid stream")
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ValueError("Invalid sequence")
        if self.kind not in ("add", "remove", "reset", "correct"):
            raise ValueError("Invalid event kind")
        minimum = 0 if self.kind in ("reset", "correct") else 1
        if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < minimum:
            raise ValueError("Invalid amount")
        if self.kind == "correct":
            if isinstance(self.target, bool) or not isinstance(self.target, int) or not 1 <= self.target < self.seq:
                raise ValueError("Invalid correction target")
        elif self.target is not None:
            raise ValueError("Unexpected correction target")

def apply(stock, event):
    if event.kind == "add":
        return stock + event.amount
    if event.kind == "remove":
        return max(0, stock - event.amount)
    return event.amount

from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    stream: str
    seq: int
    kind: str
    amount: int
    target=None

    def __post_init__(self):
        if not isinstance(self.stream, str) or not self.stream:
            raise ValueError("Invalid stream")
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ValueError("Invalid sequence")
        if self.kind not in ("add", "remove", "reset", "correct"):
            raise ValueError("Invalid event kind")
        if self.kind == "correct":
            if (
                isinstance(self.target, bool)
                or not isinstance(self.target, int)
                or self.target < 1
                or self.target >= self.seq
            ):
                raise ValueError("Invalid target")
            if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < 0:
                raise ValueError("Invalid amount")
            return
        if self.target is not None:
            raise ValueError("Invalid target")
        minimum = 0 if self.kind == "reset" else 1
        if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < minimum:
            raise ValueError("Invalid amount")


def apply(stock, event):
    return apply_kind(stock, event.kind, event.amount)


def apply_kind(stock, kind, amount):
    if kind == "add":
        return stock + amount
    if kind == "remove":
        return max(0, stock - amount)
    if kind == "reset":
        return amount
    raise ValueError("Invalid event kind")


def stock_reset(event):
    return event.amount


def minimum_amount(kind):
    return 0 if kind == "reset" else 1

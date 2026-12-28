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
        if self.kind == "correct":
            if (
                self.target is None
                or isinstance(self.target, bool)
                or not isinstance(self.target, int)
                or self.target < 1
                or self.target >= self.seq
            ):
                raise ValueError("Invalid correction target")
            if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < 0:
                raise ValueError("Invalid amount")
            return
        if self.target is not None:
            raise ValueError("Invalid correction target")
        minimum = 0 if self.kind == "reset" else 1
        if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < minimum:
            raise ValueError("Invalid amount")


def apply(stock, event):
    if event.kind == "add":
        return stock + event.amount
    if event.kind == "remove":
        return max(0, stock - event.amount)
    if event.kind == "reset":
        return event.amount
    raise ValueError("Invalid event kind")


def stock_reset(event):
    return event.amount


def replay_stock(history, upto):
    effective = [
        {"kind": history[i]["kind"], "amount": history[i]["amount"], "target": history[i].get("target")}
        for i in range(upto)
    ]
    for i in range(upto):
        event = effective[i]
        if event["kind"] != "correct":
            continue
        effective[event["target"] - 1]["amount"] = event["amount"]
    stock = 0
    for event in effective:
        if event["kind"] == "correct":
            continue
        if event["kind"] == "add":
            stock += event["amount"]
        elif event["kind"] == "remove":
            stock = max(0, stock - event["amount"])
        else:
            stock = event["amount"]
    return stock

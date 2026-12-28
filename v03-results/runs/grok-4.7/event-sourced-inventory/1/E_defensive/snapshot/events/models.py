"""Immutable inventory events and the pure stock transition function."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    """One immutable inventory event.

    seq is a positive integer. kind is add, remove, or reset. add and remove
    require a positive amount; reset allows zero. Booleans are rejected because
    they are subclasses of int. Instances are frozen so callers cannot change
    an event after it has been stored or compared.
    """

    stream: str
    seq: int
    kind: str
    amount: int

    def __post_init__(self):
        # Empty streams cannot be addressed by stock() or compact().
        if not isinstance(self.stream, str) or not self.stream:
            raise ValueError("Invalid stream")
        # bool is a subclass of int, so it must be excluded before the int check.
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ValueError("Invalid sequence")
        if self.kind not in ("add", "remove", "reset"):
            raise ValueError("Invalid event kind")
        # reset may set stock to zero; add and remove must change stock by > 0.
        minimum = 0 if self.kind == "reset" else 1
        if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < minimum:
            raise ValueError("Invalid amount")


def apply(stock, event):
    """Return stock after applying one event.

    remove never goes below zero: excess removal is discarded. reset replaces
    stock with the event amount. The caller must only invoke this for events
    that belong to the contiguous applied prefix.
    """
    if event.kind == "add":
        return stock + event.amount
    if event.kind == "remove":
        return max(0, stock - event.amount)
    return stock_reset(event)


def stock_reset(event):
    """Replace stock with the reset amount.

    Assumption: the event has already been validated, so amount is a
    nonnegative integer.
    """
    return event.amount

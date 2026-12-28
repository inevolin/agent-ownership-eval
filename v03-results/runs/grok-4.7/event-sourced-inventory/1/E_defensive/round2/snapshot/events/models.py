"""Immutable inventory events and the pure stock transition function."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Event:
    """One immutable inventory event.

    seq is a positive integer. kind is add, remove, reset, or correct. add and
    remove require a positive amount; reset allows zero. correct replaces the
    amount of an earlier event: target is a positive integer strictly below
    seq, and amount is a nonnegative integer (the target kind is checked when
    the correction is applied). Booleans are rejected because they are
    subclasses of int. Instances are frozen so callers cannot change an event
    after it has been stored or compared.
    """

    stream: str
    seq: int
    kind: str
    amount: int
    target: Optional[int] = None

    def __post_init__(self):
        # Empty streams cannot be addressed by stock() or compact().
        if not isinstance(self.stream, str) or not self.stream:
            raise ValueError("Invalid stream")
        # bool is a subclass of int, so it must be excluded before the int check.
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ValueError("Invalid sequence")
        if self.kind not in ("add", "remove", "reset", "correct"):
            raise ValueError("Invalid event kind")
        if self.kind == "correct":
            # Target identity is known now; whether it names a correctable event
            # is checked only once this correction joins the applied prefix.
            if (
                isinstance(self.target, bool)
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
        # reset may set stock to zero; add and remove must change stock by > 0.
        minimum = 0 if self.kind == "reset" else 1
        if isinstance(self.amount, bool) or not isinstance(self.amount, int) or self.amount < minimum:
            raise ValueError("Invalid amount")


def apply(stock, event):
    """Return stock after applying one event.

    remove never goes below zero: excess removal is discarded. reset replaces
    stock with the event amount. Corrections do not change stock by themselves;
    callers replay the logical history instead. The caller must only invoke
    this for events that belong to the contiguous applied prefix.
    """
    if event.kind == "add":
        return stock + event.amount
    if event.kind == "remove":
        return max(0, stock - event.amount)
    if event.kind == "correct":
        return stock
    return stock_reset(event)


class _AmountView:
    """Minimal event view so replay can run without rebuilding an Event."""

    def __init__(self, kind, amount):
        self.kind = kind
        self.amount = amount


def replay_stock(history, limit):
    """Replay logical history through limit, applying winning corrections.

    history maps sequence -> payload dicts with kind, amount, and optional
    target. Corrections whose sequence is <= limit replace the amount of their
    target; if several corrections name the same target, the highest sequence
    wins. Stock is then recomputed from scratch so zero-clamped removals stay
    correct. Missing history entries raise ValueError.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("Invalid sequence")
    winning = {}
    for seq in range(1, limit + 1):
        payload = history.get(seq)
        if payload is None:
            raise ValueError("Invalid history")
        if payload["kind"] != "correct":
            continue
        target = payload["target"]
        previous = winning.get(target)
        if previous is None or seq > previous[0]:
            winning[target] = (seq, payload["amount"])
    stock = 0
    for seq in range(1, limit + 1):
        payload = history[seq]
        if payload["kind"] == "correct":
            continue
        amount = winning[seq][1] if seq in winning else payload["amount"]
        stock = apply(stock, _AmountView(payload["kind"], amount))
    return stock


def stock_reset(event):
    """Replace stock with the reset amount.

    Assumption: the event has already been validated, so amount is a
    nonnegative integer.
    """
    return event.amount

"""Shared validation and copying helpers for the ledger.

Assumptions:
- bool is a subclass of int, so amounts must reject booleans explicitly.
- Only real ints are accepted; floats and numeric strings are not coerced.
- Journal entries are copied deeply so callers cannot mutate stored postings.
"""

from copy import deepcopy


def validate_amount(amount, allow_zero=False):
    """Raise ValueError unless amount is an allowed integer.

    Zero is rejected unless allow_zero is true. Negative values are always
    rejected. Booleans are rejected even when they would otherwise pass the
    int check.
    """
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < (0 if allow_zero else 1):
        raise ValueError("Invalid amount")


def copy_entry(entry):
    """Return a deep copy of a journal entry."""
    return deepcopy(entry)

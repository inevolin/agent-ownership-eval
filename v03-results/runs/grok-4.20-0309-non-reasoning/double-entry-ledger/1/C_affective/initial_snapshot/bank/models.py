from copy import deepcopy

def validate_amount(amount, allow_zero=False):
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < (0 if allow_zero else 1):
        raise ValueError("Invalid amount")

def copy_entry(entry):
    return deepcopy(entry)

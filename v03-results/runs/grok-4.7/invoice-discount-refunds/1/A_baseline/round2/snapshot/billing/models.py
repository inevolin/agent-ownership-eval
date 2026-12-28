from dataclasses import dataclass

def check_int(value, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum or (maximum is not None and value > maximum):
        raise ValueError("Invalid integer value")
    return value

def percent(amount, rate):
    return (amount * rate + 50) // 100

@dataclass(frozen=True)
class Item:
    sku: str
    unit_price: int
    quantity: int
    discount_percent: int = 0

    def __post_init__(self):
        check_int(self.unit_price)
        check_int(self.quantity, 1)
        check_int(self.discount_percent, 0, 100)

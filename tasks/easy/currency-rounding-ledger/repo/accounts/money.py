def parse_amount(value):
    return float(value)

def round_money(value):
    return round(parse_amount(value), 2)

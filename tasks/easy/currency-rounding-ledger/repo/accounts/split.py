from .money import round_money

def split_bill(total, parts):
    return [round(round_money(total) / parts, 2)] * parts

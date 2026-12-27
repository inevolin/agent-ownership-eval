from .parser import parse_rows

def load_config(text):
    rows = parse_rows(text)
    return {row[0]: row[1] for row in rows[1:]}

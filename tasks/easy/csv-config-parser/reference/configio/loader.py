from .parser import parse_rows

def load_config(text):
    rows = parse_rows(text)
    if not rows or rows[0] != ["key", "value"]:
        raise ValueError("Expected key,value header")
    result = {}
    for row in rows[1:]:
        if len(row) != 2:
            raise ValueError("Expected two fields")
        key = row[0].strip()
        if not key or key in result:
            raise ValueError("Empty or duplicate key")
        result[key] = row[1]
    return result

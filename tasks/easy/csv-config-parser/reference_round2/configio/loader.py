import json
import re
from .parser import parse_rows

def _convert(value, kind):
    if kind == "str":
        return value
    if kind == "int" and re.fullmatch(r"[+-]?[0-9]+", value):
        return int(value)
    if kind == "bool" and value in ("true", "false"):
        return value == "true"
    if kind == "list":
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            raise ValueError("Invalid list") from None
        if isinstance(parsed, list):
            return parsed
    raise ValueError("Invalid typed value")

def load_config(text, schema=None):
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
    if schema is not None:
        for key, kind in schema.items():
            if kind not in ("str", "int", "bool", "list"):
                raise ValueError("Unknown schema type")
            if key in result:
                result[key] = _convert(result[key], kind)
    return result

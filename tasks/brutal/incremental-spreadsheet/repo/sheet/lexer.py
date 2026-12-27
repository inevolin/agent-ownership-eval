import re

def identifiers(text):
    return re.findall(r"[A-Za-z][A-Za-z0-9_]*", text)

def valid_name(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) is not None

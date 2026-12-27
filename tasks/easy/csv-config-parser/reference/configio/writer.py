def _encode(value):
    value = str(value)
    if any(c in value for c in [',', '"', '\n', '\r']) or value.startswith("#"):
        return '"' + value.replace('"', '""') + '"'
    return value

def dump_config(mapping):
    lines = ["key,value"]
    for key, value in mapping.items():
        lines.append(_encode(key) + "," + _encode(value))
    return "\n".join(lines) + "\n"

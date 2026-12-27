def dump_config(mapping):
    return "key,value\n" + "".join(f"{k},{v}\n" for k, v in mapping.items())

from .codec import clone

def write_checkpoint(wal, versions):
    wal.replace({"type": "checkpoint", "seq": 0, "data": clone(versions.data)})

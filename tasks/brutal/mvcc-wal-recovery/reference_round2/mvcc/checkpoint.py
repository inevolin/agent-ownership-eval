from .codec import clone

def write_checkpoint(wal, versions):
    wal.replace({"type": "checkpoint", "seq": versions.seq, "data": clone(versions.data),
                 "history": clone(versions.history)})

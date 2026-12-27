from .errors import CorruptionError
from .versions import Versions

def recover(wal):
    versions = Versions()
    records = wal.records
    for i, record in enumerate(records):
        if record.get("torn"):
            break
        if record["type"] == "checkpoint":
            versions.data = {k: list(v) for k, v in record["data"].items()}
            versions.seq = record["seq"]
        else:
            versions.apply(record["seq"], record["changes"])
    return versions

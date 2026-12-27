from .errors import CorruptionError
from .versions import Versions

def recover(wal):
    versions = Versions()
    records = wal.records
    for i, record in enumerate(records):
        if record.get("torn"):
            if i != len(records) - 1:
                raise CorruptionError("Torn record before end of WAL")
            del records[i:]
            break
        if record["type"] == "checkpoint":
            versions.data = {k: list(v) for k, v in record["data"].items()}
            versions.seq = record["seq"]
            versions.history = {int(k): v for k, v in record["history"].items()}
        else:
            versions.apply(record["seq"], record["changes"])
    return versions

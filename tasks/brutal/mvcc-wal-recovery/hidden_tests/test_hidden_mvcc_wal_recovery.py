import pytest
from mvcc.db import Database
from mvcc.wal import Wal
from mvcc.errors import ConflictError, UniqueError, CorruptionError

def put(db, key, value, email=None):
    tx = db.begin()
    tx.put(key, value, email)
    tx.commit()

def test_email_phantom_and_swap():
    db = Database()
    put(db,"a","1","a@x")
    put(db,"b","2","b@x")
    reader = db.begin()
    assert reader.by_email("c@x") is None
    put(db,"c","3","c@x")
    with pytest.raises(ConflictError):
        reader.commit()
    tx = db.begin()
    tx.put("a","1","b@x")
    tx.put("b","2","a@x")
    tx.commit()
    assert db.begin().by_email("b@x") == "a"
    tx = db.begin()
    tx.put("d","4","a@x")
    with pytest.raises(UniqueError):
        tx.commit()
    assert db.begin().get("d") is None

def test_nested_savepoints():
    db = Database()
    tx = db.begin()
    tx.put("a","1")
    tx.savepoint("one")
    tx.put("a","2")
    tx.savepoint("two")
    tx.delete("a")
    tx.rollback_to("one")
    assert tx.get("a") == "1"
    with pytest.raises(KeyError):
        tx.rollback_to("two")
    tx.savepoint("one")
    tx.put("b","3")
    tx.release("one")
    tx.commit()
    assert db.begin().get("b") == "3"
    with pytest.raises(RuntimeError):
        tx.get("a")

def test_ambiguous_wal_failure():
    class Ambiguous(Wal):
        fail = False
        def append(self, record):
            super().append(record)
            if self.fail:
                raise OSError("lost acknowledgement")
    wal = Ambiguous()
    db = Database(wal)
    wal.fail = True
    put(db,"a","1")
    assert db.begin().get("a") == "1"
    assert Database(wal).begin().get("a") == "1"

def test_checkpoint_and_torn_recovery():
    wal = Wal()
    db = Database(wal)
    put(db,"a","1","a@x")
    db.checkpoint()
    put(db,"b","2")
    wal.truncate_torn()
    recovered = Database(wal)
    assert recovered.begin().get("a") == "1"
    assert recovered.begin().get("b") is None
    put(recovered,"c","3")
    assert wal.records[-1]["seq"] == 2
    wal.records.insert(0,{"torn":True})
    with pytest.raises(CorruptionError):
        Database(wal)

def test_read_only_conflict_and_deletion():
    db = Database()
    put(db,"a","1","x")
    tx = db.begin()
    tx.get("a")
    other = db.begin()
    other.delete("a")
    other.commit()
    with pytest.raises(ConflictError):
        tx.commit()
    before = len(db.wal.records)
    db.begin().commit()
    assert len(db.wal.records) == before

import pytest
from mvcc.db import Database
from mvcc.wal import Wal

def test_commit_survives_wal_failure():
    class FailingWal(Wal):
        def append(self, record):
            raise OSError("disk failure")
    wal = FailingWal()
    db = Database(wal)
    tx = db.begin()
    tx.put("a", "one", "a@example.com")
    with pytest.raises(OSError):
        tx.commit()
    assert db.begin().get("a") is None

def test_savepoint():
    db = Database()
    tx = db.begin()
    tx.put("a", "one")
    tx.savepoint("s")
    tx.put("a", "two")
    tx.rollback_to("s")
    tx.commit()
    assert db.begin().get("a") == "one"

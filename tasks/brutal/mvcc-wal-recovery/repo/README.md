# Repair MVCC transactions and write-ahead recovery

The mvcc package stores records with unique secondary email addresses. Users report that some commits disappear after a crash, and some aborted transactions leave records in the email index. Fix the database so that all of the following hold.

- Database(wal=None) starts empty or recovers from the supplied Wal. Wal is a durable in-memory simulation. Each WAL record is a dict. Wal.truncate_torn() simulates a crash during the final append by marking the last record as torn.
- Database.begin() creates a transaction with a snapshot of the latest commit sequence. Transaction.get(key) returns the value or None. Values are strings.
- Transaction.put(key, value, email=None) writes a record. A non-None email must be unique across live records. Transaction.delete(key) deletes a record. Transaction.by_email(email) returns the key or None.
- Transaction.savepoint(name), rollback_to(name), and release(name) manage nested savepoints. Saving an existing name replaces it and discards later savepoints. Rolling back keeps the named savepoint and discards later ones. Releasing removes only that savepoint. Unknown names raise KeyError.
- commit() succeeds only if no key read or written by the transaction, and no email looked up by the transaction, was changed by a later commit. Email changes include adding, removing, or moving that email. A conflicting commit raises ConflictError and aborts the transaction.
- A uniqueness violation raises UniqueError at commit and aborts the transaction. Uniqueness is checked against the transaction's final state, so two records may swap emails within one transaction.
- A successful commit appends one durable WAL record and then applies it. If Wal.append raises before persisting, the transaction is aborted and memory is unchanged. If the WAL persists the record and then raises, the transaction is still considered committed and memory must reflect it.
- A transaction with no writes commits without writing a WAL record, but still performs conflict checks.
- rollback() aborts an active transaction. Operations on finished transactions raise RuntimeError.
- Database.checkpoint() replaces the WAL with one checkpoint record containing the current data and commit sequence. Recovery replays a checkpoint followed by later commits. A torn final record is ignored and removed during recovery. A torn non-final record raises CorruptionError.
- Commit sequences start at 1 and increase only for successful writes. Recovery must preserve the sequence.

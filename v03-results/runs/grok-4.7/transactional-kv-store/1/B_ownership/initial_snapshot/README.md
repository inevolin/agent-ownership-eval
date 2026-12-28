# Implement serializable transactions for a key-value store

Fix the transactional key-value store.

- Store.begin() starts a transaction that reads a consistent snapshot of committed data.
- Transaction.get(key, default=None) returns its own latest write if present, otherwise the snapshot value. Deleting a key makes get return default. None is a valid value.
- Transaction.set(key, value), Transaction.delete(key), and Transaction.scan(prefix="") operate on string keys. scan returns a sorted list of (key, value) pairs visible to the transaction, including its own writes.
- Transaction.commit() commits atomically and returns True. If any key read or written by this transaction was changed by another transaction after this snapshot, raise ConflictError. If this transaction performed a scan, any change to a matching key committed after the snapshot also raises ConflictError, including insertion of a previously absent key.
- Read-only transactions follow the same conflict rules. Writing a value equal to the existing value still counts as a write. Deleting a missing key counts as a write.
- A failed commit aborts the transaction and changes nothing. Transaction.rollback() aborts an active transaction. Calling rollback on an already rolled-back or aborted transaction is harmless.
- Any other operation on a finished transaction raises RuntimeError.
- Store.transaction() is a context manager that commits on normal exit and rolls back on exception.
- Store must be thread-safe, and concurrent commits must preserve serializability. Values are immutable strings, numbers, booleans, or None.

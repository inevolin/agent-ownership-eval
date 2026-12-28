# Fix out-of-order event replay and compaction

Fix the event-sourced inventory service.

- Event(stream, seq, kind, amount) is an immutable event. seq is a positive integer. kind is "add", "remove", or "reset". add and remove require a positive integer amount; reset requires a nonnegative integer amount. Booleans are invalid. Invalid events raise ValueError.
- EventStore.append(events) accepts an iterable of events atomically. Exact duplicate events are ignored. If the same (stream, seq) already exists with different content, or the batch contains conflicting duplicates, raise ValueError and store nothing from that batch.
- Events may arrive out of order. Only the contiguous prefix starting at seq 1 is applied for each stream.
- Applying add increases stock. Applying remove decreases stock, but never below zero: excess removal is discarded and stock becomes zero. reset sets stock to amount.
- Inventory.stock(stream) returns the current applied stock, or zero for an unknown stream.
- EventStore.compact(stream) stores a snapshot of the applied prefix and discards applied event payloads, while retaining enough information to recognize duplicate and conflicting old events. Later events must continue to apply correctly.
- EventStore.export() returns a JSON-serializable representation. EventStore.restore(data) recreates an equivalent store, including duplicate detection. Export and restore must not share mutable data with the caller.
- Inventory.pending(stream) returns the number of stored events that are waiting behind a gap.

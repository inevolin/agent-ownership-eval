# Repair replicated inventory synchronization

The replica package synchronizes inventory between independent replicas. Some replicas show incorrect stock after receiving duplicate or delayed events. Fix it so that every replica converges to the same state.

- Replica(node) creates a replica with a unique node name.
- Replica.add(sku, amount) adds a positive integer quantity and returns an event.
- Replica.remove(sku, amount) removes a positive integer quantity. Raise ValueError if local stock is insufficient. Concurrent removals on different replicas may make merged stock negative; preserve that negative value.
- Replica.transfer(source, target, amount) atomically moves stock between two different SKUs and returns one event. It requires sufficient local stock in source. Same source and target raise ValueError.
- Replica.reset(sku, amount) sets a SKU to a non-negative integer and returns an event. It discards the effects on that SKU of all previously observed events.
- For each SKU, the winning reset is the reset affecting that SKU with the highest (lamport, node) pair. Stock equals the winning reset amount, or zero if there is no reset, plus all delta effects on that SKU from events not observed by the winning reset. A transfer affects two SKUs independently for this purpose.
- Local events have unique ids of the form "node:counter", with counters starting at 1 per node. Each local event's Lamport timestamp is one greater than the maximum Lamport timestamp observed by the replica.
- Replica.receive(events) accepts an iterable of events. Duplicate identical events are ignored. If the same id has different content, raise ConflictError. A batch is atomic: if any event is invalid or conflicts, apply none. Invalid events raise ValueError.
- Replica.export() returns all events sorted by (lamport, node, counter). Replica.sync(other) sends all events from other to this replica.
- Replica.stock(sku) returns the current stock, initially zero.
- Events are JSON-compatible dictionaries. Returned events and exported lists must not allow callers to mutate internal state.
- Boolean values are not valid quantities.

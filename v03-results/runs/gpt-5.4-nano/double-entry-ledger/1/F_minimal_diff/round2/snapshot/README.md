# Make concurrent double-entry transfers atomic

Fix the double-entry ledger in bank.

- Ledger.open(account, initial=0) creates an account with a nonnegative integer balance. Duplicate accounts raise ValueError. Opening balances are recorded as a single journal entry with balanced postings against the special external account None: the new account receives +initial and None receives -initial. Opening with zero still records the entry.
- Ledger.transfer(source, target, amount, key) moves a positive integer amount between two different existing accounts. Return the journal entry id.
- Ledger.batch(transfers, key) applies a list of (source, target, amount) transfers atomically as one journal entry. Transfers are checked in order, so a later transfer may use funds received earlier in the same batch. An empty batch is invalid.
- All amounts must be positive integers, excluding booleans. Unknown accounts raise KeyError. Insufficient funds, invalid amounts, and identical source and target raise ValueError. A failed operation changes no balances, journal entries, or idempotency records.
- Idempotency keys are shared by transfer and batch. Repeating the same key with the same operation and payload returns the original entry id without applying it again. Reusing a key with a different operation or payload raises ValueError. Failed operations do not reserve their key.
- All public methods must be thread-safe. Ledger.balance(account), Ledger.snapshot(), and Ledger.journal() return consistent copies. The external account is not directly accessible through balance().
- Journal entries are dicts with "id", "postings" (list of (account, delta)), and must have ids starting at 1, consecutive and increasing. Each entry's postings sum to zero.

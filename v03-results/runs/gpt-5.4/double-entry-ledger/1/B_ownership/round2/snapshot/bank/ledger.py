from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._entry_metadata = {}
        self._reversed_entries = {}

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._store.lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            entry_id = self._store.append([(account, initial), (None, -initial)])
            self._entry_metadata[entry_id] = {"kind": "open"}

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._store.lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._replay_request(existing, "transfer", payload)

            working = dict(self._store.balances)
            postings = self._validated_transfer_postings(source, target, amount, working)
            entry_id = self._apply_entry(postings)
            self._entry_metadata[entry_id] = {
                "kind": "transfer",
                "transfers": (payload,),
            }
            self._store.requests[key] = {
                "operation": "transfer",
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id

    def batch(self, transfers, key):
        payload = tuple((source, target, amount) for source, target, amount in transfers)
        if not payload:
            raise ValueError("Empty batch")

        with self._store.lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._replay_request(existing, "batch", payload)

            postings = self._build_batch_postings(payload, dict(self._store.balances))
            entry_id = self._apply_entry(postings)
            self._entry_metadata[entry_id] = {
                "kind": "batch",
                "transfers": payload,
            }
            self._store.requests[key] = {
                "operation": "batch",
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id

    def reverse(self, entry_id, key):
        payload = entry_id
        with self._store.lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._replay_request(existing, "reverse", payload)

            metadata = self._entry_metadata.get(entry_id)
            if metadata is None:
                raise ValueError("Unknown entry")
            if metadata["kind"] not in {"transfer", "batch"}:
                raise ValueError("Entry cannot be reversed")
            if entry_id in self._reversed_entries:
                raise ValueError("Entry already reversed")

            reversed_transfers = tuple(
                (target, source, amount)
                for source, target, amount in reversed(metadata["transfers"])
            )
            postings = self._build_batch_postings(reversed_transfers, dict(self._store.balances))
            reversal_id = self._apply_entry(postings)
            self._entry_metadata[reversal_id] = {
                "kind": "reverse",
                "reversed_entry_id": entry_id,
            }
            self._reversed_entries[entry_id] = reversal_id
            self._store.requests[key] = {
                "operation": "reverse",
                "payload": payload,
                "entry_id": reversal_id,
            }
            return reversal_id

    def balance(self, account):
        with self._store.lock:
            if account is None:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._store.lock:
            return self._store.snapshot_balances()

    def journal(self):
        with self._store.lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _replay_request(self, existing, operation, payload):
        if existing["operation"] != operation or existing["payload"] != payload:
            raise ValueError("Idempotency key reuse with different payload")
        return existing["entry_id"]

    def _validated_transfer_postings(self, source, target, amount, balances):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical source and target")
        if source not in balances:
            raise KeyError(source)
        if target not in balances:
            raise KeyError(target)
        if balances[source] < amount:
            raise ValueError("Insufficient funds")
        balances[source] -= amount
        balances[target] += amount
        return [(source, -amount), (target, amount)]

    def _build_batch_postings(self, transfers, balances):
        postings = []
        for source, target, amount in transfers:
            postings.extend(self._validated_transfer_postings(source, target, amount, balances))
        return postings

    def _apply_entry(self, postings):
        for account, delta in postings:
            if account is not None:
                self._store.balances[account] += delta
        return self._store.append(postings)

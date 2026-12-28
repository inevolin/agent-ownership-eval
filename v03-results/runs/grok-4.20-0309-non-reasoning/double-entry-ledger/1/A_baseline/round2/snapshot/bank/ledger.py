from .models import validate_amount, copy_entry
from .storage import Storage
from threading import Lock


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = Lock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances or account is None:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        with self._lock:
            if key in self._store.requests:
                op, payload, entry_id = self._store.requests[key]
                if (
                    op == "transfer"
                    and payload == (source, target, amount)
                ):
                    return entry_id
                else:
                    raise ValueError("Idempotency key reuse")
            validate_amount(amount)
            if source == target:
                raise ValueError("Identical source and target")
            if source not in self._store.balances:
                raise KeyError(source)
            if target not in self._store.balances:
                raise KeyError(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append(
                [(source, -amount), (target, amount)]
            )
            self._store.requests[key] = (
                "transfer",
                (source, target, amount),
                entry_id,
            )
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            transfer_list = list(transfers)
            payload = tuple((s, t, a) for s, t, a in transfer_list)
            if key in self._store.requests:
                op, stored_payload, entry_id = self._store.requests[key]
                if op == "batch" and stored_payload == payload:
                    return entry_id
                else:
                    raise ValueError("Idempotency key reuse")
            if not transfer_list:
                raise ValueError("Empty batch")
            temp_balances = dict(self._store.balances)
            postings = []
            for source, target, amount in transfer_list:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Identical source and target")
                if source not in self._store.balances:
                    raise KeyError(source)
                if target not in self._store.balances:
                    raise KeyError(target)
                if temp_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                temp_balances[source] -= amount
                temp_balances[target] += amount
                postings.extend([(source, -amount), (target, amount)])
            self._store.balances.update(temp_balances)
            entry_id = self._store.append(postings)
            self._store.requests[key] = ("batch", payload, entry_id)
            return entry_id

    def balance(self, account):
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def reverse(self, entry_id, key):
        with self._lock:
            if key in self._store.requests:
                op, payload, stored_entry_id = self._store.requests[key]
                if op == "reverse" and payload == entry_id:
                    return stored_entry_id
                else:
                    raise ValueError("Idempotency key reuse")

            if (
                not isinstance(entry_id, int)
                or entry_id < 1
                or entry_id > len(self._store.entries)
                or self._store.entries[entry_id - 1]["id"] != entry_id
            ):
                raise ValueError("Unknown entry id")
            entry = self._store.entries[entry_id - 1]
            if any(acc is None for acc, _ in entry["postings"]) or entry_id in self._store.reversed or entry_id in self._store.reversal_ids:
                raise ValueError("Cannot reverse entry")

            # Extract original transfers from postings (paired (src, -amt), (tgt, +amt))
            postings = entry["postings"]
            original_transfers = []
            for i in range(0, len(postings), 2):
                s, damt = postings[i]
                t, camt = postings[i + 1]
                amt = -damt
                original_transfers.append((s, t, amt))

            # Reverse order of transfers and reverse each direction
            rev_transfers = [(t, s, amt) for s, t, amt in reversed(original_transfers)]

            temp_balances = dict(self._store.balances)
            rev_postings = []
            for source, target, amount in rev_transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Identical source and target")
                if source not in self._store.balances:
                    raise KeyError(source)
                if target not in self._store.balances:
                    raise KeyError(target)
                if temp_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                temp_balances[source] -= amount
                temp_balances[target] += amount
                rev_postings.extend([(source, -amount), (target, amount)])

            self._store.balances.update(temp_balances)
            new_entry_id = self._store.append(rev_postings)
            self._store.requests[key] = ("reverse", entry_id, new_entry_id)
            self._store.reversed.add(entry_id)
            self._store.reversal_ids.add(new_entry_id)
            return new_entry_id

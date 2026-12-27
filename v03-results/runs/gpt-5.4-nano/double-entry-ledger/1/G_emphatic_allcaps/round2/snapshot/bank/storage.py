from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


class Storage:
    def __init__(self):
        self.balances: Dict[Any, int] = {}
        self.entries: List[Dict[str, Any]] = []
        # idempotency: key -> (op, payload)
        self.requests: Dict[Any, Tuple[str, Any]] = {}
        # key -> journal entry id
        self.journal_entry_ids: Dict[Any, int] = {}
        # entry_id -> True if reversed already
        self.reversed: Dict[int, bool] = {}

    def append(self, postings: List[Tuple[Optional[Any], int]]):
        entry_id = len(self.entries) + 1
        entry = {"id": entry_id, "postings": list(postings)}
        self.entries.append(entry)
        return entry_id

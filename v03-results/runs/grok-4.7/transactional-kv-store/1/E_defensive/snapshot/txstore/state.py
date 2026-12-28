class State:
    """Committed key-value state shared by all transactions.

    ``version`` is the latest commit number. ``versions`` maps each key that
    has ever been written (including a delete of a missing key) to the commit
    that last touched it. Missing keys are treated as version 0.

    ``history`` maps a commit version to the set of keys written in that
    commit so scan predicates can detect phantoms. Values stored in ``data``
    are assumed immutable (str, number, bool, or None).
    """

    def __init__(self):
        self.data = {}
        self.versions = {}
        self.version = 0
        self.history = {}

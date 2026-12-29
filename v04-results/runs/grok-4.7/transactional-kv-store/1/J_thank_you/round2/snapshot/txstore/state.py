class State:
    def __init__(self):
        self.data = {}
        self.version = 0
        # (version, frozenset of keys) for every committing write set
        self.change_log = []

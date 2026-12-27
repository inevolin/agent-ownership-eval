class Subscriptions:
    def __init__(self):
        self.items = []
        self.queue = []
        self.delivering = False

    def add(self, name, callback):
        item = [name, callback, True]
        self.items.append(item)
        def unsubscribe():
            item[2] = False
        return unsubscribe

    def enqueue(self, changes):
        self.queue.append(changes)
        if self.delivering:
            nested = self.queue.pop()
            for item, old, new in nested:
                if item[2] and old != new:
                    item[1](item[0], old, new)
            return
        self.delivering = True
        try:
            while self.queue:
                changes = self.queue.pop(0)
                for item, old, new in changes:
                    if item[2] and old != new:
                        item[1](item[0], old, new)
        finally:
            self.delivering = False

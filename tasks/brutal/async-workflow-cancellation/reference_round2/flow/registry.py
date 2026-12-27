from .model import Task

class Registry:
    def __init__(self):
        self.tasks = {}
        self.current = None

    def add(self, name, action, deps=(), resources=(), retries=0, timeout=None, fallback=False, priority=0, shared=()):
        if self.current is not None:
            raise RuntimeError("Workflow is running")
        shared = tuple(shared)
        deps = tuple(deps)
        resources = tuple(resources)
        if name in self.tasks or retries < 0 or len(set(resources)) != len(resources):
            raise ValueError("Invalid task")
        if isinstance(priority, bool) or not isinstance(priority, int):
            raise ValueError("Invalid priority")
        if len(set(shared)) != len(shared) or set(shared) & set(resources):
            raise ValueError("Invalid shared resources")
        if timeout is not None and (isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0):
            raise ValueError("Invalid timeout")
        self.tasks[name] = Task(name, action, deps, resources, retries, timeout, fallback, priority=priority, shared=shared)

    def set_priority(self, name, priority):
        if self.current is None:
            raise RuntimeError("Workflow is not running")
        return self.current.set_priority(name, priority)

    def cancel(self, name):
        if self.current is None:
            raise RuntimeError("Workflow is not running")
        return self.current.cancel(name)

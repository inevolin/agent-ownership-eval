from .model import Task

class Registry:
    def __init__(self):
        self.tasks = {}
        self.current = None

    def add(self, name, action, deps=(), resources=(), retries=0):
        if self.current is not None:
            raise RuntimeError("Workflow is running")
        deps = tuple(deps)
        resources = tuple(resources)
        if name in self.tasks or retries < 0 or len(set(resources)) != len(resources):
            raise ValueError("Invalid task")
        self.tasks[name] = Task(name, action, deps, resources, retries)

    def cancel(self, name):
        if self.current is None:
            raise RuntimeError("Workflow is not running")
        return self.current.cancel(name)

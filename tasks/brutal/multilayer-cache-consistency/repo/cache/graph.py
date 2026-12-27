class Graph:
    def __init__(self):
        self.views = {}

    def validate(self, tenant, dependencies):
        deps = []
        for kind, dep in dependencies:
            if kind not in ("record", "view"):
                raise ValueError("Invalid dependency")
            target = (tenant, kind, dep)
            if kind == "view" and target not in self.views:
                raise ValueError("Unknown view")
            deps.append(target)
        return deps

    def define(self, tenant, name, dependencies):
        key = (tenant, "view", name)
        if key in self.views:
            raise ValueError("View already exists")
        self.views[key] = self.validate(tenant, dependencies)

    def affected(self, key):
        result = {key}
        for view, deps in self.views.items():
            if key in deps:
                result.add(view)
        return result

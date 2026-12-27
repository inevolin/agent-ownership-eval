def validate(tasks):
    for task in tasks.values():
        for dep in task.deps:
            if dep not in tasks:
                raise ValueError("Unknown dependency: " + dep)
    marks = {}
    def visit(name):
        if marks.get(name) == 1:
            raise ValueError("Cycle")
        if marks.get(name) == 2:
            return
        marks[name] = 1
        for dep in tasks[name].deps:
            visit(dep)
        marks[name] = 2
    for name in tasks:
        visit(name)

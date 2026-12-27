def effective_priorities(tasks, states):
    result = {}
    for name in tasks:
        best = tasks[name].priority
        seen = set()
        stack = [name]
        while stack:
            current = stack.pop()
            for other, task in tasks.items():
                if current in task.deps and other not in seen:
                    seen.add(other)
                    if states[other].status == "pending":
                        best = max(best, task.priority)
                    stack.append(other)
        result[name] = best
    return result

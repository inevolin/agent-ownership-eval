TERMINAL = {"success", "failed", "cancelled", "skipped"}

def propagate(tasks, states):
    changed = True
    while changed:
        changed = False
        for name, task in tasks.items():
            state = states[name]
            if state.status == "pending" and not task.fallback and any(states[d].status in ("failed", "cancelled", "skipped") for d in task.deps):
                state.status = "skipped"
                changed = True

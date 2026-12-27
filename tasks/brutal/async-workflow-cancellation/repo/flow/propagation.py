TERMINAL = {"success", "failed", "cancelled", "skipped"}

def propagate(tasks, states):
    for name, task in tasks.items():
        state = states[name]
        if state.status == "pending" and any(states[d].status in ("failed", "cancelled", "skipped") for d in task.deps):
            state.status = "skipped"

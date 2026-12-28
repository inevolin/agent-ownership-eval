def validate(jobs):
    """Raise ValueError if any dependency is unknown or the graph has a cycle.

    No jobs are executed. Self-dependencies are cycles. Every dependency name
    must already be a key in jobs.
    """
    for job in jobs.values():
        for dep in job.depends:
            if dep not in jobs:
                raise ValueError("Unknown dependency: " + str(dep))
    done = set()
    while len(done) < len(jobs):
        ready = [name for name, job in jobs.items()
                 if name not in done and all(dep in done for dep in job.depends)]
        if not ready:
            raise ValueError("Dependency cycle")
        done.update(ready)

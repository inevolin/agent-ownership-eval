# Repair concurrent workflow scheduling and cancellation

The flow package executes asynchronous workflows with dependencies, shared resources, retries, and cancellation. Users report that cancelled workflows sometimes leave resources occupied. Fix the implementation according to this contract.

- Workflow.add(name, action, deps=(), resources=(), retries=0) adds a task. Duplicate names, negative retries, or duplicate resources raise ValueError. action is an async callable receiving a dict mapping each direct dependency name to its result.
- Workflow.run(limit=2) runs a new execution. limit must be a positive integer. Before starting, validate the whole graph: unknown dependencies and cycles raise ValueError.
- At most limit tasks execute concurrently. Each resource is exclusive. A task acquires all its resources atomically, or none. Ready tasks are considered in insertion order. If an earlier ready task cannot acquire its resources, a later ready task may run if its resources are available.
- A task starts only after all dependencies succeed. If a dependency fails, is cancelled, or is skipped, its dependents become skipped.
- If an action raises an exception, retry up to retries additional times. Release all resources and the concurrency slot between attempts, before awaiting asyncio.sleep(0). Other tasks may run during this gap.
- Workflow.cancel(name) cancels a pending or running task in the current execution. Cancelling a finished task returns False. Unknown names raise KeyError. Calling cancel outside an execution raises RuntimeError.
- Cancelling the caller of Workflow.run must cancel all active tasks, wait for their cleanup, release resources, and propagate CancelledError.
- Resources and concurrency slots are released even when an action fails or is cancelled. Cleanup of a cancelled action must finish before its resources become available to another task.
- run returns a dict mapping task names to {"status": ..., "result": ..., "attempts": ...}. Status is success, failed, cancelled, or skipped. attempts counts started action calls. result is the action result on success, otherwise None.
- Each run starts with fresh state. A workflow cannot run concurrently with itself; raise RuntimeError. Adding tasks during a run raises RuntimeError.

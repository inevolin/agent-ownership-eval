import asyncio

async def execute(task, state, states):
    state.attempts += 1
    args = {dep: states[dep].result if states[dep].status == "success" else None for dep in task.deps}
    if task.timeout is None:
        return await task.action(args)
    async with asyncio.timeout(task.timeout):
        return await task.action(args)

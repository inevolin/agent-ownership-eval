import asyncio

async def execute(task, state, states):
    state.attempts += 1
    args = {dep: states[dep].result for dep in task.deps}
    return await task.action(args)

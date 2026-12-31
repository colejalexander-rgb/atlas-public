"""Wait for one request to the outside from a thread. Nothing here says whom to ask."""
import asyncio

def wait(work,seconds,loop=None):
    """What the coroutine gives, or TimeoutError after this many seconds. Not asyncio.run(), which would then still wait for a name
    lookup that hangs. The lookup ends by itself in a thread of its own. A loop that is given stays open for the next one."""
    async def timed():
        async with asyncio.timeout(seconds): return await work
    if loop: return loop.run_until_complete(timed())
    loop = asyncio.new_event_loop()
    try: return loop.run_until_complete(timed())
    finally: end(loop)
def end(loop):
    try: loop.run_until_complete(loop.shutdown_asyncgens())
    finally: loop.close()

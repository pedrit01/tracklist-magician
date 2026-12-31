"""
Ejecución de programas externos (yt-dlp, ffmpeg y Olaf), que se pueden cancelar, y de varios a la vez.
"""

import asyncio
import os
import signal
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Awaitable, Callable, Iterable, Sequence

# Tiempo para cerrarse por las buenas antes de forzarlo
STOP_GRACE_SECONDS = 3


@asynccontextmanager
async def running(command: Sequence[str], home: Path) -> AsyncIterator[asyncio.subprocess.Process]:
    """Lanza un programa y garantiza que al salir no queda vivo, ni él ni sus hijos.

    También al cancelar la tarea que lo espera. El programa recibe un entorno
    mínimo: no tiene por qué ver la clave de AudD.
    """
    process = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={"PATH": os.environ.get("PATH", os.defpath), "HOME": str(home), "LANG": "C.UTF-8"},
        start_new_session=True,   # grupo propio, para poder parar también a sus hijos
    )
    try:
        yield process
    finally:
        await _stop(process)


async def in_parallel[Item, Result](function: Callable[[Item], Awaitable[Result]], items: Iterable[Item],
                                    limit: int) -> list[Result]:
    """Llama a la función con cada elemento, como mucho `limit` a la vez. Si una falla, para las demás."""
    turns = asyncio.Semaphore(limit)

    async def wait_and_call(item: Item) -> Result:
        async with turns:
            return await function(item)

    try:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(wait_and_call(item)) for item in items]
    except BaseExceptionGroup as errors:
        raise errors.exceptions[0] from None
    return [task.result() for task in tasks]


async def _stop(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        _signal_group(process.pid, signal.SIGTERM)
        try:
            await asyncio.wait_for(process.wait(), STOP_GRACE_SECONDS)
        except TimeoutError:
            pass
    # El programa puede haber acabado y haber dejado algún hijo
    _signal_group(process.pid, signal.SIGKILL)
    await process.wait()


def _signal_group(group: int, signal_number: signal.Signals) -> None:
    try:
        os.killpg(group, signal_number)
    except ProcessLookupError:
        pass

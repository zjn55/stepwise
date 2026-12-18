"""同一资源同时只允许一个生成请求，重复请求直接 409（幂等第一道防线）。"""

import asyncio
from contextlib import asynccontextmanager

from ..errors import ApiError


class GenerationLock:
    def __init__(self) -> None:
        self._busy: set[str] = set()
        self._guard = asyncio.Lock()

    async def enter(self, key: str) -> bool:
        async with self._guard:
            if key in self._busy:
                return False
            self._busy.add(key)
            return True

    async def leave(self, key: str) -> None:
        async with self._guard:
            self._busy.discard(key)


lock = GenerationLock()


@asynccontextmanager
async def generation(key: str):
    if not await lock.enter(key):
        raise ApiError("GENERATION_IN_PROGRESS", 409, "正在生成，请稍后重试")
    try:
        yield
    finally:
        await lock.leave(key)

import asyncio
import time
import random
import aiohttp
from .const import BASE

class Api:
    def __init__(self, session):
        self.session = session
        self.cache = {}
        self.locks = {}
        self.sem = asyncio.Semaphore(3)

    async def get(self, path, ttl=18, **params):
        key = (path, tuple(sorted(params.items())))
        async with self.locks.setdefault(key, asyncio.Lock()):
            cached = self.cache.get(key)
            if cached and time.monotonic() - cached[0] < ttl:
                return cached[1]
            for attempt in range(3):
                retry_after = 0
                try:
                    async with self.sem, asyncio.timeout(15):
                        async with self.session.get(BASE + path, params=params) as res:
                            try:
                                retry_after = float(res.headers.get('Retry-After', '0'))
                            except ValueError:
                                pass
                            res.raise_for_status()
                            data = await res.json()
                    if not isinstance(data, dict) or 'error' in data:
                        raise ValueError(f'API error: {data}')
                    self.cache[key] = (time.monotonic(), data)
                    return data
                except (aiohttp.ClientError, TimeoutError) as exc:
                    if isinstance(exc, aiohttp.ClientResponseError) and exc.status not in (408, 429, 500, 502, 503, 504):
                        raise
                    if attempt == 2 or retry_after > 60:
                        raise
                    await asyncio.sleep(max(retry_after, 2 ** (attempt + 1)) + random.uniform(0, .5))

    async def stops(self):
        return (await self.get('/stops', ttl=3600))['stops']

    async def positions(self, agencies):
        return (await self.get('/positions/19.0,51.5,19.8,52.0', agencies=','.join(sorted(agencies))))['positions']

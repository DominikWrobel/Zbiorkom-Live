import asyncio
import time
from .const import BASE

class Api:
    def __init__(self, session):
        self.session = session
        self.cache = {}
        self.locks = {}
        self.sem = asyncio.Semaphore(6)

    async def get(self, path, ttl=18, **params):
        key = (path, tuple(sorted(params.items())))
        async with self.locks.setdefault(key, asyncio.Lock()):
            cached = self.cache.get(key)
            if cached and time.monotonic() - cached[0] < ttl:
                return cached[1]
            async with self.sem, asyncio.timeout(15):
                async with self.session.get(BASE + path, params=params) as res:
                    res.raise_for_status()
                    data = await res.json()
            if not isinstance(data, dict) or 'error' in data:
                raise ValueError(f'API error: {data}')
            self.cache[key] = (time.monotonic(), data)
            return data

    async def stops(self):
        return (await self.get('/stops', ttl=3600))['stops']

    async def positions(self, agencies):
        return (await self.get('/positions/19.0,51.5,19.8,52.0', agencies=','.join(sorted(agencies))))['positions']

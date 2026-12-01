"""Official MPK group membership; city GTFS is used only as an ID crosswalk."""
import asyncio,csv,io,zipfile,math,time
from .logic import norm
GROUP_URL='https://rozklady.lodz.pl/Home/GetMapBusStopGroupList'
GTFS_URL='https://otwarte.miasto.lodz.pl/wp-content/uploads/2025/06/GTFS.zip'
def code(v):
    v=str(v or '').strip(); return v.lstrip('0') or '0' if v.isdecimal() else v

def resolve_groups(raw, archive, stops):
    if not isinstance(raw,list): raise ValueError('Invalid group list')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        with z.open('stops.txt') as f: rows={r['stop_id']:r for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))}
    by_code={}
    for s in stops: by_code.setdefault(code(s[3]),[]).append(s)
    groups=[]
    for g in raw:
        if not isinstance(g,list) or len(g)<5 or not isinstance(g[4],list): continue
        selected={}; missing=[]
        for member in g[4]:
            sid=str(member[0]); r=rows.get(sid)
            if not r or not r.get('stop_code'): missing.append(sid); continue
            candidates=[]
            for s in by_code.get(code(r['stop_code']),[]):
                try:
                    lon,lat=s[4]; dy=(lat-float(r['stop_lat']))*111195; dx=(lon-float(r['stop_lon']))*111195*math.cos(math.radians(lat))
                    if math.hypot(dx,dy)<=150: candidates.append(s)
                except (ValueError,TypeError,KeyError): pass
            if len(candidates)>1:
                candidates=[s for s in candidates if norm(s[2])==norm(r.get('stop_name'))]
            if len(candidates)==1: selected[candidates[0][0]]=candidates[0]
            else: missing.append(sid)
        if selected: groups.append({'id':str(g[0]),'name':str(g[1]),'stops':list(selected.values()),'missing':missing})
    if not groups: raise ValueError('No matching official groups')
    return sorted(groups,key=lambda g:g['name'].casefold())

async def load_groups(hass,api):
    from homeassistant.helpers.storage import Store
    from .const import DOMAIN
    shared=hass.data.setdefault(DOMAIN,{})
    async with shared.setdefault('groups_lock',asyncio.Lock()):
        store=Store(hass,1,'zbiorkom_live.groups'); cached=await store.async_load() or {}
        if time.time()-cached.get('timestamp',0)<86400 and cached.get('groups'): return cached['groups']
        async def fetch(url,json=False):
            async with asyncio.timeout(30):
                async with api.session.get(url) as resp:
                    resp.raise_for_status(); return await resp.json(content_type=None) if json else await resp.read()
        try:
            raw,archive,stops=await asyncio.gather(fetch(GROUP_URL,True),fetch(GTFS_URL),api.stops())
            groups=await hass.async_add_executor_job(resolve_groups,raw,archive,stops)
            await store.async_save({'timestamp':time.time(),'groups':groups}); return groups
        except Exception:
            if cached.get('groups'): return cached['groups']
            raise

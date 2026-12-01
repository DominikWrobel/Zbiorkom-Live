import asyncio
import time
import logging
from datetime import time
import loggingdelta
from urllib.parse import quote
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity, UpdateFailed
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN
from .logic import normalize_departure, merge, display_route, features

async def prepare_board(hass, entry):
    cfg={**entry.data,**entry.options}; api=hass.data[DOMAIN]['api']
    async def update():
        try:
            agencies=cfg['agencies']; now=int(time.time()*1000)
            async def fetch(s): return await api.get('/stops/'+quote(s[0],safe=''),agencies=','.join(sorted(agencies)),limit=min(100,max(30,cfg['max_rows']*3)))
            results=await asyncio.gather(api.positions(agencies),*(fetch(s) for s in cfg['stops']),return_exceptions=True)
            positions=[] if isinstance(results[0],BaseException) else results[0]
            rows=[]; failed=[]; filt={x.strip().upper() for x in cfg.get('routes','').split(',') if x.strip()}
            for s,res in zip(cfg['stops'],results[1:]):
                if isinstance(res,BaseException):
                    failed.append(s[3]); logging.getLogger(__name__).debug('Stop %s failed: %r', s[3], res); continue
                for d in res['departures']:
                    row=normalize_departure(d,s,positions,now)
                    if row and row['agency'] in agencies and (not filt or row['route'].upper() in filt or row['route_id'].upper() in filt): rows.append(row)
            if len(failed)==len(cfg['stops']): raise ValueError('All stop requests failed: ' + '; '.join(f'{s[3]}: {type(r).__name__}: {r}' for s,r in zip(cfg['stops'],results[1:]) if isinstance(r,Exception)))
            return {'departures':merge(rows)[:cfg['max_rows']], 'failed_stops':failed,'positions_available':not isinstance(results[0],BaseException)}
        except Exception as exc: raise UpdateFailed(str(exc)) from exc
    coordinator=DataUpdateCoordinator(hass,logging.getLogger(__name__),name=entry.title,update_interval=timedelta(seconds=20),update_method=update)
    await coordinator.async_config_entry_first_refresh()
    return Board(coordinator,entry,cfg)

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([entry.runtime_data])

class Board(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True
    _attr_name='Odjazdy'
    _unrecorded_attributes=frozenset({'departures'})
    def __init__(self,coordinator,entry,cfg):
        super().__init__(coordinator); self.cfg=cfg
        self._attr_unique_id=entry.entry_id+'_departures'; self._attr_icon=cfg['icon']
        self._attr_device_info=DeviceInfo(identifiers={(DOMAIN,entry.entry_id)},name=cfg['name'],manufacturer='Zbiorkom Live')
    @property
    def native_value(self): return len(self.coordinator.data['departures'])
    @property
    def extra_state_attributes(self):
        return {**self.coordinator.data, **{k:self.cfg[k] for k in ('name','header_color','icon','subtitle','max_rows')},'stop_codes':[s[3] for s in self.cfg['stops']]}

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.frontend import add_extra_js_url
from pathlib import Path
from .const import DOMAIN
from .api import Api

async def async_setup(hass, config):
    data = hass.data.setdefault(DOMAIN, {})
    if not data.get('frontend'):
        await hass.http.async_register_static_paths([StaticPathConfig('/zbiorkom_live/zbiorkom-live-card.js', str(Path(__file__).parent/'frontend'/'zbiorkom-live-card.js'), False)])
        add_extra_js_url(hass, '/zbiorkom_live/zbiorkom-live-card.js?v=0.1.6')
        data['frontend']=True
    return True

async def async_setup_entry(hass, entry):
    data=hass.data.setdefault(DOMAIN,{})
    data.setdefault('api', Api(async_get_clientsession(hass)))
    from .sensor import prepare_board
    entry.runtime_data = await prepare_board(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry,['sensor'])
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True

async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry,['sensor'])

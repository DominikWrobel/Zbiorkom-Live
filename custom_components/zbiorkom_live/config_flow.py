import colorsys
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import DOMAIN, AGENCIES, DEFAULT_AGENCIES, PALETTE
from .api import Api
from .logic import norm

def color_for(hass):
    used={str(e.options.get('header_color',e.data.get('header_color',''))).lower() for e in hass.config_entries.async_entries(DOMAIN)}
    for c in PALETTE:
        if c.lower() not in used: return c
    for i in range(360):
        rgb=colorsys.hls_to_rgb((i*0.61803398875)%1, .34,.65)
        c='#'+''.join(f'{round(x*255):02x}' for x in rgb)
        if c not in used: return c
    return '#4682B4'

def fields(defaults):
    return {vol.Required('name',default=defaults.get('name','')):str,vol.Required('header_color',default=defaults.get('header_color','#4682B4')):vol.Match(r'^#[0-9a-fA-F]{6}$'),vol.Required('icon',default=defaults.get('icon','mdi:bus-stop-covered')):selector.IconSelector(),vol.Optional('subtitle',default=defaults.get('subtitle','Zbiorkom Live')):str,vol.Required('max_rows',default=defaults.get('max_rows',10)):vol.All(vol.Coerce(int),vol.Range(min=1,max=50)),vol.Required('agencies',default=defaults.get('agencies',DEFAULT_AGENCIES)):selector.SelectSelector(selector.SelectSelectorConfig(options=[{'value':k,'label':v} for k,v in AGENCIES.items()],multiple=True)),vol.Optional('routes',default=defaults.get('routes','')):str}

class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION=1
    async def async_step_user(self,user_input=None):
        return self.async_show_menu(step_id='user',menu_options=['search','group'])
    async def async_step_group(self,user_input=None):
        from .groups import load_groups
        try:
            api=self.hass.data.setdefault(DOMAIN,{}).setdefault('api',Api(async_get_clientsession(self.hass)))
            groups=await load_groups(self.hass,api)
        except Exception:
            return self.async_abort(reason='groups_failed')
        if user_input is not None:
            g=next((g for g in groups if g['id']==user_input['group_id']),None)
            if g:
                self.matches=g['stops']; self.group_name=g['name']; self.group_id=g['id']; self.group_missing=g['missing']; return await self.async_step_stops()
        opts=[{'value':g['id'],'label':f"{g['name']} ({len(g['stops'])} słupków, brak: {len(g['missing'])})"} for g in groups]
        return self.async_show_form(step_id='group',data_schema=vol.Schema({vol.Required('group_id'):selector.SelectSelector(selector.SelectSelectorConfig(options=opts,mode='dropdown'))}))
    async def async_step_search(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                api=self.hass.data.setdefault(DOMAIN,{}).setdefault('api',Api(async_get_clientsession(self.hass)))
                q=norm(user_input['query']); stops=await api.stops()
                self.matches=[s for s in stops if q and (q in norm(s[2]) or q==norm(s[3]))]
                if self.matches: return await self.async_step_stops()
                errors['base']='no_stops'
            except Exception: errors['base']='cannot_connect'
        return self.async_show_form(step_id='search',data_schema=vol.Schema({vol.Required('query'):str}),errors=errors)
    async def async_step_stops(self,user_input=None):
        if user_input is not None and user_input['stop_ids']:
            self.selected=[s for s in self.matches if s[0] in user_input['stop_ids']]
            return await self.async_step_settings()
        opts=[{'value':s[0],'label':f'{s[2]} [{s[3]}] → {s[7]} | '+', '.join(r[2] for r in s[8])} for s in self.matches[:300]]
        return self.async_show_form(step_id='stops',data_schema=vol.Schema({vol.Required('stop_ids', **({'default':[s[0] for s in self.matches]} if hasattr(self,'group_id') else {})):selector.SelectSelector(selector.SelectSelectorConfig(options=opts,multiple=True,mode='dropdown'))}))
    async def async_step_settings(self,user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=user_input['name'],data={**user_input,'stops':[s[:8] for s in self.selected], 'group_id':getattr(self,'group_id',None), 'group_missing':getattr(self,'group_missing',[])})
        return self.async_show_form(step_id='settings',data_schema=vol.Schema(fields({'name':getattr(self,'group_name',self.selected[0][2]),'header_color':color_for(self.hass)})))
    @staticmethod
    def async_get_options_flow(config_entry): return Options()

class Options(config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        if user_input is not None: return self.async_create_entry(title='',data=user_input)
        return self.async_show_form(step_id='init',data_schema=vol.Schema(fields({**self.config_entry.data,**self.config_entry.options})))

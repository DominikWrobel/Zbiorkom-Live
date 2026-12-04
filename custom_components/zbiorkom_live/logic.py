from datetime import datetime, timezone
import re
import unicodedata
import json
from pathlib import Path

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s or '').casefold().replace('ł','l')) if c.isalnum())

def display_route(agency, name):
    return '6.' if agency == 'ZGIERZ' and str(name) == '6' else str(name)

def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()

# Łódź equipment rules from the user's existing fleet classification.
AC = {1751,1861,1952,1960,1058} | {n for a,b in [(1201,1215),(1578,1599),(1881,1892),(2370,2399),(2851,2860)] for n in range(a,b+1)}
LOW = AC | {2697,2698,2699,2899,2997,2998,2999,2364,2365} | {n for a,b in [(2794,2799),(2366,2369),(2491,2498),(2542,2548),(1862,1874),(1951,1960),(1051,1060)] for n in range(a,b+1)}

# Only strip leading punctuation; preserve internal separators and registration plates.
def clean_vehicle_code(code, agency=None):
    if code is None:
        return None
    value = re.sub(r'^[\s#.+\-−–—]+', '', str(code).strip()).strip()
    if not value or not any(c.isalnum() for c in value) or value == '0':
        return None
    if agency == 'ZGIERZ' and re.fullmatch(r'[0-9]{5}', value):
        value = value[-3:]
    return value

_FLEET_FEATURES = json.loads(Path(__file__).with_name('fleet_features.json').read_text(encoding='utf-8'))

def features(model, agency=None, kind=None, code=None):
    code = clean_vehicle_code(code, agency)
    if str(kind) == '3' and code and agency in _FLEET_FEATURES:
        rules = _FLEET_FEATURES[agency]
        equipment = {**rules['defaults'], **rules['exceptions'].get(code, {})}
        return equipment.get('wheelchair_accessible'), equipment.get('air_conditioning')
    m = (model or '').lower()
    if agency == 'default' and kind == '3' and code: return True, True
    if agency == 'default' and kind == '0' and str(code).isdigit():
        n = int(code)
        if n in LOW: return True, n in AC
    if '805na' in m: return False, None
    if any(x in m for x in ('moderus gamma','122n','mgt6d','m8cn','gt6m','cityrunner','urbino','conecto','novociti','7900')):
        return True, True if 'lf06ac' in m else None
    return None, None

# Editable operator-specific display dictionary; raw API values remain intact.
_DIRECTION_MAP = json.loads(Path(__file__).with_name('directions.json').read_text(encoding='utf-8'))
ALIASES = {a: {norm(k): v for k,v in entries.items()} for a,entries in _DIRECTION_MAP.items()}

def direction(raw, agency='default'):
    raw = str(raw or '').strip()
    known = ALIASES.get(agency, {})
    if norm(raw) in known: return known[norm(raw)]
    raw = re.sub(r'\([^)]*(?:\)|$)|\[[^\]]*(?:\]|$)', ' ', raw).strip()
    if agency == 'ALEKSANDROW':
        raw = re.sub(r'^Aleksandrów Łódzki\s*[-–—]?\s*', '', raw, flags=re.I)
    raw = re.sub(r'\s*[-–—]\s*(?=(?:Dw\.|Zajezdnia|cm\.)\s*)', '|', raw, flags=re.I).split('|')[-1]
    raw = re.sub(r'\s+', ' ', re.sub(r'[-–—/\\]+', ' ', raw)).strip()
    if raw.isupper():
        raw = ' '.join(w if w in {'PKP','MDK','IKEA','CZMP','ROD','CH','CT','ŁSSE','ET'} else w.capitalize() for w in raw.split())
    return raw[:1].upper()+raw[1:]

def brigade(s):
    return str(s or '').strip().lstrip('0')

def normalize_departure(d, stop, positions, now):
    trip = d['trip']; r = trip['route']; agency = r['agency']; name = str(r['name']); scheduled = d['scheduledDeparture']; live = d.get('isRealtime') is True
    delay = d.get('delay') or 0 if live else 0
    estimated = scheduled + delay
    if d.get('isCancelled') or estimated < now - 60000: return None
    candidates = []; exact = []
    for p in positions:
        v = p.get('vehicle', {})
        if v.get('agency') != agency or str(p.get('routeName')) != name or str(v.get('type')) != str(r.get('type')): continue
        if not live or abs(now - p.get('timestamp',0)) > 120000: continue
        if not brigade(trip.get('brigade')) or brigade(trip.get('brigade')) != brigade(p.get('brigade')): continue
        if norm(direction(trip.get('headsign'), agency)) != norm(direction(p.get('headsign'), agency)): continue
        # Brigade+route+direction is usable only for near-term departures.
        if -60000 <= estimated-now <= 20*60000:
            upcoming = p.get('upcomingStops', [])
            if upcoming and scheduled >= min(x.get('scheduledDeparture',0) for x in upcoming)-30000 and scheduled <= max(x.get('scheduledDeparture',0) for x in upcoming)+20*60000:
                candidates.append(p)
        if any(norm(s.get('name')) == norm(stop[2]) and abs(s.get('scheduledDeparture',0)-scheduled) <= 30000 for s in p.get('upcomingStops', [])):
            exact.append(p)
    candidates = exact or candidates
    p = candidates[0] if len(candidates)==1 else {}; v=p.get('vehicle',{}); code=clean_vehicle_code(v.get('id'), agency); low,ac=features(v.get('model'), agency, str(r.get('type')), code)
    return dict(route=display_route(agency,name), route_id=str(r['id']), agency=agency, vehicle_type='tram' if r.get('type')==0 else 'bus' if r.get('type')==3 else 'other', headsign=direction(trip.get('headsign') or trip.get('destination',{}).get('name',''), agency), headsign_raw=trip.get('headsign') or trip.get('destination',{}).get('name',''), vehicle_match='exact' if p and exact else 'brigade' if p else None, brigade=trip.get('brigade'), theoretical_time=iso(scheduled), estimated_time=iso(estimated), delay_seconds=round(delay/1000), realtime=live, vehicle_code=code, vehicle_model=v.get('model'), wheelchair_accessible=low, air_conditioning=ac, stop_id=stop[0], stop_code=stop[3], stop_name=stop[2], vehicle_url=p.get('url'), route_color=r.get('color'))

def merge(rows):
    # Only deduplicate exact equivalent rows on the same physical stop. Never merge tram 6 with MUK 6.
    unique={}
    for r in rows:
        key=(r['stop_id'],r['agency'],r['route_id'],r['theoretical_time'],r['headsign'],r['brigade'])
        if key not in unique or r['realtime']: unique[key]=r
    return sorted(unique.values(),key=lambda r:r['estimated_time'])

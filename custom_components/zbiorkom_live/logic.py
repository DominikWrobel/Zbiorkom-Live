from datetime import datetime, timezone
import re
import unicodedata

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s or '').casefold().replace('ł','l')) if c.isalnum())

def display_route(agency, name):
    return '6.' if agency == 'ZGIERZ' and str(name) == '6' else str(name)

def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()

def features(model):
    m = (model or '').lower()
    if '805na' in m: return False, None
    if any(x in m for x in ('moderus gamma','122n','mgt6d','m8cn','gt6m','cityrunner','urbino','conecto','novociti','7900')):
        return True, True if 'lf06ac' in m else None
    return None, None

def brigade(s):
    return str(s or '').strip().lstrip('0')

def normalize_departure(d, stop, positions, now):
    trip = d['trip']; r = trip['route']; agency = r['agency']; name = str(r['name']); scheduled = d['scheduledDeparture']; live = d.get('isRealtime') is True
    delay = d.get('delay') or 0 if live else 0
    estimated = scheduled + delay
    if d.get('isCancelled') or estimated < now - 60000: return None
    candidates = []
    for p in positions:
        v = p.get('vehicle', {})
        if v.get('agency') != agency or str(p.get('routeName')) != name or str(v.get('type')) != str(r.get('type')): continue
        if not live or abs(now - p.get('timestamp',0)) > 120000: continue
        if not brigade(trip.get('brigade')) or brigade(trip.get('brigade')) != brigade(p.get('brigade')): continue
        if norm(trip.get('headsign')) != norm(p.get('headsign')): continue
        if any(norm(s.get('name')) == norm(stop[2]) and abs(s.get('scheduledDeparture',0)-scheduled) <= 30000 for s in p.get('upcomingStops', [])):
            candidates.append(p)
    p = candidates[0] if len(candidates)==1 else {}; v=p.get('vehicle',{}); low,ac=features(v.get('model'))
    return dict(route=display_route(agency,name), route_id=str(r['id']), agency=agency, vehicle_type='tram' if r.get('type')==0 else 'bus' if r.get('type')==3 else 'other', headsign=trip.get('headsign') or trip.get('destination',{}).get('name',''), brigade=trip.get('brigade'), theoretical_time=iso(scheduled), estimated_time=iso(estimated), delay_seconds=round(delay/1000), realtime=live, vehicle_code=v.get('id'), vehicle_model=v.get('model'), wheelchair_accessible=low, air_conditioning=ac, stop_id=stop[0], stop_code=stop[3], stop_name=stop[2], vehicle_url=p.get('url'), route_color=r.get('color'))

def merge(rows):
    # Only deduplicate exact equivalent rows on the same physical stop. Never merge tram 6 with MUK 6.
    unique={}
    for r in rows:
        key=(r['stop_id'],r['agency'],r['route_id'],r['theoretical_time'],r['headsign'],r['brigade'])
        if key not in unique or r['realtime']: unique[key]=r
    return sorted(unique.values(),key=lambda r:r['estimated_time'])

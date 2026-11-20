import xml.etree.ElementTree as ET
import json, math

tree = ET.parse('osm_api_test.xml')
root = tree.getroot()

nodes = {}
for n in root.findall('node'):
    nodes[n.get('id')] = (float(n.get('lat')), float(n.get('lon')))

buildings = []
roads = []

for w in root.findall('way'):
    tags = {t.get('k'): t.get('v') for t in w.findall('tag')}
    refs = [nd.get('ref') for nd in w.findall('nd')]
    coords = [nodes[r] for r in refs if r in nodes]
    if len(coords) < 2:
        continue
    if 'building' in tags:
        h = None
        if 'height' in tags:
            try: h = float(tags['height'])
            except: h = None
        if h is None and 'building:levels' in tags:
            try: h = float(tags['building:levels']) * 3.0
            except: h = None
        if h is None:
            h = 7.0
        buildings.append({'coords': coords, 'height': h, 'id': w.get('id')})
    elif 'highway' in tags:
        roads.append({'coords': coords})

# referans lat/lon -> lokal metre
all_lat = [c[0] for b in buildings for c in b['coords']] + [c[0] for r in roads for c in r['coords']]
all_lon = [c[1] for b in buildings for c in b['coords']] + [c[1] for r in roads for c in r['coords']]
lat0 = (min(all_lat)+max(all_lat))/2 if all_lat else 0
lon0 = (min(all_lon)+max(all_lon))/2 if all_lon else 0
mlat = 111320.0
mlon = 111320.0*math.cos(math.radians(lat0))

def proj(lat, lon):
    return [(lon-lon0)*mlon, (lat-lat0)*mlat]

for b in buildings:
    b['poly'] = [proj(c[0], c[1]) for c in b['coords']]
    del b['coords']
for r in roads:
    r['poly'] = [proj(c[0], c[1]) for c in r['coords']]
    del r['coords']

data = {'buildings': buildings, 'roads': roads}
with open('evler3d_data.json', 'w') as f:
    json.dump(data, f)
print('buildings', len(buildings), 'roads', len(roads))

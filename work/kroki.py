import json, math, sys, time, urllib.request, urllib.parse

UA = "losmanchos-kroki/1.0 (research; contact: lo@example.com)"
BBOX = "40.73,29.33,40.80,29.45"  # Darica
MIRRORS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
Q = f'''[out:json][timeout:40];
way["name"="Mevlana Caddesi"]({BBOX})->.m;
(.m; way(around.m:120)["highway"]; node(around.m:150)["amenity"];);
out geom;'''

def post(url, data, t=60):
    req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": data}).encode(),
                                 headers={"User-Agent": UA})
    return json.load(urllib.request.urlopen(req, timeout=t))

data = None
for rnd in range(3):
    for m in MIRRORS:
        try:
            data = post(m, Q); print("OK", m); break
        except Exception as e:
            print("ERR", m, e)
    if data: break
    time.sleep(5 * (rnd + 1))
if not data or not data.get("elements"):
    sys.exit("Veri yok: ağ/mirror erişimi başarısız")

els = data["elements"]
pts = [(p["lat"], p["lon"]) for e in els if e["type"] == "way" for p in e.get("geometry", [])]
pts += [(e["lat"], e["lon"]) for e in els if e["type"] == "node"]
la0 = sum(p[0] for p in pts) / len(pts)
k = math.cos(math.radians(la0))
xs = [p[1] * k for p in pts]; ys = [p[0] for p in pts]
x0, y0 = min(xs), max(ys)
S = 900 / max(max(xs) - x0, y0 - min(ys))
X = lambda lon: (lon * k - x0) * S + 20
Y = lambda lat: (y0 - lat) * S + 20

out = ['<svg xmlns="http://www.w3.org/2000/svg" width="940" height="940" style="background:#fff">']
for e in els:
    if e["type"] == "way":
        main = e["tags"].get("name") == "Mevlana Caddesi"
        d = " ".join(f"{X(p['lon']):.1f},{Y(p['lat']):.1f}" for p in e["geometry"])
        out.append(f'<polyline points="{d}" fill="none" stroke="{"#d00" if main else "#888"}" stroke-width="{4 if main else 1.5}"/>')
        if e["tags"].get("name"):
            p = e["geometry"][len(e["geometry"]) // 2]
            out.append(f'<text x="{X(p["lon"]):.0f}" y="{Y(p["lat"]):.0f}" font-size="10">{e["tags"]["name"]}</text>')
    else:
        out.append(f'<circle cx="{X(e["lon"]):.1f}" cy="{Y(e["lat"]):.1f}" r="4" fill="#06c"/>')
        out.append(f'<text x="{X(e["lon"])+6:.0f}" y="{Y(e["lat"]):.0f}" font-size="10" fill="#06c">{e.get("tags",{}).get("name", e.get("tags",{}).get("amenity",""))}</text>')
out.append("</svg>")
open("kroki.svg", "w").write("\n".join(out))
print("yazıldı: kroki.svg", len(els), "öğe")

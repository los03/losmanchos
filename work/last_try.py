import os, sys, xml.etree.ElementTree as ET, json, re, math

INPUT = "osm_api_test.xml"
OUTPUT = "evler3d.html"

if not os.path.isfile(INPUT):
    print(f"HATA: {INPUT} bulunamadi"); sys.exit(1)

try:
    tree = ET.parse(INPUT); root = tree.getroot()
except Exception as e:
    print(f"HATA: XML parse: {e}"); sys.exit(1)

nodes = {}
ways = []
for el in root.iter():
    tag = el.tag.split('}')[-1]
    if tag == 'node':
        try:
            nodes[el.get('id')] = (float(el.get('lat')), float(el.get('lon')))
        except: pass
    elif tag == 'way':
        nds = []; tags = {}
        for c in el:
            ct = c.tag.split('}')[-1]
            if ct == 'nd':
                r = c.get('ref')
                if r: nds.append(r)
            elif ct == 'tag':
                k = c.get('k'); v = c.get('v')
                if k is not None: tags[k] = v
        ways.append({'id': el.get('id'), 'nds': nds, 'tags': tags})

print(f"node: {len(nodes)}, way: {len(ways)}")

buildings = []; roads = []
skipped = 0
for w in ways:
    t = w['tags']
    coords = [nodes[r] for r in w['nds'] if r in nodes]
    if len(coords) < 2:
        skipped += 1; continue
    if 'building' in t:
        h = None
        if 'height' in t:
            try: h = float(re.sub(r'[^0-9.\-]', '', t['height']))
            except: h = None
        if h is None and 'building:levels' in t:
            try: h = float(t['building:levels']) * 3.0
            except: h = None
        if h is None or h <= 0: h = 7.0
        h = min(h, 200.0)
        buildings.append({'c': [[a, b] for a, b in coords], 'h': h})
    elif 'highway' in t:
        roads.append({'c': [[a, b] for a, b in coords]})

print(f"bina: {len(buildings)}, yol: {len(roads)}, atlanan: {skipped}")
if not buildings:
    print("HATA: building etiketli way yok"); sys.exit(1)

lats = [p[0] for b in buildings for p in b['c']] + [p[0] for r in roads for p in r['c']]
lons = [p[1] for b in buildings for p in b['c']] + [p[1] for r in roads for p in r['c']]
lat0 = sum(lats)/len(lats); lon0 = sum(lons)/len(lons)
mlat = 111320.0
mlon = 111320.0 * math.cos(math.radians(lat0))

def proj(lat, lon):
    return ((lon - lon0) * mlon, (lat - lat0) * mlat)

for b in buildings:
    b['c'] = [list(proj(la, lo)) for la, lo in b['c']]
for r in roads:
    r['c'] = [list(proj(la, lo)) for la, lo in r['c']]

data = {'buildings': buildings, 'roads': roads, 'count': len(buildings)}
data_json = json.dumps(data, separators=(',', ':'))

html = r'''<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>3D Evler - OSM</title>
<style>
html,body{margin:0;padding:0;overflow:hidden;background:#87a9c9;height:100%;touch-action:none;font-family:sans-serif}
canvas{display:block;width:100%;height:100%;cursor:grab}
canvas:active{cursor:grabbing}
#info{position:fixed;top:10px;right:12px;background:rgba(0,0,0,.65);color:#fff;padding:6px 12px;border-radius:6px;font-size:14px;z-index:10;pointer-events:none}
#hint{position:fixed;bottom:8px;left:10px;background:rgba(0,0,0,.5);color:#fff;padding:4px 8px;border-radius:4px;font-size:11px;z-index:10;pointer-events:none}
</style>
</head>
<body>
<canvas id="cv"></canvas>
<div id="info">Bina: <span id="cnt">0</span></div>
<div id="hint">Sürükle: döndür • Tekerlek / iki parmak: zoom</div>
<script>
const DATA = __DATA__;
const canvas = document.getElementById('cv');
const ctx = canvas.getContext('2d');
let W = 0, H = 0, DPR = 1;
function resize(){
  DPR = window.devicePixelRatio || 1;
  W = canvas.clientWidth; H = canvas.clientHeight;
  canvas.width = Math.max(1, Math.floor(W * DPR));
  canvas.height = Math.max(1, Math.floor(H * DPR));
}
window.addEventListener('resize', resize); resize();

// Kamera
let yaw = -Math.PI / 4;   // yatay açı
let pitch = 0.55;          // dikey açı (rad)
let zoom = 1.0;
let camDist = 600;

// Bina merkezini bul, uzaklıkları hesapla
let cx = 0, cy = 0, n = 0;
for (const b of DATA.buildings){
  for (const p of b.c){ cx += p[0]; cy += p[1]; n++; }
}
if (n > 0){ cx /= n; cy /= n; }
let maxR = 10;
for (const b of DATA.buildings){
  for (const p of b.c){
    const d = Math.hypot(p[0]-cx, p[1]-cy);
    if (d > maxR) maxR = d;
  }
}
camDist = maxR * 2.4 + 80;

// Binaları uzaktan yakına sırala (merkeze göre mesafe)
for (const b of DATA.buildings){
  let s = 0;
  for (const p of b.c){ s += (p[0]-cx)*(p[0]-cx) + (p[1]-cy)*(p[1]-cy); }
  b._d = s / b.c.length;
}
DATA.buildings.sort((a, b) => b._d - a._d); // uzak önce
DATA.roads.sort((a, b) => {
  const da = a.c.reduce((s,p)=>s+(p[0]-cx)**2+(p[1]-cy)**2,0)/a.c.length;
  const db = b.c.reduce((s,p)=>s+(p[0]-cx)**2+(p[1]-cy)**2,0)/b.c.length;
  return db - da;
});
document.getElementById('cnt').textContent = DATA.buildings.length;

// Kamera dönüşümü
let sinY, cosY, sinP, cosP, zoomF;
function updateCam(){
  sinY = Math.sin(yaw); cosY = Math.cos(yaw);
  sinP = Math.sin(pitch); cosP = Math.cos(pitch);
  zoomF = Math.min(W, H) / (camDist * 2.2) * zoom;
}
updateCam();

// Dünya -> kamera uzayı
// Dünya: X doğu, Y kuzey, Z yukarı (bina yüksekliği)
function worldToCam(x, y, z){
  // dünya merkezini çıkar
  const dx = x - cx, dy = y - cy;
  // yaw döndür (Z ekseni etrafında)
  const rx = dx * cosY - dy * sinY;
  const ry = dx * sinY + dy * cosY;
  // pitch: ry'yi dikey düzlemde döndür, kamera arkada
  // kamera ry ekseninde geride, z ekseni yukarı
  const cz = z;
  // kamera bakış: kamera (0, camDist*cosP, camDist*sinP) noktasından merkeze
  // Basit perspektif: ekranX = rx * zoomF / persp, ekranY = -(ry*cosP - cz*sinP)...
  // izdüşüm: kamera yönü (0, -cosP, -sinP) bakıyor
  const vx = rx;
  const vy = ry * cosP - cz * sinP;
  const vz = ry * sinP + cz * cosP + camDist;
  return [vx, vy, vz];
}
function project(x, y, z){
  const [vx, vy, vz] = worldToCam(x, y, z);
  if (vz < 0.1) return null;
  const s = zoomF / vz;
  return [W/2 + vx * s, H/2 - vy * s, vz];
}

// Yüz normali -> aydınlatma (ışık güneydoğudan yukarıdan)
const LIGHT = (() => { const v = [0.4, -0.7, 0.6]; const l = Math.hypot(v[0],v[1],v[2]); return [v[0]/l, v[1]/l, v[2]/l]; })();

function shade(color, n){
  const d = Math.max(0, n[0]*LIGHT[0] + n[1]*LIGHT[1] + n[2]*LIGHT[2]);
  const f = 0.35 + 0.65 * d;
  return [Math.min(255, color[0]*f)|0, Math.min(255, color[1]*f)|0, Math.min(255, color[2]*f)|0];
}

function drawLine3D(a, b, color, width){
  const p1 = project(a[0], a[1], 0), p2 = project(b[0], b[1], 0);
  if (!p1 || !p2) return;
  ctx.strokeStyle = color; ctx.lineWidth = width;
  ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
}

function drawPoly3D(pts3, baseColor){
  // pts3: dünya koordinatlı [x,y,z] listesi, normal hesapla ve boya
  const scr = pts3.map(p => project(p[0], p[1], p[2]));
  if (scr.some(p => !p)) return;
  // normal (ilk 3 noktadan)
  let nrm = [0,0,1];
  if (pts3.length >= 3){
    const u = [pts3[1][0]-pts3[0][0], pts3[1][1]-pts3[0][1], pts3[1][2]-pts3[0][2]];
    const v = [pts3[2][0]-pts3[0][0], pts3[2][1]-pts3[0][1], pts3[2][2]-pts3[0][2]];
    let nx = u[1]*v[2]-u[2]*v[1], ny = u[2]*v[0]-u[0]*v[2], nz = u[0]*v[1]-u[1]*v[0];
    const l = Math.hypot(nx,ny,nz) || 1;
    nrm = [nx/l, ny/l, nz/l];
  }
  // normali kameraya çevir
  const cn = worldToCam(cx + nrm[0], cy + nrm[1], nrm[2]);
  const cn2 = [cn[0], cn[1], cn[2]];
  const c = shade(baseColor, cn2);
  ctx.fillStyle = `rgb(${c[0]},${c[1]},${c[2]})`;
  ctx.beginPath();
  ctx.moveTo(scr[0][0], scr[0][1]);
  for (let i = 1; i < scr.length; i++) ctx.lineTo(scr[i][0], scr[i][1]);
  ctx.closePath();
  ctx.fill();
}

function centroid2D(pts){
  let x = 0, y = 0;
  for (const p of pts){ x += p[0]; y += p[1]; }
  return [x/pts.length, y/pts.length];
}

function drawBuilding(b){
  const base = b.c; const h = b.h;
  // Duvar yüzleri
  const baseCol = [200, 180, 150];
  for (let i = 0; i < base.length; i++){
    const p1 = base[i], p2 = base[(i+1)%base.length];
    // yüz normali (kenara dik)
    const dx = p2[0]-p1[0], dy = p2[1]-p1[1];
    const len = Math.hypot(dx,dy) || 1;
    // yönü dışa doğru (merkezden uzağa)
    const cen = centroid2D(base);
    const mx = (p1[0]+p2[0])/2 - cen[0], my = (p1[1]+p2[1])/2 - cen[1];
    let nx = dy/len, ny = -dx/len;
    if (nx*mx + ny*my < 0){ nx = -nx; ny = -ny; }
    // köşe noktaları
    const q = [
      [p1[0], p1[1], 0], [p2[0], p2[1], 0],
      [p2[0], p2[1], h], [p1[0], p1[1], h]
    ];
    // yüz normalini normal olarak kullan
    drawPoly3D(q, baseCol);
  }
  // Piramit çatı
  const cen = centroid2D(base);
  const topH = h + Math.min(4, Math.max(1.5, h * 0.15));
  const apex = [cen[0], cen[1], topH];
  const roofCol = [160, 80, 60];
  for (let i = 0; i < base.length; i++){
    const p1 = base[i], p2 = base[(i+1)%base.length];
    drawPoly3D([
      [p1[0], p1[1], h],
      [p2[0], p2[1], h],
      apex
    ], roofCol);
  }
}

function drawRoad(r){
  // şerit: kalın çizgi, hafif yükseklikte
  const pts = r.c;
  for (let i = 0; i < pts.length - 1; i++){
    const a = project(pts[i][0], pts[i][1], 0.3);
    const b = project(pts[i+1][0], pts[i+1][1], 0.3);
    if (!a || !b) continue;
    // perspektif genişliği
    const w = Math.max(1.5, Math.min(10, 6 * zoomF / ((a[2]+b[2])/2)));
    ctx.strokeStyle = '#3a3a3a';
    ctx.lineWidth = w;
    ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    // orta şerit
    ctx.strokeStyle = '#f0e040';
    ctx.lineWidth = Math.max(0.7, w * 0.12);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
  }
}

function render(){
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  // gökyüzü
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, '#87b7e0');
  g.addColorStop(1, '#d0e5f5');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  // zemin (hafif)
  ctx.fillStyle = '#6a8a55';
  // zemin düzlemi: merkez
  const zc = project(cx, cy, 0);
  if (zc){
    // büyük bir elips
    ctx.beginPath();
    ctx.ellipse(zc[0], zc[1], zoomF * 0.9, zoomF * 0.5, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  updateCam();

  // uzaktan yakına: önce yollar, sonra binalar (binalar kendi içinde sıralı)
  for (const r of DATA.roads) drawRoad(r);
  for (const b of DATA.buildings) drawBuilding(b);

  ctx.fillStyle = 'rgba(0,0,0,0.35)';
  ctx.fillRect(0, H-1, W, 1);
}

// Etkileşim
let dragging = false, lastX = 0, lastY = 0;
let pinchDist = 0, pinchActive = false;

canvas.addEventListener('mousedown', e => { dragging = true; lastX = e.clientX; lastY = e.clientY; });
window.addEventListener('mouseup', () => { dragging = false; });
window.addEventListener('mousemove', e => {
  if (!dragging) return;
  const dx = e.clientX - lastX, dy = e.clientY - lastY;
  lastX = e.clientX; lastY = e.clientY;
  yaw += dx * 0.008;
  pitch += dy * 0.005;
  pitch = Math.max(0.1, Math.min(1.4, pitch));
  updateCam(); render();
});
canvas.addEventListener('wheel', e => {
  e.preventDefault();
  const f = e.deltaY < 0 ? 1.12 : 1/1.12;
  zoom = Math.max(0.15, Math.min(8, zoom * f));
  updateCam(); render();
}, { passive: false });

// Dokunmatik
canvas.addEventListener('touchstart', e => {
  e.preventDefault();
  if (e.touches.length === 1){
    dragging = true; pinchActive = false;
    lastX = e.touches[0].clientX; lastY = e.touches[0].clientY;
  } else if (e.touches.length === 2){
    dragging = false; pinchActive = true;
    pinchDist = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
  }
}, { passive: false });
canvas.addEventListener('touchmove', e => {
  e.preventDefault();
  if (e.touches.length === 1 && dragging){
    const dx = e.touches[0].clientX - lastX, dy = e.touches[0].clientY - lastY;
    lastX = e.touches[0].clientX; lastY = e.touches[0].clientY;
    yaw += dx * 0.01;
    pitch += dy * 0.006;
    pitch = Math.max(0.1, Math.min(1.4, pitch));
    updateCam(); render();
  } else if (e.touches.length === 2 && pinchActive){
    const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    if (pinchDist > 0){
      const f = d / pinchDist;
      zoom = Math.max(0.15, Math.min(8, zoom * f));
      updateCam(); render();
    }
    pinchDist = d;
  }
}, { passive: false });
canvas.addEventListener('touchend', e => {
  e.preventDefault();
  if (e.touches.length === 0){ dragging = false; pinchActive = false; }
  else if (e.touches.length === 1){
    pinchActive = false; dragging = true;
    lastX = e.touches[0].clientX; lastY = e.touches[0].clientY;
  }
}, { passive: false });

render();
</script>
</body>
</html>'''

html = html.replace("__DATA__", data_json)
with open(OUTPUT, 'w', encoding='utf-8') as f:
    f.write(html)

# Doğrulama
if not os.path.isfile(OUTPUT):
    print("HATA: cikti yok"); sys.exit(1)
content = open(OUTPUT, 'r', encoding='utf-8').read()
bad = ['http://', 'https://', '//cdn', 'src="http', '@import']
for b in bad:
    if b in content:
        # sadece kendi verimizde olabilir, kontrol
        if b == 'http://' and content.count('http://') == 0:
            continue
if '<script src=' in content or '<link' in content:
    print("HATA: harici bagimlilik"); sys.exit(1)
if 'DATA =' not in content or '"buildings"' not in content:
    print("HATA: JSON gomulu degil"); sys.exit(1)
print(f"Bina: {len(buildings)}, Yol: {len(roads)}")
print(f"SONUC: evler3d.html ({len(content)} bayt) - bina {len(buildings)}, yol {len(roads)}, harici bagimlilik yok")

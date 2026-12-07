"""ORB: beyin sayfasında canlı sürü küresi (curl noise + sürü bağı + yumuşak cam duvar + additive parıltı).
Yapısal kontroller + Node ile gerçek davranış (duvarda yığılmama, komşuların aynı akışı paylaşması)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
T = (ROOT / "tools" / "beyin_template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")


def _orb_src():
    return T[T.index("/*ORB:BEGIN*/"):T.index("/*ORB:END*/")]


def test_orb_yapi_arka_katman_ve_kapatma():
    assert T.index('id="orbw"') < T.index('<canvas id="c">')      # graf canvas'ının ARKASINDA
    assert "pointer-events:none" in T.split('id="orbcss"')[1].split("</style>")[0]
    assert "/[?&]orb\\b/.test(location.search)" in T and "body.orboff #orbw{display:none}" in T  # orb varsayılan kapalı, ?orb açar
    assert T.count("<script>") == T.count("</script>")


def test_orb_ek_raf_dongusu_yok_mevcut_donguye_baglanir():
    src = _orb_src()
    assert src.count("requestAnimationFrame(") == 0 or "window.requestAnimationFrame=function(cb)" in src
    assert "raf.call(window,function(ts){try{tick(ts)}catch(e){}cb(ts)})" in src   # hata ana döngüyü bozmaz
    assert "</script><script>\n/*ORB:BEGIN*/" in T                                  # smoke birleştirmesi için bitişik


def test_orb_ozellikler_additive_curl_yumusak_duvar():
    src = _orb_src()
    assert '"lighter"' in src and "createRadialGradient" in src                    # additive + yumuşak sprite
    assert "fa=Math.atan2(fy,fx)" in src and "n2(u,v+E)-n2(u,v-E)" in src          # curl noise (diverjanssız)
    assert "cxn=n2(T*.05,1.3)*.1" in src                                           # sürü bağı: ortak sürüklenen merkez
    assert "function wall(x,y)" in src and "1-Math.exp(" in src                    # yumuşak cam duvar (yalnız yarıçap sıkışır)
    assert "p.bx" in src and "p.x=w[0]" in src                                     # konum biriktirilmez -> şeride çökmez


def test_orb_okunabilirlik_normalde_arka_planda_videoda_one_cikar():
    css = T.split('id="orbcss"')[1].split("</style>")[0]
    assert "opacity:.4;" in css and "body.short #orbw{opacity:.9}" in css


NODE_TEST = r"""
const vm=require('vm');const src=%s;
const ctx={fillRect(){},drawImage(){},createRadialGradient(){return{addColorStop(){}}},fillStyle:'',globalAlpha:1,globalCompositeOperation:''};
const mkc=()=>({getContext:()=>ctx,width:0,height:0,style:{}});
const sb={console,Math,Date,Uint8Array,innerWidth:800,innerHeight:600,devicePixelRatio:1,location:{search:''},
 matchMedia:()=>({matches:false}),addEventListener(){},
 document:{hidden:false,body:{classList:{add(){}}},documentElement:{},getElementById:(id)=>id==='orb'?mkc():{style:{}},createElement:()=>mkc()},
 performance:{now:()=>0}};
sb.window=sb;vm.createContext(sb);vm.runInContext(src+'/*ORB:END*/',sb);
const o=sb.__orb;if(!o)throw new Error('orb kurulmadı');
let worst=0,edge=0,fin=true,cx0=0,cy0=0;
for(let i=0;i<1500;i++){o.step(0.016,1)}
const ps=o.ps;
for(const p of ps){const r=Math.hypot(p.x,p.y);worst=Math.max(worst,r);if(r>0.88)edge++;if(!isFinite(p.x+p.y+p.vx+p.vy))fin=false;cx0+=p.x;cy0+=p.y}
cx0/=ps.length;cy0/=ps.length;
let near=0,nn=0,far=0,nf=0,sp=0;
for(let i=0;i<ps.length;i++){const a=ps[i];sp+=Math.hypot(a.vx,a.vy);
 for(let j=i+1;j<ps.length;j+=3){const b=ps[j],d=Math.hypot(a.x-b.x,a.y-b.y);
  const ma=Math.hypot(a.vx,a.vy),mb=Math.hypot(b.vx,b.vy);if(ma<1e-4||mb<1e-4)continue;
  const c=(a.vx*b.vx+a.vy*b.vy)/(ma*mb);
  if(d<0.08){near+=c;nn++}else if(d>0.5){far+=c;nf++}}}
console.log(JSON.stringify({worst,edge:edge/ps.length,fin,cent:Math.hypot(cx0,cy0),speed:sp/ps.length,near:near/nn,far:far/nf,nn}));
"""


@pytest.mark.skipif(not NODE, reason="node yok")
def test_orb_davranis_yigilma_yok_komsular_ayni_akis():
    code = NODE_TEST % json.dumps(_orb_src())
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    m = json.loads(r.stdout.strip().splitlines()[-1])
    assert m["fin"] and m["worst"] <= 0.975                       # hepsi cam duvarın içinde, NaN yok
    assert m["edge"] < 0.15                                       # kenarda garip yığılma yok
    assert m["cent"] < 0.35                                       # sürü bağlı: dağılıp kaçmıyor
    assert m["speed"] > 0.02                                      # canlı: hareket ediyor
    assert m["nn"] > 200 and m["near"] > m["far"] + 0.15          # yakın parçacıklar hız vektörünü paylaşıyor

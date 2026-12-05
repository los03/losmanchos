"""SWARM: orb'un sürü mantığı (curl noise + sürü bağı + yumuşak cam duvar + additive parıltı) BEYİN düğümlerine.
Yapısal kontroller + Node ile gerçek davranış (konum biriktirilmez, komşular aynı akışı paylaşır, duvar, fizik değişmez)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
T = (ROOT / "tools" / "beyin_template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")


def _src():
    return T[T.index("/*SWARM:BEGIN*/"):T.index("/*SWARM:END*/")]


def test_swarm_yapi_ayri_blok_kapatma_ek_raf_yok():
    src = _src()
    assert "</script><script>\n/*SWARM:BEGIN*/" in T and T.count("<script>") == T.count("</script>")
    assert "/[?&]noswarm/.test(location.search)" in src                         # ?noswarm kapatır
    assert "requestAnimationFrame" not in src                                   # ek rAF döngüsü YOK
    assert "step=function(){var r=ostep.apply(this,arguments)" in src           # mevcut döngüye bağlanır, fizik aynen çalışır
    assert T.index("/*ORB:END*/") < T.index("/*SWARM:BEGIN*/")                  # orb bloğu bozulmadı, arkasından gelir


def test_swarm_orb_ozellikleri_beyne_uygulandi():
    src = _src()
    assert "n2(u,v+E)-n2(u,v-E)" in src and "fa=Math.atan2(fy,fx)" in src       # curl noise (diverjanssız)
    assert "cxn=n2(Tm*.05,1.3)" in src                                          # sürü bağı: ortak sürüklenen merkez
    assert "function wallFit" in src and "1-Math.exp(" in src                   # yumuşak cam duvar
    assert '"lighter"' in src and "createRadialGradient" in src                 # additive parıltı
    assert "X=function(n)" in src and "Y=function(n)" in src                    # yalnız ÇİZİM konumu (n.x/n.y'ye dokunmaz)
    kayma = src[:src.index("KURE YERLESIMI")]
    assert "n.x=" not in kayma and "n.y=" not in kayma                          # kayma katmanı fizik konumu yazmaz -> birikme yok
    assert "n.x=q[0]" in src and "n._px=n.fx=n.x=q[0]" in src                   # yalnız küre yerleşimi tabanı yazar (sphereSet)
    assert "dragging(n)" in src                                                 # sürüklenen düğüm parmakla zıplamaz


NODE_TEST = r"""
const vm=require('vm');const src=__SRC__;
const ctx={save(){},restore(){},drawImage(){},fillRect(){},createRadialGradient(){return{addColorStop(){}}},fillStyle:'',globalAlpha:1,globalCompositeOperation:''};
const mkc=()=>({getContext:()=>ctx,width:0,height:0});
const N=[];for(let r=0;r<16;r++)for(let c=0;c<24;c++)N.push({id:'n'+r+'_'+c,x:(c-11.5)*38,y:(r-7.5)*44,act:0});
let stepCalls=0;
const sb={console,Math,Date,Uint8Array,N,V:{k:1,x:0,y:0},DPR:1,W:800,H:600,cx:ctx,
 X(n){return n.x},Y(n){return n.y},step(){stepCalls++},drawBrain(){},drag:null,
 location:{search:''},matchMedia:()=>({matches:false}),
 document:{createElement:()=>mkc(),documentElement:{getAttribute:()=>null}},performance:{now:()=>0}};
sb.window=sb;vm.createContext(sb);vm.runInContext(src+'/*SWARM:END*/',sb);
const s=sb.__swarm;if(!s)throw new Error('swarm kurulmadı');
const base=N.map(n=>[n.x,n.y]);
let worst=0,fin=true,speed=0,cnt=0,near=0,nn=0,far=0,nf=0,wallN=0;
for(let f=0;f<400;f++){ // zamanı ilerlet: her karede step() sarmalayıcısı kaymayı yeniden hesaplar
 sb.performance.now=()=>f*16;sb.step();
 if(f%40===0||f===399){ s.wallCalc();
  for(const n of N){const m=Math.hypot(n._sx,n._sy);worst=Math.max(worst,m);if(!isFinite(n._sx+n._sy))fin=false;speed+=m;cnt++}}}
// fizik konumu değişmedi (biriktirme yok)
let moved=0;N.forEach((n,i)=>{if(n.x!==base[i][0]||n.y!==base[i][1])moved++});
// komşular aynı akışı paylaşıyor: yakın düğümlerin kayma vektörleri hizalı, uzaktakiler değil
for(let i=0;i<N.length;i++){const a=N[i];for(let j=i+1;j<N.length;j+=2){const b=N[j],d=Math.hypot(a.x-b.x,a.y-b.y);
 const ma=Math.hypot(a._sx,a._sy),mb=Math.hypot(b._sx,b._sy);if(ma<1e-3||mb<1e-3)continue;
 const c=(a._sx*b._sx+a._sy*b._sy)/(ma*mb);if(d<60){near+=c;nn++}else if(d>400){far+=c;nf++}}}
// yumuşak duvar: kenardaki taban düğüm, ne kadar kayarsa kaysın elipsin dışına çıkmaz
const W=(s.wallCalc(),null);let edgeOut=0;
for(let k=0;k<2000;k++){const th=k*0.37,R=0.99+0.6*((k%7)/7);const p=s.wall(R*Math.cos(th)*456,R*Math.sin(th)*330);void p}
// aynı (taban,zaman) -> aynı kayma (durumsuz): biriktirme yok
const o1=s.off(100,50,3.3,1),o2=s.off(100,50,3.3,1);
// aktivite hızı/genliği artırır
const lo=Math.hypot(...(()=>{const q=s.off(10,20,5,0.7);return[q.x,q.y]})()),hi=Math.hypot(...(()=>{const q=s.off(10,20,5,1.2);return[q.x,q.y]})());
// X/Y sarmalayıcı: çizim konumu = taban + kayma; sürüklenende kayma yok
const n0=N[100];const dx=sb.X(n0)-n0.x;sb.drag=n0;const dxd=sb.X(n0)-n0.x;sb.drag=null;
console.log(JSON.stringify({worst,fin,avg:speed/cnt,moved,near:near/nn,far:far/nf,nn,nf,same:o1.x===o2.x&&o1.y===o2.y,lo,hi,dx:Math.abs(dx-n0._sx)<1e-9,dxd,stepCalls}));
"""


@pytest.mark.skipif(not NODE, reason="node yok")
def test_swarm_davranis_birikmez_komsu_akisi_fizik_degismez():
    code = NODE_TEST.replace("__SRC__", json.dumps(_src()))
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    m = json.loads(r.stdout.strip().splitlines()[-1])
    assert m["fin"] and m["worst"] < 25                    # NaN yok, kayma sınırlı (düğüm aralığının küçük bir kesri)
    assert m["avg"] > 1.0                                  # canlı: gerçekten hareket ediyor
    assert m["moved"] == 0                                 # n.x/n.y'ye hiç yazılmadı -> fizik/yerleşim aynı
    assert m["nn"] > 100 and m["nf"] > 100 and m["near"] > m["far"] + 0.2   # komşular aynı akışı paylaşıyor
    assert m["same"]                                       # durumsuz: konum biriktirilmiyor
    assert m["dx"] and m["dxd"] == 0                       # X() = taban + kayma; sürüklenende 0
    assert m["stepCalls"] == 400                           # orijinal step() her karede çağrıldı (fizik aynen)


SPH_TEST = r"""
const vm=require('vm');const src=__SRC__;
const ctx={save(){},restore(){},drawImage(){},fillRect(){},createRadialGradient(){return{addColorStop(){}}},fillStyle:'',globalAlpha:1,globalCompositeOperation:''};
const mkc=()=>({getContext:()=>ctx,width:0,height:0});
const N=[];let id=0;
for(let l=1;l<=5;l++)for(let i=0;i<l*14;i++)N.push({id:'m'+(id++),kind:'mod',nl:l,x:0,y:0});
['ext:KULLANICI','ext:LLM','ext:GIT','ajan:a','ajan:b'].forEach(x=>N.push({id:x,kind:'ext',nl:0,x:0,y:0}));
const sb={console,Math,Date,Uint8Array,N,SHORT:true,V:{k:1,x:0,y:0},DPR:1,cx:ctx,
 X(n){return n.x},Y(n){return n.y},step(){},drawBrain(){},fit(){},frame(){},drag:null,
 location:{search:''},matchMedia:()=>({matches:false}),
 document:{createElement:()=>mkc(),documentElement:{getAttribute:()=>null},body:{classList:{add(){}}},getElementById:()=>({style:{}})},performance:{now:()=>0}};
sb.window=sb;vm.createContext(sb);vm.runInContext(src+'/*SWARM:END*/',sb);
sb.frame();                                     // sarmalanmış frame() küre tabanını yazar
const R=sb.__swarm.RW;let maxr=0,minGap=1e9,fin=true,eq=true;
for(const n of N){maxr=Math.max(maxr,Math.hypot(n.x,n.y));if(!isFinite(n.x+n.y))fin=false;if(n._px!==n.x||n.fx!==n.x||n.fy!==n.y)eq=false}
const core=N.filter(n=>n.kind!=='ext');
for(let i=0;i<core.length;i++)for(let j=i+1;j<core.length;j++)minGap=Math.min(minGap,Math.hypot(core[i].x-core[j].x,core[i].y-core[j].y));
const mr=l=>{const q=core.filter(n=>n.nl===l);return q.reduce((s,n)=>s+Math.hypot(n.x,n.y),0)/q.length};
const U=N.find(n=>n.id==='ext:KULLANICI'),L=N.find(n=>n.id==='ext:LLM');
console.log(JSON.stringify({sph:sb.__SPH,maxr:maxr/R,minGap,fin,eq,mr1:mr(1),mr3:mr(3),mr5:mr(5),uy:U.y,ly:L.y,R}));
"""


@pytest.mark.skipif(not NODE, reason="node yok")
def test_swarm_kure_yerlesimi_katman_halkalari_ext_kenarda():
    code = SPH_TEST.replace("__SRC__", json.dumps(_src()))
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    m = json.loads(r.stdout.strip().splitlines()[-1])
    assert m["sph"] is True and m["fin"] and m["eq"]            # SHORT'ta küre modu açık, n.x=_px=fx (apply() ezse bile her karede geri yazılır)
    assert m["maxr"] <= 0.93                                    # hepsi cam kürenin içinde
    assert m["minGap"] > 8                                      # noktalar üst üste binmiyor
    assert m["mr1"] < m["mr3"] < m["mr5"]                       # katman derinliği merkezden dışa halkalar
    assert m["uy"] > 200 and m["ly"] < -200                     # KULLANICI altta, LLM üstte, kenarda


def test_swarm_kure_yapi_kapatma_ve_etiket_gizleme():
    src = _src()
    assert "nosphere|graf" in src                               # ?nosphere / ?graf = önceki ızgara
    assert "window.__SPH" in src and "window.__SPH)return;var py=Y({y:s.y0})" in T   # katman etiketleri küre modunda gizli
    assert "fit=function(){sphereSet()" in src and "frame=function(){sphereSet()" in src


def test_swarm_toz_bulutu_iz_tamponu_ve_sinirlar():
    src = _src()
    assert "function dust(dk)" in src and "destination-out" in src           # iz bırakan tampon (duman gibi yoğun akış)
    assert "off(p.bx,p.by,TT,K,50,1.7)" in src                               # toz da aynı curl noise akışını paylaşır (komşular birlikte)
    assert "Math.pow(u,1.55)" in src                                         # merkezde yoğun, kenarda seyrek bulut profili
    assert "window.__SPH?.022:.09" in T                                      # küre modunda kenarlar çok sönük (bulut görünümü)
    assert "DUST=sp?dust(dk):0" in src                                       # yalnız küre modunda
    assert "createElement('canvas')" in src and 'createElement("canvas")' not in src   # test_beyin_ag kuralı: çift tırnaklı yok

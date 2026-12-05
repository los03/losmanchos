# -*- coding: utf-8 -*-
"""Beyin sayfası DEMO'su: gerçek repo grafı + sahte mesaj yolculukları (TikTok/sunum için, ajan gerekmez).
Kullanım:  python -m tools.beyin_demo [html=reports/beyin-demo.html]
Tek dosya, bağımlılıksız; telefonda doğrudan açılır. Canlı sistemde olaylar ajanın kendi akışından gelir."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEMO_JS = r'''<script>
/* DEMO: sahte mesaj yolculukları (gerçek sistemde bu olaylar agent/loop.py'den gelir) */
(function(){
const J=[
 [["mesaj","new message from the user","hello"],["niyet","classified what the message wants"],["llm","asking the language model for a reply"],["cevap","chat reply ready","Hello! How can I help you?","metin"]],
 [["mesaj","new message from the user","what does loop.py depend on?"],["niyet","classified as a task"],["yonlendirici","similar task solved before → reuse learned commands, skip the LLM"],["arac","find_nodes running"],["cevap","reply ready","17 modules use loop.py.","metin"]],
 [["mesaj","new message from the user","write a for loop from 1 to 5"],["niyet","classified as a task"],["llm","model is writing the code"],["arac","writing file: loop.py"],["arac","test ran → FAILED: IndentationError ✗"],["llm","error message fed back to the model"],["arac","file fixed, test passed ✓"],["cevap","code ready","for i in range(1, 6):\n    print(i)","kod"]],
 [["mesaj","a hard task","scan example.com, find exposed endpoints, write a report"],["niyet","multi-step task: discovery + scan + report"],["llm","drafting a plan: 1) subdomains 2) endpoint scan 3) report"],["arac","web_fetch: read robots.txt + sitemap → 14 endpoints"],["arac","scan: /api/v1/users → 401, /admin → 403, /debug → 200 ⚠"],["arac","test → FAILED: timeout (network dropped) ✗"],["llm","error fed to the model → net.wait_online + retry"],["arac","rescan done ✓ 1 finding: /debug is open"],["llm","verifying the finding, severity: medium"],["arac","writing file: report.md"],["cevap","report ready","1 finding: /debug is open to everyone (medium). Advice: close it in production.","dosya"]],
 [["mesaj","new message from the user","write a python script"],["niyet","classified as a task"],["llm","asking the language model to write code"],["arac","writing file"],["cevap","code ready","print('hello world')","kod"]],
 [["mesaj","a hard task","scan example.com, find exposed endpoints, write a report"],["llm","drafting a plan: 1) subdomains 2) endpoint scan 3) report"],["arac","scan: /api/v1/users → 401, /debug → 200 ⚠ then test → FAILED: timeout ✗"],["arac","error fed back → retry succeeded ✓ 1 finding: /debug is open"],["cevap","report ready","1 finding: /debug is open to everyone (medium). Advice: close it in production.","dosya"]]
,%%EXTRA%%
];
const NAMES=%%NAMES%%,HOOKS=%%HOOKS%%,NEXTS=%%NEXTS%%;
const MOD={mesaj:"agent.loop",niyet:"agent.intent",yonlendirici:"agent.learned_router",llm:"agent.client",arac:"agent.loop",cevap:"agent.loop"};
let turn=100,ji=0,t0=0;const ST=SHORT?6000:4000;
/* SHORT: video suresine gore zamanla. ?dur=SN (render_short.mjs verir). Son adim (cevap) videonun bitisinden TAIL once gelir; kalan sure bitis dalgasi+banner icin */
const DUR=+((/[?&]dur=(\d+)/.exec(location.search)||[0,56])[1]),TAIL=9000,DL=Date.now()+1800+DUR*1000-TAIL+(SHORT?6500:0);
/* demoda gercek commit/gorev yazilari gorunmesin */
setInterval(()=>{N.filter(n=>n.id.startsWith("ajan:")).forEach(n=>{n.task="boşta";n.on=false})},500);
/* kod yazimi bitmeden sonraki dugume gecme: en az ST bekle, sonra CW_BUSY dusene kadar bekle */
/* arac adimi -> GERCEK arac fonksiyonu (farkli dosyalar acilir; stage:arac icin kod yok, panel loop.py'de takili kaliyordu). 5. alan [4] ile elle verilebilir: "tool:ad" */
const TK=[[/writing file|file fixed|patch/,"tool:patch_file"],[/fetch|robots/,"tool:web_getir"],[/read_file/,"tool:read_file"],[/scan/,"tool:web_ac"],[/test|passed/,"tool:affected_tests"],[/find_nodes|extracted|grouping|grep/,"tool:file_map"],[/retry|error fed/,"tool:web_ac"]];
function toolKey(a){if(a[4])return a[4];const t=String(a[1]).toLowerCase();for(const r of TK)if(r[0].test(t))return r[1];return"tool:file_info"}
const SELQ=(/[?&]s=([^&]+)/.exec(location.search)||[0,""])[1],SELI=NAMES.indexOf(decodeURIComponent(SELQ)),SEL=SELI>=0?SELI:(/^\d+$/.test(SELQ)&&+SELQ<J.length?+SELQ:-1);
const GOREV=((/[?&]gorev=([^&]+)/.exec(location.search)||[0,""])[1]);
/* VIDEO: panelde GOREVE ait kod. loop.py ic kodu yerine bu kosunun kendi adimlarindan uretilen task.py buyur; arac adiminda gercek arac kodu acilir */
const HDR=["# task.py: what the agent runs for this request","from agent import classify, pick_route, llm, tools",""],TL=HDR.slice();function tq(s,n){s=String(s||"").replace(/ +/g," ").trim();return s.length>n?s.slice(0,n-1)+"...":s}
function taskLine(a){const w=tq(a[1],30),p=tq(a[2]||a[1],30);switch(a[0]){
 case"mesaj":return"task = "+JSON.stringify(tq(a[2]||a[1],44));
 case"niyet":return"intent = classify(task)  # "+w;
 case"yonlendirici":return"route = pick_route(intent)  # "+w;
 case"llm":return"plan = llm.ask(task)  # "+p;
 case"arac":return"res = "+toolKey(a).replace("tool:","")+"(...)  # "+w;
 case"cevap":return"reply = write_reply(plan, res)  # "+w;
 default:return"step("+JSON.stringify(a[0])+")  # "+w}}
function taskCode(a){TL.push(taskLine(a));if(a[0]==="arac")return;const n=TL.length,key="task:"+n;CODE[key]={f:"task.py",a:1,h:n,t:TL.join("\n"),pre:n-1,calm:1};okc(key)}
window.__taskCode=taskCode;window.__TL=TL;
if(SHORT&&window.__SPARK)setInterval(function(){if(document.hidden||P.length>48)return;const es=E.filter(function(e){return e.k==="imp"});if(!es.length)return;const e=es[Math.random()*es.length|0];P.push({p:[e.a.id,e.b.id],t:0,c:"#7fe3ff",s:2.1,g:.3,sp:1,spark:1})},340);   /* pulse() sarmalayicisi aktif karti yapistirir -> dogrudan P.push (kart/busyC etkilenmez) */   /* ambient kivilcimlar: adim arasinda da hareket var */
if(SHORT){const _cs=codeShow;codeShow=function(k){if(!window.__okc)return;return _cs.apply(this,arguments)}}   /* panel yalniz oynatici kendi adimi icin acilir (acilis olaylari/loop.py kodu degil) */
function okc(k){window.__okc=1;try{codeShow(k)}finally{window.__okc=0}}
function play(){const ORD=SHORT?[SEL>=0?SEL:5]:[3,0,1,2,4],j=J[ORD[ji%ORD.length]].map(function(a,x){return x===0&&GOREV?[a[0],a[1],decodeURIComponent(GOREV.replace(/\+/g," "))]:a});ji++;turn++;t0=Date.now();TL.length=0;HDR.forEach(function(x){TL.push(x)});CODE["task:0"]={f:"task.py",a:1,h:0,t:HDR.join("\n"),pre:HDR.length-1,calm:1};okc("task:0");let i=0;
 const hkE=document.getElementById("hook"),BQ=/[?&]baslik=([^&]+)/.exec(location.search);window.__next=decodeURIComponent((/[?&]sonraki=([^&]+)/.exec(location.search)||[0,encodeURIComponent(NEXTS[ORD[0]]||"")])[1].replace(/\+/g," "));if(SHORT&&hkE)hkE.textContent="🧠 "+(BQ?decodeURIComponent(BQ[1].replace(/\+/g," ")):(HOOKS[ORD[0]]||HOOKS[5]));
 const go=()=>{if(i>=j.length){if(!SHORT)setTimeout(play,9000);return}const a=j[i++];USE[MOD[a[0]]]=(USE[MOD[a[0]]]||0)+4;stageShow({kind:"stage",step:a[0],why:a[1],preview:a[2],out:a[3],turn,t:Date.now()/1000});if(SHORT)taskCode(a);if(a[0]==="arac"){const k=toolKey(a);if(k&&typeof CODE!=="undefined"&&CODE[k])okc(k)}if(a[5]&&window.outShow)outShow(a[5]);const s0=Date.now(),rem=j.length-i,ST2=SHORT&&rem>0?Math.max(9500,Math.min(20000,(DL-s0)/rem-4000)):ST;
  const late=false;   /* kod yazimi/okuma bitmeden sonraki adima GECME (geride kalsa da) */
  (function w(){if(Date.now()-s0>=ST2&&(late||!window.CW_BUSY)&&!(window.__outBusy&&window.__outBusy()))setTimeout(go,4000);else if(Date.now()-s0>60000)go();else setTimeout(w,200)})()};go()}
/* SHORT KAPAK KARTI: videonun ilk ~4.5 sn'sinde baslik buyuk gorunur (kapak gorseliyle ayni dil), sonra demo baslar */
const INTRO=SHORT?3500:0;
if(SHORT){const q=/[?&]baslik=([^&]+)/.exec(location.search),idx=SEL>=0?SEL:5,ttl=q?decodeURIComponent(q[1].replace(/\\+/g," ")):(HOOKS[idx]||HOOKS[5]);
 const iv=document.createElement("div");iv.id="intro";iv.style.cssText="position:fixed;inset:0;z-index:300;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 7vw;background:radial-gradient(circle at 50% 40%,#0a4a63 0,#041019 62%,#02060b 100%);color:#fff;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif";
 iv.innerHTML='<div style="font-size:64px;margin-bottom:22px">🧠</div><div style="font-size:min(40px,7.6vw);font-weight:800;line-height:1.22;text-shadow:0 3px 18px rgba(0,0,0,.6)"></div><div style="margin-top:26px;font-size:min(20px,4vw);color:#7fd8ff;font-weight:600;letter-spacing:.5px">Watch it think — step by step</div><div style="position:absolute;bottom:9%;font-size:min(22px,4.4vw);font-weight:800;letter-spacing:3px;color:rgba(255,255,255,.55)">@mindenginecore</div>';
 iv.children[1].textContent=ttl;document.body.appendChild(iv);
 setTimeout(()=>{let o=1;const f=setInterval(()=>{o-=.125;iv.style.opacity=Math.max(0,o);if(o<=0){clearInterval(f);iv.remove()}},100)},INTRO-800)}
setTimeout(play,600+INTRO);
setTimeout(()=>feed("📊 tap: size = usage. 🎥: camera follow","#8b93a7"),3000);
})();
</script></body></html>'''


BUILTIN_NAMES = ["selam", "bagimlilik", "dongu", "tarama-uzun", "script", "tarama"]
HOOK0 = "What happens inside an AI's brain "
BUILTIN_HOOKS = [HOOK0 + t for t in ("when you say hello?", "when you ask about its own code?", "when it writes code and fails?", "when it solves a hard task?", "when it writes a script?", "when it solves a hard task?")]


def scenarios():
    """tools/senaryolar.json: ek videolar [{ad, adimlar:[[adim, neden, onizleme?, cikti?, arac?, sonuc?{t,b,l,f,g}],...]}]."""
    import json
    f = ROOT / "tools" / "senaryolar.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def inject(html):
    """Üretilmiş beyin sayfasının sonuna demo döngüsünü ekler."""
    tail = "</body></html>"
    i = html.rstrip().rfind(tail)
    if i < 0:
        raise ValueError("</body></html> bulunamadı")
    import json
    sc = scenarios()
    names = BUILTIN_NAMES + [x["ad"] for x in sc]
    extra = ",\n ".join(json.dumps(x["adimlar"], ensure_ascii=False) for x in sc)
    hooks = BUILTIN_HOOKS + [x.get("hook", HOOK0 + "when it solves a task?") for x in sc]
    nexts = [""] * len(BUILTIN_NAMES) + [x.get("next", "") for x in sc]
    js = DEMO_JS.replace(",%%EXTRA%%", ("," + extra) if extra else "").replace("%%NAMES%%", json.dumps(names)).replace("%%HOOKS%%", json.dumps(hooks, ensure_ascii=False)).replace("%%NEXTS%%", json.dumps(nexts, ensure_ascii=False))
    return html[:i] + js


SHORT_DET = "SHORT=/short/.test(location.search)"
SHORT_DEMO = "SHORT=!/[?&](normal|klasik)/.test(location.search)"


def _demo_src():
    from tools import beyin_graph
    return inject(beyin_graph.render(beyin_graph.build()))


def build_demo(out=None):
    """Demo sayfasi: varsayilan olarak video/SHORT gorunumu (?normal veya ?klasik = eski tam gorunum). ?short&dur=.. (render_short.mjs) aynen calisir."""
    out = Path(out) if out else ROOT / "reports" / "beyin-demo.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    src = _demo_src()
    assert SHORT_DET in src
    out.write_text(src.replace(SHORT_DET, SHORT_DEMO, 1), encoding="utf-8")
    return out


def build_short_html(out=None):
    """Telefonda dogrudan dikey (9:16, Jarvis HUD) yerlesimle acilan tek dosya: SHORT her zaman acik."""
    src = _demo_src()
    assert SHORT_DET in src
    out = Path(out) if out else ROOT / "reports" / "beyin-short.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(src.replace(SHORT_DET, "SHORT=true", 1), encoding="utf-8")
    return out


if __name__ == "__main__":
    _USAGE = "kullanim: python -m tools.beyin_demo [senaryo] | --short [senaryo] | --list [seriN] | --info <ad>"
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(_USAGE)
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1].startswith("-") and sys.argv[1] not in ("--list", "--info", "--short"):
        print("bilinmeyen secenek: " + sys.argv[1] + "\n" + _USAGE, file=sys.stderr)
        sys.exit(2)
    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        if len(sys.argv) > 2 and re.fullmatch(r"seri\d*", sys.argv[2]):
            want = int(sys.argv[2][4:]) if sys.argv[2][4:] else True
            print("\n".join(x["ad"] for x in scenarios() if x.get("seri") == want))
        else:
            print("\n".join(BUILTIN_NAMES + [x["ad"] for x in scenarios()]))
        sys.exit(0)
    if len(sys.argv) > 2 and sys.argv[1] == "--info":
        for x in scenarios():
            if x["ad"] == sys.argv[2]:
                from tools.yt_paket import build
                print(build(x))
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--short":
        print(build_short_html(sys.argv[2] if len(sys.argv) > 2 else None))
    else:
        print(build_demo(sys.argv[1] if len(sys.argv) > 1 else None))

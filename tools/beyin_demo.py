# -*- coding: utf-8 -*-
"""Beyin sayfası DEMO'su: gerçek repo grafı + sahte mesaj yolculukları (TikTok/sunum için, ajan gerekmez).
Kullanım:  python -m tools.beyin_demo [html=reports/beyin-demo.html]
Tek dosya, bağımlılıksız; telefonda doğrudan açılır. Canlı sistemde olaylar ajanın kendi akışından gelir."""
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
];
const MOD={mesaj:"agent.loop",niyet:"agent.intent",yonlendirici:"agent.learned_router",llm:"agent.client",arac:"agent.loop",cevap:"agent.loop"};
let turn=100,ji=0,t0=0;const ST=SHORT?6000:4000;
/* SHORT: video suresine gore zamanla. ?dur=SN (render_short.mjs verir). Son adim (cevap) videonun bitisinden TAIL once gelir; kalan sure bitis dalgasi+banner icin */
const DUR=+((/[?&]dur=(\d+)/.exec(location.search)||[0,56])[1]),TAIL=9000,DL=Date.now()+1800+DUR*1000-TAIL;
/* demoda gercek commit/gorev yazilari gorunmesin */
setInterval(()=>{N.filter(n=>n.id.startsWith("ajan:")).forEach(n=>{n.task="boşta";n.on=false})},500);
/* kod yazimi bitmeden sonraki dugume gecme: en az ST bekle, sonra CW_BUSY dusene kadar bekle */
function play(){const ORD=SHORT?[5,0]:[3,0,1,2,4],j=J[ORD[ji%J.length]];ji++;turn++;t0=Date.now();let i=0;
 const go=()=>{if(i>=j.length){if(!SHORT)setTimeout(play,9000);return}const a=j[i++];USE[MOD[a[0]]]=(USE[MOD[a[0]]]||0)+4;stageShow({kind:"stage",step:a[0],why:a[1],preview:a[2],out:a[3],turn,t:Date.now()/1000});const s0=Date.now(),rem=j.length-i,ST2=SHORT&&rem>0?Math.max(2200,Math.min(14000,(DL-s0)/rem-1500)):ST;
  (function w(){if(Date.now()-s0>=ST2&&!window.CW_BUSY)setTimeout(go,1500);else if(Date.now()-s0>60000)go();else setTimeout(w,200)})()};go()}
setTimeout(play,1500);
setTimeout(()=>feed("📊 tap: size = usage. 🎥: camera follow","#8b93a7"),3000);
})();
</script></body></html>'''


def inject(html):
    """Üretilmiş beyin sayfasının sonuna demo döngüsünü ekler."""
    tail = "</body></html>"
    i = html.rstrip().rfind(tail)
    if i < 0:
        raise ValueError("</body></html> bulunamadı")
    return html[:i] + DEMO_JS


def build_demo(out=None):
    from tools import beyin_graph
    out = Path(out) if out else ROOT / "reports" / "beyin-demo.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(inject(beyin_graph.render(beyin_graph.build())), encoding="utf-8")
    return out


def build_short_html(out=None):
    """Telefonda dogrudan dikey (9:16, Jarvis HUD) yerlesimle acilan tek dosya: SHORT her zaman acik."""
    src = build_demo(ROOT / "reports" / "beyin-demo.html").read_text(encoding="utf-8")
    assert "SHORT=/short/.test(location.search)" in src
    out = Path(out) if out else ROOT / "reports" / "beyin-short.html"
    out.write_text(src.replace("SHORT=/short/.test(location.search)", "SHORT=true", 1), encoding="utf-8")
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--short":
        print(build_short_html(sys.argv[2] if len(sys.argv) > 2 else None))
    else:
        print(build_demo(sys.argv[1] if len(sys.argv) > 1 else None))

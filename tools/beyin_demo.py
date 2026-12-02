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
 [["mesaj","kullanıcıdan yeni mesaj geldi","merhaba"],["niyet","mesajın ne istediği sınıflandırıldı"],["llm","cevap için dil modeline soruluyor"],["cevap","sohbet yanıtı hazır","Merhaba! Nasıl yardımcı olabilirim?","metin"]],
 [["mesaj","kullanıcıdan yeni mesaj geldi","loop.py kime bağlı?"],["niyet","görev olarak sınıflandırıldı"],["yonlendirici","benzer görev daha önce çözülmüş → LLM'e gitmeden öğrenilen komutlar"],["arac","find_nodes çalışıyor"],["cevap","yanıt hazır","loop.py’yi 17 modül kullanıyor.","metin"]],
 [["mesaj","kullanıcıdan yeni mesaj geldi","1'den 5'e for döngüsü yaz"],["niyet","görev olarak sınıflandırıldı"],["llm","kodu modele yazdırıyor"],["arac","dosya yazılıyor: dongu.py"],["arac","test çalıştı → HATA: IndentationError ✗"],["llm","hata mesajı modele geri verildi"],["arac","dosya düzeltildi, test geçti ✓"],["cevap","kod hazır","for i in range(1, 6):\n    print(i)","kod"]],
 [["mesaj","kullanıcıdan zor görev","example.com'u tara, açık uçları bul, rapor yaz"],["niyet","çok adımlı görev: keşif + tarama + rapor"],["llm","plan çıkarılıyor: 1) alt alan 2) uç tarama 3) rapor"],["arac","web_getir: robots.txt + sitemap okundu → 14 uç"],["arac","tarama: /api/v1/users → 401, /admin → 403, /debug → 200 ⚠"],["arac","test → HATA: zaman aşımı (ağ koptu) ✗"],["llm","hata modele verildi → net.wait_online + yeniden dene"],["arac","yeniden tarama tamam ✓ 1 bulgu: /debug açık"],["llm","bulgu doğrulanıyor, önem: orta"],["arac","dosya yazılıyor: rapor.md"],["cevap","rapor hazır","1 bulgu: /debug herkese açık (orta). Öneri: üretimde kapat.","dosya"]],
 [["mesaj","kullanıcıdan yeni mesaj geldi","bir python betiği yaz"],["niyet","görev olarak sınıflandırıldı"],["llm","kod yazması için dil modeline soruluyor"],["arac","dosya yazılıyor"],["cevap","kod hazır","print('merhaba tiktok')","kod"]]
];
const MOD={mesaj:"agent.loop",niyet:"agent.intent",yonlendirici:"agent.learned_router",llm:"agent.client",arac:"agent.loop",cevap:"agent.loop"};
let turn=100,ji=0,t0=0;const ST=SHORT?6000:4000;
/* demoda gercek commit/gorev yazilari gorunmesin */
setInterval(()=>{N.filter(n=>n.id.startsWith("ajan:")).forEach(n=>{n.task="boşta";n.on=false})},500);
/* kod yazimi bitmeden sonraki dugume gecme: en az ST bekle, sonra CW_BUSY dusene kadar bekle */
function play(){const ORD=SHORT?[3,0]:[3,0,1,2,4],j=J[ORD[ji%J.length]];ji++;turn++;t0=Date.now();let i=0;
 const go=()=>{if(i>=j.length){setTimeout(play,SHORT?3000:9000);return}const a=j[i++];USE[MOD[a[0]]]=(USE[MOD[a[0]]]||0)+4;stageShow({kind:"stage",step:a[0],why:a[1],preview:a[2],out:a[3],turn,t:Date.now()/1000});const s0=Date.now();
  (function w(){if(Date.now()-s0>=ST&&!window.CW_BUSY)setTimeout(go,1500);else if(Date.now()-s0>60000)go();else setTimeout(w,200)})()};go()}
setTimeout(play,1500);
setTimeout(()=>feed("📊 düğmesine bas: boyut = kullanım. 🎥: kamera takibi","#8b93a7"),3000);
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

# HANDOFF — oturumlar arası devir

Yalnız AÇIK işler burada. Kapananlar: `docs/HANDOFF_ARSIV.md` (okuma, grep). Satiri [x] yapinca `python -m agent.durum arsivle` (HANDOFF kucuk kalsin; oturum basi: `python -m agent.durum`, HANDOFF'u tamamen okuma).
Parça biter bitmez buraya 1-2 satır yaz (token bitebilir).

## Açık oturum
<!-- OPEN:BEGIN -->
- [2026-12-03] [~] TERMUX DOGRULAMA (kullanici telefonda): `git pull && python -m pytest -q`; `python -m agent.webterm` (?k=TOKEN: beyin sayfasi, /ask sohbet, kod penceresi, token cipi, 🔊); `python -m tools.beyin_demo --short` telefonda 9:16 ortusme/'beyin hata:' konsol satiri; `bash scripts/video.sh beyin-60sn 150 0.45`. Sonucu (calisti/hata satiri) buraya yaz. Acik: TikTok yorum koprusu, tema secenekleri.
- [2026-12-03] [~] GitHub Models: models.github.ai Actions'ta 200 'OK' donuyor, cevap yok. Siradaki: Termux'ta `curl -s https://models.github.ai/catalog/models -H "Authorization: Bearer $TOKEN"` + Settings>Models acik mi; JSON gelirse provider ekle (token yalniz state/token, gitignore'lu).
- [2026-12-02] [~] BEYIN MESAJ-HIKAYESI v2: stage() + hikaye karti kodda; gercek tarayici/DeepSeek ile denenmedi. Siradaki: token halkasi+maliyet, animasyon presetleri, TikTok yorum koprusu.
- [2026-12-04] [~] TOKEN TASARRUFU: kalan (veri gerekir): Termux'ta gorev kosunca `python -m tools.meter summary` -> SYSTEM_BASE EVOLUTION on filtre; LOS_DAILY_TOKENS varsayilani.
- [2026-12-04] [~] ACTIONS: acik: DeepSeek kota dolu (canli LLM+meter dogrulanamadi, kota gelince live.yml tekrar kos).
- Guvenlik: sizdirilan GitHub token'lari iptal edilmeli; push icin yeni token kullanicidan istenir.
- [2026-12-05] [x] BEYIN (claude.ai artifact + --serve): kure beyni kalici; ajan renkleri GERCEK commit katkisindan (squash atlanir, sahte %33 yok); mikrop-atesi ILGILI cagri ZINCIRINE yayilir (komsu flood degil), bitis yesili soner; kure-sohbet kare-kutu KAPALI (?kurechat), sohbet AYRI kaydirilabilir panel (💬); calisan kure act+odakla BUYUR; pinch/pan kamerayi 6 sn duraklatir; sunucu yoksa sohbet window.claude sample'a (Claude) duser; 'evrimles'->mitoz gorsel; 'kendini gelistir'-> canlida /task otopilot, artifact'ta kararli oneri. --serve'e opt-in SUREKLI+KALICI evrim: `LOS_BEYIN_EVOLVE=1 python -m tools.beyin_graph --serve` (idle_evolve, gated, git commit). Artifact: https://claude.ai/artifact/CpzZcGj83D7PUWjCvoKxB4
- [2026-12-05] [~] KALAN EKSIKLER PANODA (`python -m agent.autopilot status`, 9 gorev): kure-ice-girme animasyonu, evrimde renk kaymasi, db ile kalici nokta/gorev, idle_evolve onerici discover'dan, evrim paneli istatistik, mobil cila, GERCEK canli testleri simdilik Claude ile (DeepSeek yerine — kullanici karari), claude/continue=main esitle, token iptal.
- [2026-12-05] [x] EVRIM (Claude beyin olarak, DeepSeek kotasi dolu oldugundan kullanici izniyle): web gap kapandi. (1) agent/web_search.py _http_get retry=2+backoff + DDG yedek regex sira-bagimsiz/etiket temizligi -> canli 3/3 OK (onceden araliksiz bos). (2) tools/beyin_graph.py _web_ctx: beyin sohbeti /ask artik tetik kelimede agent.web_search kullanir (prompt'a kisa web baglami), tetiksizse aga cikmaz. Test: tests/test_web_search.py (+3), tests/test_beyin_graph.py (+2). Dal claude/continue (5bb9801, 2a40c94). Push kullanici 'push et' deyince.
<!-- OPEN:END -->

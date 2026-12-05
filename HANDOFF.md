# HANDOFF — oturumlar arası devir

Yalnız AÇIK işler burada. Kapananlar: `docs/HANDOFF_ARSIV.md` (okuma, grep). Satiri [x] yapinca `python -m agent.durum arsivle` (HANDOFF kucuk kalsin; oturum basi: `python -m agent.durum`, HANDOFF'u tamamen okuma).
Parça biter bitmez buraya 1-2 satır yaz (token bitebilir).

## Açık oturum
<!-- OPEN:BEGIN -->
- [2026-12-05] [ ] CANLI FILM SERIDI KALANLAR: (C) sinematik kamera (CAMV) nabzi izlerken zip atliyor: tek ok = kamera sabit/yavas. (D) her adimda tests/test_beyin_kod_once.py'ye assert, tam pytest, commit+push claude/continue. (A,B cozuldu -> arsiv)
- [2026-12-03] [~] TERMUX DOGRULAMA (kullanici telefonda): `git pull && python -m pytest -q`; `python -m agent.webterm` (?k=TOKEN: beyin sayfasi, /ask sohbet, kod penceresi, token cipi, 🔊); `python -m tools.beyin_demo --short` telefonda 9:16 ortusme/'beyin hata:' konsol satiri; `bash scripts/video.sh beyin-60sn 150 0.45`. Sonucu (calisti/hata satiri) buraya yaz. Acik: TikTok yorum koprusu, tema secenekleri.
- [2026-12-03] [~] GitHub Models: models.github.ai Actions'ta 200 'OK' donuyor, cevap yok. Siradaki: Termux'ta `curl -s https://models.github.ai/catalog/models -H "Authorization: Bearer $TOKEN"` + Settings>Models acik mi; JSON gelirse provider ekle (token yalniz state/token, gitignore'lu).
- [2026-12-02] [~] BEYIN MESAJ-HIKAYESI v2: stage() + hikaye karti kodda; gercek tarayici/DeepSeek ile denenmedi. Siradaki: token halkasi+maliyet, animasyon presetleri, TikTok yorum koprusu.
- [2026-12-04] [~] TOKEN TASARRUFU: kalan (veri gerekir): Termux'ta gorev kosunca `python -m tools.meter summary` -> SYSTEM_BASE EVOLUTION on filtre; LOS_DAILY_TOKENS varsayilani.
- [2026-12-04] [~] ACTIONS: acik: DeepSeek kota dolu (canli LLM+meter dogrulanamadi, kota gelince live.yml tekrar kos); filigran @mindenginecore USER dugumunu kismen ortuyor (short).
- Guvenlik: sizdirilan GitHub token'lari iptal edilmeli; push icin yeni token kullanicidan istenir.
<!-- OPEN:END -->

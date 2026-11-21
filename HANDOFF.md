# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: `python -m agent.handoff status` çalıştır ya da bu dosyayı oku.
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği
**Başladı:** 2026-11-21 10:26 · branch `fix/claude`
**Durum:** YARIM (kod hazır ve testli; Termux'ta gerçek kullanımda denenmedi)
**Notlar:**
- Yapıldı: `agent/executor.py` risk sınıflandırıcı bileşik komutları (; && | $() find -delete xargs) yakalıyor; testi `tests/test_risk.py`
- Yapıldı: `guard.py` bekçi: çökme -> yeniden başlat -> LLM onarım -> `los-good` etiketine dönüş (`crashed/*` branch'ine saklar); testi `tests/test_guard.py`
- Yapıldı: `.bak` üretimi kapatıldı (`patch_file`, `selfupgrade`, `selfheal`); geri alma git ile. Hakem dosyaları `CONFIG.judge_files` agent tarafından değiştirilemez
- Yapıldı: git takibinden `state/` (token dahil), `_pre_evolution_backup/`, `.bak*`, PDF çıkarıldı; `.gitignore` genişletildi
- Yapıldı: `agent/handoff.py` + bu dosya; evrim commit'leri otomatik not düşer
- AÇIK: git GEÇMİŞİNDE `state/token` (DeepSeek token) duruyor -> `git filter-repo --path state --invert-paths` + DeepSeek token yenile
- AÇIK: guard'ın LLM onarımı (`selfheal.llm` -> DeepSeek oturumu) sandbox'ta ağ olmadığı için gerçek çağrıyla denenmedi; sadece sahte yanıtla test edildi
- AÇIK: takılma/sonsuz döngü (hang) izlenmiyor, sadece çökme. Gerekirse zaman aşımı + heartbeat eklenecek
- AÇIK: `download/` ve `apk/` içinde ~30MB jar/apk git'te; gerekmiyorsa çıkar
- AÇIK: `agent/loop.py` 2300+ satır, bölünürse evrim yamaları çakışmaz
- [10:28] GitHub repo adı Dedtina -> losmanchos yapıldı (private, eski URL yönlendirir). PR #1 açık: fix/claude -> main. Yerel remote: git remote set-url origin https://github.com/los03/losmanchos.git
- [10:37] chat düzeltmeleri: kimlik prompt'a eklendi (DeepSeek system_prompt'u yok sayıyor), CHAT cevabı iki kez basılıyordu
**Son değişiklikler:**
(ilk kayıt; sonraki checkpoint'te güncellenir)
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->

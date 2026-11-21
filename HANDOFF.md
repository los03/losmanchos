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
- AÇIK: guard'ın LLM onarımı (`selfheal.llm` -> DeepSeek oturumu) sandbox'ta ağ olmadığı için gerçek çağrıyla denenmedi; sadece sahte yanıtla test edildi
- Yapıldı (branch `claude/hang-watchdog`): hang izleme. `agent/heartbeat.py` (beat/idle/SIGUSR1 yığın dökümü), `guard.py` heartbeat'i izler (`LOS_GUARD_HANG`, varsayılan 600 sn, 0=kapalı), takılırsa yığın dök -> öldür -> çökme akışı (yeniden başlat/onarım/rollback). Girdi beklerken (`idle`) hang sayılmaz. Testler `tests/test_guard.py`. Termux'ta gerçek kullanımda DENENMEDİ
- Yapıldı: git geçmişinden `state/token` temizlendi (filter-repo), main=bb60d2a
- AÇIK: `download/` ve `apk/` içinde ~30MB jar/apk git'te; gerekmiyorsa çıkar
- AÇIK: `agent/loop.py` 2300+ satır, bölünürse evrim yamaları çakışmaz
- [10:28] GitHub repo adı Dedtina -> losmanchos yapıldı (private, eski URL yönlendirir). PR #1 açık: fix/claude -> main. Yerel remote: git remote set-url origin https://github.com/los03/losmanchos.git
- [10:37] chat düzeltmeleri: kimlik prompt'a eklendi (DeepSeek system_prompt'u yok sayıyor), CHAT cevabı iki kez basılıyordu
- Yapıldı (branch `claude/learn-loop`, hang-watchdog üstüne): öğrenme katmanı `agent/learn.py` (tek dosya). `loop._run_with_method` içinde: kapsam kontrolü (`state/scope.md`) -> ders çalış (soru çıkar, web'den oku, KENDİ cümlesiyle `state/knowledge/*.md`) -> eleştirmen kapısı (max 2 tur) -> geçmiş derslerden BM25 ile ilgili ilkeler -> MethodRunner bağlamı. Görev sonunda `learn_from`: ne sandım/gerçek neydi -> ilke `state/lessons.jsonl`. Kapatma: `LOS_LEARN=0`, kapsam: `LOS_SCOPE=0`. Testler `tests/test_learn.py` (sahte LLM). Gerçek DeepSeek ve web ile Termux'ta DENENMEDİ
- Yapıldı (toolsmith düzeltme): kurulum sırasında ilerleme mesajı (`⏳ ... (Ns)`, ~7 sn'de bir) pkg/pip/git-clone/GitHub-indirme için; `sh()` artık communicate()-tekrar yerine iş parçacığıyla satır satır okuyor. GitHub release zip'i çıkarıldıktan sonra HER ZAMAN silinir (başarı/başarısız fark etmez) — eski sürüm zip'leri birikmiyor. Yarım kalan git clone silinir. toolbox.json zaten araç başına tek kayıt (dict), tekrar denemede çoğalmıyor. Testlerle doğrulandı (gerçek pkg/ağ yok)
- AÇIK: eleştirmen kalitesi gerçek modelde ölçülmedi; gerekirse ayrı prompt/model. lessons.jsonl büyürse LLM ile birleştirme (şimdilik sadece Jaccard tekrar elemesi)
- Yapıldı (branch `claude/toolsmith`, learn-loop üstüne): `agent/toolsmith.py` eksik araç kurucu. Bilinen araç: pkg->pip->GitHub release->git; bilinmeyen ad: SADECE pkg (typosquat riski yok). Görev başında plan (anahtar kelime + LLM) -> eksikleri kur -> bağlama 'ARAÇ DURUMU'; komut 'not found' verirse kur+bir kez tekrar (`method._exec_shell`); `executor.run` eksik araçta önce kurmayı dener. Başarısız kurulum 1 saat önbellekte (döngü yok). `LOS_TOOLS=0` kapatır. Executor'a heartbeat eklendi. Arama: DDG html + varyantlı sorgu + güvenilir alan adı sıralaması (owasp, portswigger, android docs...). Testler `tests/test_toolsmith.py`. Gerçek pkg/ağ ile Termux'ta DENENMEDİ; DDG html ayrıştırıcısı canlı sayfayla DENENMEDİ (sandbox ağı kısıtlı)
**Son değişiklikler:**
- [10:51] hang watchdog eklendi, branch `claude/hang-watchdog` (65 test geçti, sandbox)
- [11:07] öğrenme katmanı eklendi, branch `claude/learn-loop` (71 test geçti, sandbox)
- [11:12] toolsmith + arama kalitesi + executor heartbeat, branch `claude/toolsmith` (82 test geçti, sandbox)
- [11:20] toolsmith ilerleme göstergesi + indirme/zip temizliği, branch `claude/toolsmith` (82 test geçti, sandbox)
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->

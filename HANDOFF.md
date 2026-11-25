# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek dalda devam — yarım kalan işleri bitir, kodu geliştir (path-fix + canlı LLM altyapısı hazır)
**Dal (TEK çalışma dalı):** `claude/continue`  ← bundan sonra yeni `claude/*` açma; bu dalı ilerlet
**Başladı / güncel:** 2026-11-25 · main + path-traversal fix + deepseek-pow birleştirildi
**Durum:** YARIM — altyapı ve testler yeşil; ürün/yarım işler aşağıda
**Sonraki ajan girişi (zorunlu sıra):**
1. Clone (token'ı KULLANICI sohbette verir; ASLA commit etme):
   `git clone https://los03:<GH_TOKEN>@github.com/los03/losmanchos.git && cd losmanchos`
   `git remote set-url origin https://github.com/los03/losmanchos.git`
   `git checkout claude/continue`
2. `pip install -r requirements.txt` (x86'da deepseek-pow şart)
3. DeepSeek token → yalnızca `state/token` (gitignore), chmod 600; çıktıya/loga/commit'e YAZMA
4. `python -m pytest -q` ve `python test_offline.py` — kırık bırakma
5. Canlı dene: `DeepSeekClient().complete("...")` çalışmalı; sahte yanıtla "test ettim" deme
6. Push: `git push https://los03:<GH_TOKEN>@github.com/los03/losmanchos.git claude/continue` sonra remote'u token'sız bırak
7. main'e doğrudan push YOK; force-push / filter-repo YOK (kullanıcı onayı olmadan)

**Yapıldı (özet):**
- Path traversal: `method._exec_file` work_dir kilidi + `tests/test_method_filepolicy.py`
- Offline `.bak` beklentisi senkron (bak kapalı, git rollback)
- Canlı DeepSeek: oturum + complete doğrulandı; x86 PoW = deepseek-pow
- Canlı git akışı: `scripts/gitlive.sh "mesaj" [dosya...]` (add→commit→pull --rebase→push, force yok, token yalnız GH_TOKEN env) + `tests/test_gitlive.py` (4 eşzamanlı ajan)
- pytest ~833, offline 15/15, smoke ok

**AÇIK (öncelik sırası — sonraki ajan bunları işlesin):**
1. `claude/continue` → PR / kullanıcı onayıyla main'e merge
2. Git geçmişinde `state/token` + apk/jar şişkinliği → filter-repo sadece kullanıcı onaylarsa
3. Guard LLM onarımı gerçek DeepSeek ile uzun canlı doğrulama
4. `feature_transplant` evrim döngüsüne bağlanmadı
5. İnternet kopunca boş LLM çağrısı (net wait) — kısmen yapıldı, kenar durumlar
6. Büyük metotlar: `run()` / kalan bölünmeler (entegrasyon testi ile)
7. download/ + download_denizli/ ayrılması bilinçli ertelendi — DOKUNMA
8. Hakem dosyaları (guard, selfheal, evolution_gate, test_runner, CONFIG.judge_files): değiştirmeden önce kullanıcıya göster

**Notlar (tarihsel, kapatılmamış maddeler özeti):**

<!-- önceki uzun notlar Geçmiş'te ve git log'da; yukarıdaki AÇIK listesi kaynak doğruluk -->

## Geçmiş
<!-- HISTORY -->

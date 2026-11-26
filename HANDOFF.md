# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek main + kod grafı devam; büyük metot refaktörü + client sağlamlığı
**Dal:** `claude/continue` (TEK aktif; main yalnız birleşmeyle ilerler; force-push/filter-repo/dal silme YOK)
**Başladı / güncel:** 2026-11-26 · client create_session INVALID_TOKEN koruması
**Durum:** YARIM — pytest 1524 geçti / 1 skip; offline 15/15. Canlı DeepSeek: token INVALID_TOKEN (state/token güncellenmeli)
**Sonraki ajan girişi:**
1. Clone + checkout claude/continue (token kullanıcı verir)
2. pip install -r requirements.txt ; state/token (chmod 600)
3. pytest -q + test_offline.py yeşil tut
4. Canlı: DeepSeekClient().complete(...) — şu an INVALID_TOKEN; kullanıcı yeni token vermeli
5. Push yalnız claude/continue (force yok)

**Bu turda (2026-11-26 sandbox):**
- `agent/client.py` create_session: API 200+code=40003 / data=null için net DeepSeekError (KeyError yok)
- tests/test_client.py: test_create_session_invalid_token + test_create_session_missing_biz_data (10/10)
- Büyük metotlar mevcut kodda zaten küçülmüş (_legacy_task_loop ~117, _run_evolution ~146, _run_bugbounty_shortcut ~104); eski HANDOFF satır sayıları güncel değil
- Token geçersiz → Guard LLM / canlı doğrulama bu turda yapılamadı

**AÇIK (öncelik):**
1. DeepSeek token yenile (kullanıcı) — yoksa canlı iş yok
2. Büyük metotlar: karakterizasyon testleri ile adım gövdelerini daha da böl (paylaşılan state dikkat)
3. Kaggle APK (3b) — CI yorumundan [diag] satırlarını oku
4. Guard LLM onarımı — geçerli token sonrası uzun canlı doğrulama
5. Hakem dosyaları: değiştirmeden kullanıcıya göster
6. Kod grafı: iş öncesi find/show/impact; commit öncesi build
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)

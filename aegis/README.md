# AEGIS AI — Faz 1
Mimari: `docs/ARCHITECTURE.md`, şema: `docs/schema.sql`.
## Kurulum
    cd aegis && pip install -r requirements.txt
    export AEGIS_KEYS="anahtar1:admin:ben,anahtar2:operator:ali"   # sırlar repoda tutulmaz
    uvicorn aegis.api:create_app --factory --port 8080
    python -m pytest -q
## Faz 1 durumu
Çalışan: RBAC, hash zincirli audit, kuyruk (retry/limit), onay akışı, kill switch, kapsam denetimi, 12 ajan kaydı.
Stub (henüz zekâ yok): ajanların LLM mantığı, SOC, dashboard, self-improvement — sonraki fazlar.

## Faz 2
LLM: OPENAI_API_KEY yoksa FakeProvider. Ajanlar: ceo (plan), qa (izinli komut), developer (yalnız öneri). Bağlama: aegis/runtime.py wire().

## Faz 3-8 (bu sürüm)
Çalışan: hafıza (kelime skoru), görev bağımlılıkları, SOC log analizi + IOC eşleşmesi, self-improvement (sandbox+test+kıyas+onay+geri alma),
dashboard (`/dashboard`), `/metrics` (Prometheus), `/usage`, zamanlayıcı + worker (`AEGIS_WORKER=1`), CI, docker-compose.
## Eksikler kapatıldı (v0.3)
- **Hafıza araması:** yerel karakter-3'lü gömme (ek/yazım farkına dayanıklı bulanık eşleşme). Gerçek anlamsal (eşanlamlı) arama DEĞİL; `OpenAIEmbedder` arayüzü hazır, pgvector için `docs/schema.sql`'e `embedding vector(512)` eklenip `Memory.search` SQL'e taşınmalı.
- **Redis:** yalnız uyandırma sinyali (`AEGIS_REDIS_URL`); doğruluk kaynağı DB, Redis düşerse sistem çalışır. Çok süreçli güvenli claim koşullu UPDATE ile.
- **Grafana/Prometheus:** `docker compose up`; `deploy/aegis_key` dosyasına salt-okunur (viewer) API anahtarı yazın (repoya EKLEMEYİN).
- **SIEM:** `/ingest` (HTTP), dosya alımı (`AEGIS_LOG_FILES`, yalnız `AEGIS_LOG_DIRS` içinde, artımlı + rotasyon), Splunk HEC iletimi (`AEGIS_SIEM_URL` https + `AEGIS_SIEM_HOSTS` izin listesi).
- **Ağ izleme:** pasif, yalnız yerel dinleyen TCP portları (taban çizgisi sapması) — `AEGIS_NETMON=1`. Ağ paket yakalama/IDS YOK (Suricata/Zeek entegrasyonu ayrı iş).
- **LLM:** triyaj ajanı (`AEGIS_TRIAGE=1`) — log içeriği güvenilmez veri olarak temizlenir, çıktı yalnız tavsiye. Diğer ajanlar hâlâ kural tabanlı.
Geri alma: her sürüm git dalı; self-improvement yedeği `.aegis_backups/<id>/`.

## v0.4 (dürüst kalanlar kapatıldı)
- **pgvector:** `AEGIS_PG_DSN` ile gerçek PostgreSQL+pgvector (HNSW). SQLite ile aynı sonuçlar testle doğrulandı (`AEGIS_PG_TEST_DSN`, CI'da pgvector servisi). Gömme hâlâ yerel trigram; gerçek anlamsal için `OpenAIEmbedder` takılmalı (tablo boyuta göre ayrı: `aegis_memory_<dim>`).
- **IDS:** `ingest_ids` — Suricata `eve.json` uyarılarını bulguya çevirir (`AEGIS_EVE_FILES`). Paket yakalamayı AEGIS yapmaz; Suricata/Zeek'i siz çalıştırırsınız.
- **Zafiyet denetimi:** `dep_audit` — sabitlenmiş (`==`) bağımlılıkları OSV'ye sorar (yalnız api.osv.dev); önem derecesi OSV toplu yanıtında olmadığından hepsi `medium`; LLM yalnız öneri yazar. `>=` ile yazılmış bağımlılıklar kontrol EDİLMEZ.
- **Araştırma:** `research_note` — güvenilmez metni özetler (tavsiye).
- **Zararlı dosya:** `static_analyze` — yalnız STATİK (karma, entropi, tür, şüpheli dizgi, IOC karma). Dosya çalıştırılmaz, AV/sandbox yerine geçmez; yalnız `AEGIS_QUARANTINE_DIR` içinde.
- **Hâlâ yok:** dinamik zararlı analizi (gerçek sandbox/VM), paket yakalama, DevSecOps/QA/Developer dışındaki ajanlarda daha derin otonomi.

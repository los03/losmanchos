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
Henüz YOK / sınırlı: pgvector gömme araması (hafıza kelime tabanlı), Redis kuyruğu (kuyruk DB tabanlı), Grafana panelleri,
ajanların derin LLM akıl yürütmesi (CEO/Developer dışındakiler kural tabanlı), canlı ağ izleme/SIEM bağlayıcıları.
Geri alma: her sürüm git dalı; self-improvement yedeği `.aegis_backups/<id>/`.

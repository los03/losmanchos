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

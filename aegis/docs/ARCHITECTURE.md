# AEGIS AI — Teknik Mimari (v0.1)

## Varsayımlar
- MVP tek makinede (Docker Compose) çalışır; SQLite ile başlar, şema PostgreSQL'e taşınabilir (`docs/schema.sql`).
- LLM çağrıları bir `LLMProvider` arayüzü arkasındadır; MVP'de sahte (offline) sağlayıcı vardır, gerçek API anahtarı yoksa sistem yine çalışır.
- Güvenlik testleri YALNIZCA `scope` listesinde açıkça yetkilendirilmiş hedeflerde yapılır.
- Faz 1'de ajanlar "iskelet"tir: kimlik, izin, kayıt vardır; zekâ Faz 2'de eklenir. Çalışmayan özellik çalışıyormuş gibi gösterilmez (`status: stub`).

## Katmanlar
1. **API (FastAPI)** — dashboard ve dış dünya. Tüm yazma uçları RBAC'den geçer.
2. **Orchestrator (CEO Agent)** — görev kuyruğundan alır, ajan seçer, yetki kontrol eder.
3. **Agent Runtime** — her ajan: rol, izinli araçlar, ağ izin listesi, bütçe, kayıt.
4. **Policy Engine (değişmez)** — izin kararı verir. Self-improvement bu katmanı DEĞİŞTİREMEZ (korumalı yol listesi + hash kontrolü).
5. **Audit Log** — hash zincirli, yalnız-ekleme; kurcalama `verify()` ile bulunur.
6. **Task Queue** — öncelik, yeniden deneme (üstel bekleme), azami deneme, zaman aşımı, kuyruk üst sınırı.
7. **Approvals** — kritik işlem insan onayı olmadan çalışmaz.
8. **Kill Switch** — tek bayrak; açıkken hiçbir görev başlamaz.

## Teknoloji seçimi (gerekçe)
| Bileşen | Seçim | Neden |
|---|---|---|
| Dil/API | Python + FastAPI | Hızlı geliştirme, tip güvenliği, zengin güvenlik/AI ekosistemi |
| DB | PostgreSQL (prod), SQLite (MVP) | Aynı şema; sıfır kurulum MVP |
| Kuyruk | DB tabanlı → Redis (Faz 8) | Önce basit; ölçek gerekince Redis |
| Orkestrasyon | Kendi ince çekirdeği; LangGraph Faz 2'de değerlendirilir | Erken bağımlılık maliyeti ve kilitlenme yok |
| İzleme | Prometheus + Grafana + OpenTelemetry (Faz 6-8) | Standart, ücretsiz |
| Vektör DB | pgvector (Faz 3) | Ayrı servis gerekmez, maliyet düşük |
| LLM | OpenAI/uyumlu API, soyut arayüz | Sağlayıcı değiştirilebilir |
| n8n | İsteğe bağlı bildirim/entegrasyon | Çekirdeğe bağımlı değil |

## Ajanlar arası iletişim
Ajanlar birbirini doğrudan çağırmaz. Hepsi **görev kuyruğu** üzerinden `Task(kind, payload, requested_by, required_capability)` alışverişi yapar. Orchestrator kapasiteyi ve politikayı denetler, her adım audit'e yazılır.

## Güvenlik sınırları
- En az ayrıcalık: her ajan sabit `capabilities` kümesi; olmayan yetki = ret.
- Korumalı yollar (`aegis/policy.py`, `aegis/audit.py`, `aegis/killswitch.py`, `aegis/approvals.py`): self-improvement yazamaz.
- `scope` dışı hedefe ağ erişimi reddedilir (`policy.check_target`).
- Kritik yetkiler (`deploy`, `scope_change`, `policy_change`, `exploit_sim`) → insan onayı şart.
- Sırlar kodda/yerelde değil ortam değişkeni/sır yöneticisinde; repoda token tutulmaz.

## Yol haritası
F1 temel+audit+policy+kuyruk+API (bu sürüm) → F2 orchestrator+LLM arayüzü → F3 hafıza (pgvector) → F4 SOC/log analizi → F5 self-improvement (sandbox+test+onay) → F6 dashboard → F7 CI/DevSecOps → F8 7/24, Redis, ölçek.

## MVP kapsamı (F1)
12 ajan kaydı (stub), RBAC, hash zincirli audit, kuyruk (retry/limit), onay akışı, kill switch, FastAPI uçları, testler.

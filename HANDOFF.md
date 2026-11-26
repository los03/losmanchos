# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: önce **CLAUDE.md** oku (mimari harita), sonra bu dosyadaki "Açık oturum"a bak (`python -m agent.handoff status` da çalışır).
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
<!-- OPEN:BEGIN -->
**Görev:** Tek main + kod grafı devam; büyük metot refaktörü + client sağlamlığı
**Dal:** `claude/continue` (TEK aktif; main yalnız birleşmeyle ilerler; force-push/filter-repo/dal silme YOK)
**Başladı / güncel:** 2026-11-26 · Termux kurulumu kırıktı (deepseek-pow pydantic-core/maturin ile aarch64-linux-android'de derlenmiyor) → düzeltildi
**Durum:** YARIM (küçük kuyruk) — pytest 1550 geçti / 1 skip (deepseek-pow KURULU DEĞİLKEN de); canlı DeepSeek ÇALIŞIYOR (Actions); live-guard canlı geçti
**Sonraki ajan girişi:** clone + checkout claude/continue; pip install; pytest yeşil tut; canlı işler Actions'ta (live.yml / live-guard.yml; sandbox DeepSeek'e erişemez, EVREN dahil hiçbir dış API'ye çıkamaz); `live` dispatch (kaggle=true) ile Kaggle APK fix'ini doğrula; Termux'tan EVREN bağlantısını doğrula (aşağıya bak)

**Bu turda:**
- **Termux kurulum hatası düzeltildi:** `requirements.txt`'teki `deepseek-pow` satırı Termux'ta (`u0_a632@localhost`, Python 3.14, aarch64-linux-android) `pip install -r requirements.txt` adımını tamamen kırıyordu — `deepseek-pow`'un bağımlılığı `pydantic-core`, Rust/maturin ile derleniyor ve `aarch64-unknown-linux-android` hedefi rustup'ta desteklenmiyor ("Target triple not supported"). Oysa `deepseek-pow` zaten SADECE x86/CI'de gereken bir yedek: Termux'ta repo kökündeki `pow_native` (ARM64 ELF, `/system/bin/linker64` interpreter'lı) + `librscrypto.so` ile PoW yerel/native çözülüyor, `agent/client.py::_solve_wasm` yalnız `pow_native` çalışmazsa devreye giriyor. Düzeltme: `deepseek-pow` ana `requirements.txt`'ten çıkarıldı (yorum satırı olarak neden + nasıl kurulacağı bırakıldı); `live.yml` ve `live-guard.yml` (gerçek DeepSeek çağrısı yapan, x86 runner'lı iki iş akışı) artık `deepseek-pow`'u satırda açıkça kuruyor — `cron-tick.yml`/`run-agent.yml`/`run-agent-batch.yml` zaten böyle yapıyordu, değişmedi. `test.yml`, `train-cpu.yml`, `train-cloud.yml`, `selftrain-smoke.yml` DeepSeekClient'ı canlı çağırmıyor, dokunmadım. Doğrulama: deepseek-pow bilgisayardan kaldırılıp tam pytest + test_offline tekrar koşuldu, hâlâ yeşil
- Gözlemlenen yan etki (bug değil, beklenen): `state/` gitignore'lu olduğu için her `rm -rf && git clone` sonrası `python -m agent.capabilities`'teki "geçmiş gözlem" sayacı sıfırlanıyor (önceki oturumda 104 kayıt vardı, şimdi 0) — proje kuralı (`state/` commit edilmez) böyle diktiği için normal, ama kullanıcının her testte temiz klon isteği ile bu local gözlem geçmişinin hiç birikmeyeceği anlamına geliyor; istenirse ileride state/observations.* için ayrı, isteğe bağlı bir "yedekle/geri yükle" script'i (DeepSeek token'ı gibi state/ dışına çıkarmadan) düşünülebilir — şimdilik dokunulmadı, kullanıcıya bilgi verildi
- EVREN/SAYZEK platformu (https://evren-llmapi.ssyz.org.tr/v1, OpenAI-uyumlu, header `X-API-Key`, modeller: auto/glm-5.3/deepseek-v4-flash/qwen3.8-flash-next/gemma-4-31b/qwen3-vl-30b/dots-ocr/qwen3-asr-1.7b) için `agent/openai_client.py` genişletildi: standart `Authorization: Bearer` yerine özel header gönderebiliyor (`LOS_OPENAI_API_KEY_HEADER`, varsayılan "Authorization"; EVREN için "X-API-Key" + prefiksiz anahtar); `list_models()` eklendi (GET /models, bağlantı/anahtar doğrulama için). `config.py`'a `openai_api_key_header` eklendi. Testler: `tests/test_openai_client.py::test_custom_auth_header_x_api_key`, `::test_list_models_parses_openai_schema`, `::test_list_models_http_hata`
- **EVREN canlı doğrulama TAMAMLANDI (2026-11-26, GitHub Actions `live.yml` run 45762915338, claude/continue):** sandbox'tan DNS çözülemiyordu, bu yalnızca sandbox'ın ağ kısıtlamasıydı. `live.yml`'e yeni bir "EVREN/SAYZEK canlı doğrulama" adımı eklendi (secret: `LOS_OPENAI_API_KEY`, repo'ya GitHub API ile sealed-box şifrelemesiyle eklendi); runner'dan gerçek istek gönderildi.
  **Sonuç: ağ bağlantısı başarılı (DNS/erişim sorunu yok), ancak API `HTTP 401 Geçersiz API anahtarı (unauthorized)` döndürdü.** Yani verilen `evren_plt_SXWvOn0y-gqm9YI2czMgw4agLIFi-ZDJvp3TOwonrGM` anahtarı EVREN sunucusu tarafından reddediliyor — süresi dolmuş/iptal edilmiş/yanlış olabilir. Kod tarafında (openai_client.py, X-API-Key header akışı) bir sorun yok; hata net bir auth hatası.
  **Sonraki adım:** EVREN/SAYZEK panelinden geçerli/yeni bir API anahtarı alınıp hem Termux ortam değişkeninde hem de (test için) GitHub secret `LOS_OPENAI_API_KEY` güncellenmeli. Aynı zamanda DeepSeek token'ı da bu koşuda `INVALID_TOKEN` döndü (state/token süresi dolmuş, ayrı konu — `cron-tick`/`run-agent` oturumlarında yenilenmesi gerekiyor).
  CONFIG.provider="openai" seçildiğinde loop.py/client akışının DeepSeek'e özel varsayımlar (session_id formatı vb.) yapıp yapmadığı kontrolü, geçerli bir anahtarla gerçek bir `complete()` yanıtı alınınca tekrar ele alınacak (401'de session hiç açılmıyor, bu yüzden o kontrol şu an eksik kalıyor).

**AÇIK (öncelik):**
1. ~~EVREN canlı doğrulama~~ TAMAMLANDI — açık kalan: geçerli EVREN API anahtarı tedarik edilip tekrar doğrulanmalı (yukarı bak); DeepSeek token da yenilenmeli (INVALID_TOKEN)
2. Kaggle APK (3b) — dataset bekleme fix'i (`_upload_dataset` wait 600→1200s) canlıda hâlâ doğrulanmadı: `live` dispatch (kaggle=true) sonucunu commit yorumundan oku; hâlâ hata varsa wait'i artır / wheelhouse'u cache'le
3. Büyük metotlar (karakterizasyon testi önce): loop_bugbounty._iterative_improve 180, method.run 170, losmanchos.main 166, method._exec_http 156, handle_command 154, loop_evolution._run_evolution 146, client._complete_raw 144
4. Hakem dosyaları: değiştirilmedi
<!-- OPEN:END -->

## Geçmiş
<!-- HISTORY -->
- 2026-11-25 04:54 · Orkestra şefi mimarisi: çökme koruması + oturumlar arası devir + şişme temizliği → 5 dal main'e birlestirildi (improve-2026-11-25, own-llm-port, more-tests, agent-work) + Kaggle selftrain hattı local-model-merge'den seçici taşındı (933 test, ruff temiz); fixes-on-main/train-pipeline/stream-and-e2e/trace-collect/guard-monotonic henüz birleşmedi (çok eski çatal, elle entegrasyon gerek)

# Losmanchos nedir, nasıl çalışır? (sıfırdan anlatım)

## Tek cümle
Losmanchos, **Termux'ta (Android telefon) çalışan otonom bir yapay zekâ ajanıdır**: sen doğal dille
istek yazarsın, o düşünür, komut çalıştırır, dosya düzenler, hatasından öğrenir ve **kendi kodunu da geliştirebilir**.

## Üç parça
| Parça | Rolü | Nerede |
|---|---|---|
| **Beyin** | Düşünen dil modeli (varsayılan DeepSeek; Claude/OpenAI/yerel model de olur) | `agent/client.py` ve kardeşleri |
| **Eller** | Komut çalıştırma, dosya okuma/yazma, internet, Termux ayarı | `agent/executor.py`, `tools/` |
| **Hafıza + hakem** | Öğrendiği stratejiler, test kapısı, güvenlik kuralları | `agent/memory.py`, `guard.py`, `evolution_gate.py` |

Esas iş **git/GitHub'da** yürür (CI, testler, Kaggle, APK analizi). Termux yalnızca bağlantı ve dosya taşır.

## Bir isteğin yolculuğu
1. `losmanchos.py` isteği alır → `agent/loop.py` (`AgentLoop.run`).
2. İstek önce **netleştirilir**, sonra **niyeti** sınıflanır (`intent.py`).
3. Niyete göre yol:
   - düz shell komutu → LLM'siz doğrudan çalışır (token tasarrufu)
   - daha önce çözülmüş benzer iş → **öğrenilmiş strateji** LLM'e gitmeden uygulanır (`learned_router.py`)
   - bug bounty → keşif + yöntem motoru (`loop_bugbounty.py`)
   - "kendini geliştir" → evrim (`loop_evolution.py`)
   - genel görev → **yöntem motoru** (`method.py`): adım adım, her adımda gözlem → karar
4. Her komut `executor` + `safety` süzgecinden geçer; sonuç hafızaya yazılır.

## Kendini geliştirme (evrim) ve güvenlik
Ajan kendi kodunu değiştirebilir ama:
- değişiklik **testlerden** geçmezse geri alınır (git ile; `.bak` dosyası üretilmez),
- **hakem dosyaları** (`guard.py`, `selfheal.py`, `evolution_gate.py`, `test_runner.py`...) ajan tarafından değiştirilemez,
- token'lar `state/` içinde kalır, git'e **asla** girmez.

## Repo haritası
| Yer | İçerik |
|---|---|
| `agent/` | çekirdek: döngü, yöntem motoru, istemciler, hafıza, evrim |
| `tools/` | ajanın kullandığı araçlar (ağ, Kaggle, damıtma...) |
| `skills/` | beceri paketleri (Kaggle işi, dosya arama...) |
| `scripts/` | Termux kurulum, git akışı (`gitlive.sh`), CI tetikleme |
| `tests/` | ~960 test; evrim kapısı bunları çalıştırır |
| `.github/workflows/` | `test` (her push), `live` (canlı LLM), `apk` (APK analizi), `run-agent` (evrim) |
| `state/` | çalışma verisi, token (**git dışı**) |
| `HANDOFF.md` | oturumlar arası devir: "yarım iş var mı?" |
| `CLAUDE.md` | yeni ajan için hızlı giriş |
| `CODEMAP.md` | **otomatik üretilen dosya haritası** (aşağıya bak) |

## Kod grafı: her şeyi okumadan yol bulmak
~260 Python dosyasını her oturumda okumak hem yavaş hem pahalı. Bu yüzden proje bir **düğüm ağı** olarak haritalanır:
her dosya bir düğüm (özet, sınıf/fonksiyonlar ve satır aralıkları), her `import` bir kenar.

```
python -m agent.codegraph find <kelime>    # hangi dosya bununla ilgili?
python -m agent.codegraph show agent/method.py   # düğüm + ne kullanıyor + kim kullanıyor
python -m agent.codegraph impact agent/client.py # değişirse kim etkilenir, hangi testler koşulmalı
python -m agent.codegraph orphans          # kimsenin kullanmadığı (ölü) dosyalar
python -m agent.codegraph build            # CODEMAP.md'yi yenile (commit öncesi)
```
Artımlıdır: dosyanın sha1'i değişmediyse yeniden okunmaz, sorgular haritayı kendiliğinden tazeler.
Ajan akışı: **haritaya bak → ilgili düğüm + komşuları oku → sadece gerekli satır aralığını aç.**

## Çalıştırma
```
pip install -r requirements.txt
python -m pytest -q          # testler
python losmanchos.py         # ajanı başlat (DeepSeek token'ı state/token içinde)
```
Termux'ta ilk kurulum: `scripts/termux_kurulum.sh` (token'ı bir kez kaydeder, sonra `git pull/push` token'sız çalışır).

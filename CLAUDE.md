# CLAUDE.md — Losmanchos hızlı giriş (yeni oturum BURADAN)

Termux'ta çalışan **otonom LLM ajanı**: düşünen LLM (varsayılan DeepSeek) + eli-ayağı Termux. Doğal dil komutu → bug bounty, dosya/komut, Termux ayarı, **kendi kodunu geliştirme (evrim)**.

## Başlangıç (sırayla)
1. `git pull --ff-only` + `python -m agent.durum` (~25 satır: dal, commitler, pano, açık işler). HANDOFF/CLAUDE'u baştan sona okuma.
2. `HANDOFF.md`: "Açık oturum" doluysa iş YARIM, oradan devam. Yalnız `[~]` açık satırlar; kapananlar `docs/HANDOFF_ARSIV.md` (okunmaz).
3. `python -m agent.autopilot status` → açık/sahipli görevler. Çalışmadan `claim`, bitince `done <id> "not"` (olmadıysa `fail`/`release`); yeni: `add "görev"`. Başkasının claim'ine dokunma (45 dk sonra düşer). Pano: `board/events.jsonl`. Otopilot yalnız `claude/continue`'da; hakem dosyası değişir/test kırmızıysa geri alır; saatte ≤4 iş.
4. Test: `python -m pytest -q` (sandbox'ta `pip install -r requirements.txt`; `httpx` şart).

## Dal politikası (KARAR 2026-11-26)
TEK aktif dal `claude/continue`. Main'e doğrudan push YOK; main yalnız claude/continue → main birleşmesiyle ilerler (`git checkout main && git merge --ff-only origin/claude/continue && git push`). Yeni claude/* dalı AÇILMAZ; eski dallar ARŞİV (silinmez). Force-push/filter-repo yok. İstisna: `scripts/gitlive.sh` (inbox/live-trigger, CI tetik dosyaları) main'e yazar — kod değil.

## Token disiplini (zorunlu, tek liste)
1. Selam/nezaket/kapanış yok; doğrudan sonuç, kısa, tekrarsız.
2. **Önce graf:** `python -m agent.codegraph find <kelime>` | `show <dosya>` | `impact <dosya>`; sonra en fazla ~80 satır pencere (`file_map`/`read_range`). Commit öncesi `codegraph build`. Ölü kod: `orphans`.
3. `CODEMAP.md` (15 KB) ve `docs/HANDOFF_ARSIV.md` (56 KB) OKUMA, yalnız `grep`. `state/`, `*.json` önbelleklerine `grep -r`/`cat` atma.
4. Script'e yaptır: `python -m agent.hizli test` (değişenin testleri; push öncesi `test --tam`), `fark` (kısa diff), `kos -- <komut>` (son 12 satır). Ham pytest/git diff/pip çıktısını basma. Full suite push öncesi bir kez.
5. Tek çalışma ağacı: yeniden `git clone` yok. Tek amaç/tur.
6. **≤2 skill + ≤2 MCP/araç** (`skillbook.match` / `mcp_hub suggest`); `python -m agent.skillbook match "<görev>"` → ad; `load_skill(ad)` ile yalnız seçileni yükle, bitince düşür. `skills/README.md`'yi OKUMA (insan dizini).
7. DeepSeek kotası boş/rate-limit iken batch tetikleme.
8. Olmayan aracı "kullandım" deme; İHTİYAÇ bildir (kurulum/anahtar). Uzun geçmişte eski turları özetle.

## Oturum kesilebilir
Küçük parça → `hizli test` → ayrı commit → HANDOFF'a 1-2 satır. Büyük işi tek commit'e bırakma. HANDOFF kısa: oturum sonu 3–8 satır.

## Actions önce (kullanıcı kuralı)
Tam test, video/Short render, build, ağır iş yerelde DEĞİL Actions'ta (`test.yml`, `short.yml`, `short-batch.yml`...). Akış: küçük commit → push → workflow tetikle → **tek** sonuç oku (ara poll yok) → HANDOFF'a yaz. "Geçti" demeden son çalışmanın durumunu oku. Push token'ı yoksa iste; yoksa yerel commit + patch yedeği, HANDOFF'a "Actions bekliyor". Canlı LLM testi yalnız Actions'ta (`live.yml`/`live-guard.yml`, bkz `docs/CANLI_TEST.md`).

## Kurallar (bozma)
- **Hakem dosyaları** (`CONFIG.judge_files`: guard.py, selfheal.py, agent/handoff.py, self_test.py, test_runner.py, evolution_gate.py, self_tools.py) ajan tarafından DEĞİŞTİRİLEMEZ.
- `state/` (token dâhil), `download/`, `apk/` git'e girmez (.gitignore). Token'ı commit'leme/loglama.
- `.bak` üretme (geri alma git). Her değişikliğe `tests/test_<modul>.py` yaz (evrim kapısı yalnız bunu çalıştırır). Sandbox'ta denenemeyeni "denenmedi" yaz.
- Termux: `/tmp` yazılamaz (`executor.fix_tmp` çevirir); bilgisayar/ADB yok; ağ kopar → `tools/net.wait_online`.

## Konu skill'leri (ihtiyaç olunca yükle)
- `webterm`: agent.webterm, livesync, autopull, idle_evolve.
- `beyin-graf`: tools/beyin_graph, `@@BEYIN`/`@@GOREV`.
- `mcp-kur`: mcp_server/mcp_client/mcp_hub.
- Mimari: `docs/MIMARI.md`; sıfırdan anlatım: `docs/NASIL_CALISIR.md`.

## Bitirirken
HANDOFF güncelle (yapılan/AÇIK/checkpoint/branch), push. Kullanıcıya: değişiklik 3-5 satır + Termux'ta tek blok `git pull`/test komutları + test edemediklerin.

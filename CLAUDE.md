# CLAUDE.md — Losmanchos'a hızlı giriş (yeni oturum BURADAN başlasın)

Bu, Termux'ta çalışan **otonom bir LLM ajanıdır**. Mimari: **düşünen LLM** (varsayılan
DeepSeek), **eli-ayağı Termux**. Kullanıcı doğal dilde komut verir; ajan Termux'ta
yapar: bug bounty, dosya/komut, Termux ayarı, ve **kendi kodunu geliştirme (evrim)**.

## İLK İŞ: durumu oku
0. **Tek komut:** `python -m agent.durum` (~25 satır: dal, commitler, pano, açık işler). HANDOFF/CLAUDE'u baştan sona okuma; ayrıntı docs/ altında.
1. `HANDOFF.md` oku — "Açık oturum" doluysa iş YARIM, oradan devam et.
2. `python -m pytest -q` çalıştır (sandbox'ta `pip install -r requirements.txt` gerekebilir; `httpx` şart).
3. Dal politikası (2026-11-26, KARAR — kullanıcı yetkiyi ajana verdi): TEK aktif çalışma dalı `claude/continue` (main'den türer, main'den geride değil). Kod ajanı main'e doğrudan push ETMEZ; main yalnız claude/continue → main birleşmesiyle ilerler (kullanıcı PR'ı veya `git checkout main && git merge --ff-only origin/claude/continue && git push`). Yeni claude/* dalı AÇILMAZ. Eski dallar ARŞİV: dokunulmaz, silinmez (hiçbiri main'e ancestry ile birleşmiş değil; silmek commit kaybettirir). Force-push/filter-repo yok. İstisna: `scripts/gitlive.sh` (inbox/live-trigger, CI tetik dosyaları) main'e yazmaya devam eder — kod değil.
4. **Dosyaları tek tek okuma — önce grafı sorgula:** `python -m agent.codegraph find <kelime>`,
   `show <dosya>`, `impact <dosya>`; tüm harita `CODEMAP.md`. Sıfırdan anlatım: `docs/NASIL_CALISIR.md`.
   Commit öncesi `python -m agent.codegraph build`. Ölü kod avı: `orphans`.
5. **Token tasarrufu:** `CODEMAP.md` (13 KB) ve `docs/HANDOFF_ARSIV.md` (56 KB) OKUMA, yalnız `grep`; `state/`, `*.json` önbelleklerine `grep -r`/`cat` ATMA (devasa çıktı);
   dosya yerine graf sorgusu, dosya içinde `file_map`/`read_range` kullan.

## TOKEN BİTEBİLİR — HER OTURUM (zorunlu)
Oturum her an kesilebilir; yarım iş kaybolmasın.
1. Başla: `git pull --ff-only` + `python -m agent.durum`. HANDOFF'u baştan sona OKUMA (yalnız `[~]` açık satırlar; kapananlar docs/HANDOFF_ARSIV.md, okunmaz).
2. Küçük parça → test (`agent.hizli test`) → ayrı commit → HANDOFF'a 1-2 satır. Büyük işi tek commit'e bırakma.

## ACTIONS ÖNCE (kullanıcı kuralı, zorunlu)
İşler GitHub Actions'ta yapılır; sonuç her zaman güncel ve tek yerde olsun.
1. Tam test, video/Short render, build, ağır işler yerelde DEĞİL Actions'ta (`test.yml`, `short.yml`, `short-batch.yml`...). Yerelde yalnız hızlı hedefli test.
2. Akış: küçük commit → push → workflow tetikle/bekle → **tek** sonuç oku (ara poll yok) → HANDOFF'a sonucu yaz.
3. Yerel çıktıya değil Actions sonucuna güven; "geçti" demeden önce son çalışmanın durumunu oku.
4. Push token'ı yoksa kullanıcıdan iste; yoksa yerel commit + patch yedeği, HANDOFF'a "Actions bekliyor" yaz.

## ORTAK PANO + OTOPİLOT (git = sunucu; Termux, Claude, her ajan aynı yerden çalışır)
Direktifler `board/events.jsonl` panosunda (append-only; çakışmaz). Oturum başında HANDOFF'tan ÖNCE:
`python -m agent.autopilot status` → açık/sahiplenilmiş görevler. Çalışmadan önce `claim`, bitince `done <id> "not"`
(olamadıysa `fail`/`release`). Yeni direktif: `python -m agent.autopilot add "görev"`. Başkasının claim'li görevine dokunma
(45 dk sonra düşer). Termux'ta sürekli mod: `python -m agent.autopilot loop` (durdur: `stop`). Otopilot yalnız
`claude/continue`'da çalışır, hakem dosyası değişirse veya test kırmızıysa işi geri alır; saatte en çok 4 iş.

## AJAN OTURUM DİSİPLİNİ (token — zorunlu)
Bu kurallar hem insan hem kod ajanı için: gereksiz tur/çıktı = maliyet.

1. **Tek çalışma ağacı.** Yeniden `git clone` YOK; var olan dizinde `git pull --ff-only`.
0. **Script'e yaptır:** `python -m agent.hizli test` (değişenin testleri, tek satır özet; push öncesi `test --tam`), `fark` (kısa diff), `kos -- <komut>` (yalnız son 12 satır). Ham pytest/git diff/pip çıktısını LLM'e basma.
2. **Hedefli test.** Değişen modül: `python -m pytest -q tests/test_<ilgili>.py`.
   Full suite yalnız push öncesi **bir kez** (`python -m pytest -q`).
3. **Dar okuma.** Tüm dosya/`sed` ile yüzlerce satır yok. Önce `codegraph find|show|impact`,
   sonra en fazla ~80 satır pencere. Web aramada özet yeterli, uzun sayfa dump yok.
4. **Actions.** Workflow tetikle; ara poll yağmuru yok. Bitince **tek** status/yorum oku.
5. **DeepSeek kotası.** Boş/rate-limit varken batch tetikleme.
6. **Tek amaç/tur.** Aynı turda hem büyük keşif hem büyük feature şişirmesi yok.
7. **HANDOFF kısa.** Her oturum sonu 3–8 satır; roman yazma.

## TOKEN & ARAÇ TASARRUFU PROTOKOLÜ (zorunlu, her oturum)
1. Giriş/nezaket/kapanış cümlesi yok; doğrudan sonuç. Kısa, net, emir kipi. Tekrar yok.
2. Tüm Skill/MCP/araç şemasını bağlamda tutma. Görev başına en uygun **≤2 skill + ≤2 MCP/araç** seç (skillbook.match/mcp_hub.suggest ile), iş bitince bağlamdan düşür. Seçilmeyenin detayını yükleme.
3. Büyük araç/MCP/komut çıktısını HAM alma; filtrele/özetle, yalnız gerekli alan (`hizli kos/fark`, dar okuma, graf sorgusu).
4. Kod/JSON/çıktıda gereksiz yorum/boşluk/süs yok.
5. Olmayan aracı "kullandım" deme; yoksa İHTİYAÇ bildir (kurulum/anahtar).
6. Uzun geçmişte eski turları özetle, yalnız güncel bağlamı tut.

## KURALLAR (bozma)
- **Hakem dosyaları** (`CONFIG.judge_files`: guard.py, selfheal.py, agent/handoff.py,
  self_test.py, test_runner.py, evolution_gate.py, self_tools.py) ajan tarafından
  DEĞİŞTİRİLEMEZ; insan/Claude düzenleyebilir ama dikkatle.
- `state/` (token dâhil), `download/`, `apk/` **git'e girmez** (.gitignore). Token'ı
  asla commit'leme/loglama.
- `.bak` üretme — geri alma git ile.
- Her değişikliğe **test yaz** (`tests/test_<modul>.py`). Evrim kapısı sadece bu adı çalıştırır.
- Sandbox'ta denenemeyeni "denenmedi" diye not düş.

## MİMARİ HARİTASI
Ayrıntı `docs/MIMARI.md`'de (ihtiyaç olunca oku). Önce graf: `python -m agent.codegraph find <kelime>`.

## TERMUX NOTLARI
- `/tmp` yazılamaz → `executor.fix_tmp` otomatik çevirir; LLM'e de "kullanma" kuralı var.
- Kullanıcı Termux'ta, bilgisayar/ADB yok. Ağ sık kopar → `tools/net.wait_online`.

## BİTİRİRKEN
`HANDOFF.md` güncelle (yapılan/AÇIK/checkpoint/branch), push et. Kullanıcıya: ne değişti
(3-5 satır) + Termux'ta tek blokta `git pull`/test komutları + test edemediklerin.

## TEK ARAYÜZ (Termux): `python -m agent.webterm` → beyin sayfası + alttan açılan terminal çekmecesi (losmanchos.py REPL'i aynen); açılışta basılan ?k=TOKEN adresini aç. CANLI GİT: görev bitince `agent/livesync.py` değişiklikleri claude/continue'ya iter (hakem dosyaları/sırlar hariç, kod için sözdizimi+hızlı test kapısı); özet `live/log.md`. İlk kez: `GH_TOKEN=... python -m agent.webterm`. Ayrı beyin: `python -m tools.beyin_graph --serve 8099`. SOHBET: beyin sayfasındaki sohbet (/ask) webterm'de AgentLoop'a gider (agent_ask), düz LLM değil. OTO-ÇEKME: `agent/autopull.py` 30 sn'de claude/continue'yu çeker (ajan boştaysa, çatışmada yerel iş korunur); .py değiştiyse kod yüklenebiliyorsa sunucu kendini yeniden başlatır; token `state/webterm_token`'da kalıcı (LOS_AUTOPULL=0 kapatır). BOŞTA OTO-EVRİM: `agent/idle_evolve.py` — ajan ≥20 dk boşta ve testler yeşilse saatte ≤1 kez bir iyileştirme turu dener; her tur GATED `autopilot.run_once` üstünden (hakem dosyası/test kapısı/gerçek-değişiklik; başarısızsa `_revert`). Pano+discover (yarım HANDOFF, kırık test) boşsa LLM'e küçük bir fikir sordurup `[oto-evrim]` görevi ekler. Kapat: `LOS_IDLE_EVOLVE=0` (ayarlar: `LOS_IDLE_SECS`, `LOS_IDLE_MAXHR`). Log: `live/log.md`.

## Beyin v6: düğüm boyutu/merkezlik = önem (bağlantı+kullanım sıklığı); sınıflar kümelenir (grp()); 🧾 paneli son commit'leri kaynak rozetiyle gösterir; fetch 10 sn token'lı (livesync.token). Şablon değişince: node --check + tests/test_beyin_graph.py.

## Beyin grafı (canlı sayfa)
`python -m tools.beyin_graph` → reports/beyin.html (nöron=modül, sinaps=import, araçlar, LLM'e giden/gelen sinyaller, yeni sinaps=yeşil). Termux'ta gerçek canlı: `--serve` (127.0.0.1:8099). Actions: beyin.yml (artifact).
**Sohbetle değişiklik (karar 2026-11-28: her şey git'te):** `--serve` sohbetinde LLM yanıt sonuna `@@BEYIN {json}` (nokta ekle/güncelle/sil → `reports/beyin_custom.json` + yalnız o dosyayı `claude/continue`'ya commit+push) veya `@@GOREV metin` (pano görevi, git) yazar; sunucu çalıştırır (`_apply_directives`). LLM 'yapamam' demez. Özel noktalar repodaki dosyadan gelir (db DEĞİL); claude.ai artifact'ındaki db noktaları geçicidir.

## Canlı LLM testi
Sandbox'tan DEĞİL, GitHub Actions'tan (live.yml / live-guard.yml). Ayrıntı: `docs/CANLI_TEST.md`.


## MCP
- agent/mcp_server.py: projeyi MCP sunucusu olarak açar (stdio/http, izin listeli).
- agent/mcp_client.py: mcp.json'daki harici sunuculara bağlanır (McpManager.call('sunucu.arac', args)); allow listesi, zaman aşımı korumalı.
- agent/mcp_hub.py: katalog(20) + suggest(metin) + ensure(ad) + create_server(ad, aciklama) (agent/mcp_servers/<ad>.py şablonu). CLI: `python -m agent.mcp_hub suggest "<görev>"` (≤2 ilgili MCP), `ensure <ad> [--kur]`, `liste`. Loop istemi görev başına en ilgili skill'i (AKTİF SKILL) + ≤2 MCP'yi (İLGİLİ MCP) otomatik yüzeye çıkarır.

# Losmanchos

[![Test](https://github.com/los03/losmanchos/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/los03/losmanchos/actions/workflows/test.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue) ![Lisans](https://img.shields.io/badge/lisans-MIT-green)

Termux'ta çalışan **otonom LLM ajanı**. Mimari: *düşünen* LLM (varsayılan DeepSeek) +
*eli-ayağı* Termux. Kullanıcı doğal dilde komut verir; ajan Termux'ta yapar: bug bounty
recon, dosya/komut işleri, Termux ayarı ve **kendi kodunu geliştirme (evrim)**. Ağır/uzun
işler GitHub Actions'a (ve istenirse Kaggle'a) devredilir.

> Yeni oturum buradan değil, **`CLAUDE.md`**'den başlasın (mimari harita + oturum disiplini).
> Tek komut özet: `python -m agent.durum`.

## Tek arayüz
```bash
GH_TOKEN=<token> python -m agent.webterm      # ilk sefer; sonra sadece: python -m agent.webterm
```
Açılışta basılan `http://127.0.0.1:8100/?k=<token>` adresini aç: **beyin sayfası** (modüller
= nöron, importlar = sinaps, canlı değişiklik akışı) + alttan açılan **terminal çekmecesi**
(losmanchos REPL'i birebir) tek sayfada. Sohbet `/ask` düz LLM değil, aynı `AgentLoop`'a gider.

- Sağlık: `curl 127.0.0.1:8100/health` → `{ok,busy,branch,head,uptime_s}` (yetkisiz, sır yok).
- Güvenlik: yalnız `127.0.0.1` + `?k=TOKEN` çerezi + Host denetimi.
- Ayrı beyin grafı (sohbetsiz): `python -m tools.beyin_graph --serve 8099`.

## 7/24 online (telefona/VPS'e bağımsız)
```bash
scripts/online.sh 8100            # webterm'i çökmede artan beklemeyle ayakta tutar
```
`live/log.md` + `state/logs/online.log`'a yazar, Termux `wake-lock` alır. VPS'te systemd:
`scripts/losmanchos.service` (`Restart=always`). Mimari plan: **`docs/ONLINE.md`**.

## Git = sunucu (pano + canlı senkron)
- **Pano:** direktifler `board/events.jsonl`'de (append-only). `python -m agent.autopilot
  status | add "görev" | claim <id> | done <id> | loop`. Termux/Actions/Claude aynı panodan.
- **Canlı git:** `agent/livesync.py` görev çıktısını `claude/continue`'ya iter (hakem
  dosyaları + sır kalıpları hariç, kod için test kapısı). `agent/autopull.py` 30 sn'de bir çeker.
- **Dal politikası:** TEK aktif çalışma dalı `claude/continue`; `main` yalnız birleşmeyle
  ilerler. Force-push / dal silme YOK.

## Dizin yapısı
| Yol | Ne işe yarar |
|---|---|
| `agent/` | Çekirdek: `loop.py` orkestratör, `method.py` adım motoru, `client.py` DeepSeek, `webterm.py` arayüz, `livesync.py`/`autopull.py` canlı git, `autopilot.py` pano, `skillbook.py` skill'ler, `mcp_*.py` MCP, `kaggle_*.py` devir |
| `tools/` | Ajanın çağırdığı araçlar (dosya, kod, diff, apk, `beyin_graph.py`, `mcp_tools.py`, `meter.py`...) |
| `skills/` | 37 tembel yüklenen yetenek (`SKILL.md` + gerekirse `DETAY.md`) — indeks: [`skills/README.md`](skills/README.md) |
| `aegis/` | AEGIS AI (Faz 1): ayrı FastAPI servisi — bkz. [`aegis/README.md`](aegis/README.md) |
| `board/` | Ortak görev panosu (`events.jsonl`, append-only) |
| `live/` | Canlı senkron çıktısı: `log.md`, `chat.jsonl`, `work/` |
| `lineage/` | Evrim/koşu izleri |
| `tests/` | Her modül için `test_*.py` — `pytest -q` (2400+ test) |
| `scripts/` | Kabuk betikleri: `online.sh` (supervisor), `termux_kurulum.sh`, `gitlive.sh`, `apk_gonder.sh`, `tetikle.sh` |
| `docs/` | `MIMARI.md`, `NASIL_CALISIR.md`, `ONLINE.md`, `CANLI_TEST.md`, `HANDOFF_ARSIV.md`, arşiv notları |
| `.github/workflows/` | `test.yml`, `live.yml`, `otopilot.yml`, `apk.yml`, `beyin.yml`, `run-agent.yml`... |
| `state/` | **git'e girmez**: token (`gh_token`, `token`), çalışma-anı verisi |
| `mcp.json` | Dış MCP sunucuları (allow listeli) |


## Kurulum (Termux)
```bash
pkg install -y python git termux-api
git clone https://github.com/los03/losmanchos.git && cd losmanchos
pip install -r requirements.txt        # httpx şart
mkdir -p state && echo 'DEEPSEEK_TOKEN' > state/token && chmod 600 state/token
```
DeepSeek token: chat.deepseek.com → F12 → Console →
`JSON.parse(localStorage.getItem("userToken")).value` → `state/token`.
GitHub token (canlı git için): `GH_TOKEN` env ile bir kez başlat; `state/gh_token`'a (0600)
yazılır, sonraki oturumlarda env gerekmez. Token asla commit'lenmez/loglanmaz.

## Geliştirme
```bash
python -m pytest -q                    # tüm suite (push öncesi)
python -m agent.codegraph build        # commit öncesi kod grafı + CODEMAP.md
python -m agent.codegraph find <kelime>|show <dosya>|impact <dosya>
```
- Her değişikliğe test (`tests/test_<modul>.py`).
- Hakem dosyaları (guard.py, selfheal.py, agent/handoff.py, self_test.py, test_runner.py,
  evolution_gate.py, self_tools.py) ajan tarafından değiştirilmez.
- Çökme koruması: `python guard.py` (alt süreçte çalıştırır, çökerse kurtarır/onarır).

## Token tasarrufu
```bash
python -m agent.hizli boyut              # oturum başı sabit maliyet (dosya bayt/~token)
python -m agent.skillbook match "<görev>"  # ≤2 ilgili skill adı (dizini okumadan)
python -m agent.hizli olcum --baseline   # sonra görev koştur → `olcum` önce/sonra farkı
```

## Oturumlar arası devir
İş yarıda kalırsa durum git'te: `python -m agent.handoff status` (ya da `HANDOFF.md` "Açık oturum").

## Lisans
MIT

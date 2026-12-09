---
name: webterm
description: Termux tek arayüz (agent.webterm), canlı git (livesync), oto-çekme (autopull), boşta oto-evrim (idle_evolve) — çalıştırma, ayar, kapatma
tags: webterm, livesync, autopull, idle_evolve, termux, arayüz, canlı git, oto-evrim, sunucu, token, GH_TOKEN
---

# webterm — Termux tek arayüz

- Başlat: `python -m agent.webterm` → beyin sayfası + alttan terminal çekmecesi (losmanchos.py REPL'i aynen). Açılışta basılan `?k=TOKEN` adresini aç. İlk kez: `GH_TOKEN=... python -m agent.webterm`.
- Ayrı beyin: `python -m tools.beyin_graph --serve 8099`.
- Sohbet: beyin sayfasındaki `/ask` webterm'de AgentLoop'a gider (`agent_ask`), düz LLM'e değil.
- **Canlı git:** görev bitince `agent/livesync.py` değişiklikleri `claude/continue`'ya iter (hakem dosyaları/sırlar hariç; kod için sözdizimi + hızlı test kapısı). Özet: `live/log.md`.
- **Oto-çekme:** `agent/autopull.py` 30 sn'de `claude/continue`'yu çeker (ajan boştaysa; çatışmada yerel iş korunur). `.py` değiştiyse ve kod yüklenebiliyorsa sunucu kendini yeniden başlatır. Token `state/webterm_token`'da kalıcı. Kapat: `LOS_AUTOPULL=0`.
- **Boşta oto-evrim:** `agent/idle_evolve.py` — ajan ≥20 dk boşta ve testler yeşilse saatte ≤1 iyileştirme turu; her tur GATED `autopilot.run_once` üstünden (hakem dosyası/test kapısı/gerçek-değişiklik; başarısızsa `_revert`). Pano+discover boşsa LLM'e küçük fikir sordurup `[oto-evrim]` görevi ekler. Kapat: `LOS_IDLE_EVOLVE=0`; ayar: `LOS_IDLE_SECS`, `LOS_IDLE_MAXHR`.

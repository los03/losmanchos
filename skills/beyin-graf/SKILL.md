---
name: beyin-graf
description: Beyin grafı canlı sayfa (tools/beyin_graph) — sunma, sohbetle düzenleme (@@BEYIN/@@GOREV), şablon değişince test
tags: beyin, graf, beyin_graph, nöron, sinaps, düğüm, @@BEYIN, @@GOREV, canlı sayfa, serve, 8099
---

# Beyin grafı

- Üret: `python -m tools.beyin_graph` → `reports/beyin.html` (nöron=modül, sinaps=import, araçlar, LLM'e giden/gelen sinyaller, yeni sinaps=yeşil). Termux'ta canlı: `--serve` (127.0.0.1:8099). Actions: `beyin.yml` (artifact).
- **v6:** düğüm boyutu/merkezlik = önem (bağlantı + kullanım sıklığı); sınıflar kümelenir (`grp()`); 🧾 paneli son commit'leri kaynak rozetiyle gösterir; fetch 10 sn, token'lı (`livesync.token`).
- **Şablon değişince:** `node --check` + `tests/test_beyin_graph.py`.
- **Sohbetle değişiklik (karar 2026-11-28: her şey git'te):** `--serve` sohbetinde LLM yanıt sonuna `@@BEYIN {json}` (nokta ekle/güncelle/sil → `reports/beyin_custom.json` + yalnız o dosya `claude/continue`'ya commit+push) veya `@@GOREV metin` (pano görevi) yazar; sunucu `_apply_directives` ile uygular. LLM "yapamam" demez. Özel noktalar repodaki dosyadan gelir (db DEĞİL); claude.ai artifact'ındaki db noktaları geçicidir.

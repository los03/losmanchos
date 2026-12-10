# Changelog

## Unreleased
- video.sh: indirilen video otomatik `Movies/`a kopyalanır + medya taraması (YouTube/galeri görsün)
- Video: render süre tavanı 178→900 sn (görev bitince yine erken kesilir); yavaş çekim (`hiz` 0.15) tüm olayları kesmeden gösterir

## 3.1.0 (final)
- Depo kimliği: tüm commit'ler tek yazar `los03`; CI/otomasyon commit'leri de aynı kimlikle atılır; yazar/lisans sahibi `los03`
- Test: `test_oto_evrim_istemi_gercek_kaniti_tasir` gerçek HANDOFF içeriğinden bağımsız
- GitHub Models sağlayıcısı: `config.github_base_url`/`github_model`, `client._make_client_base` provider=github (`LOS_PROVIDER=github`); Termux'ta gerçek ağ + Models izinli PAT ile doğrulanmalı
- Beyin sakin görünüm: orb sürüsü ve bloom varsayılan kapalı (`?orb`, `?bloom`), evrim hue kayması kaldırıldı, olay flare'i küçültüldü
- Video: Commons'tan lisanslı görselle atıflı video (`scripts/commons_video.py`, `video-manco.yml`)
- Token tasarrufu: `CLAUDE.md` 9,6→4,4 KB; konu skill'leri (`webterm`, `beyin-graf`); `rea`/`archify` çekirdek + `DETAY.md`; `skills/README.md` kompakt
- Yeni araçlar: `agent.hizli boyut|olcum`, `agent.skillbook match`
- Pano: aynı bulgunun zaman damgalı kopyaları tekrar eklenmez (`autopilot.add_task` tekrar kontrolü)
- README: tanıtım yenilendi, gerçek test koşusundan ekran görüntüleri (`docs/img/`)
- Depo düzeni: kök dizindeki `SANDBOX_GROK_INFO.md`, `butterfly.html` → `docs/`, `gizli_pdf.py` → `scripts/`

## 3.0.0
- Tek arayüz: `agent/webterm.py` (beyin sayfası + terminal çekmecesi tek sayfada)
- Beyin grafı `tools/beyin_graph.py` (nöron/sinaps, canlı değişiklik akışı, v1–v9)
- Git = sunucu: ortak pano `board/` + `agent/autopilot.py`, `agent/livesync.py` canlı senkron, `agent/autopull.py` oto-çekme
- 7/24 online: `/health` ucu + `scripts/online.sh` supervisor + systemd (`docs/ONLINE.md`)
- MCP: `agent/mcp_server.py` / `mcp_client.py` / `mcp_hub.py` + `tools/mcp_tools.py`
- Kod grafı `agent/codegraph.py` + `CODEMAP.md`; büyük metot refaktörleri; iç dil İngilizce (token tasarrufu)
- Skill indeksi `skills/README.md` (Agent Skills biçimiyle uyumlu)

## 2.0.0
- Arac kesfi, model routing, gorev sablonlari
- Oturum kurtarma, komut replay, baglam farkindaligi
- Web aramasi, yeni komutlar, modern TUI

## 1.0.0
- PoW + SSE + rate limit
- Otonom dongu, guvenlik, bellek
- Yansima, self-critique, hata ogrenme
- Yedek, diff, rapor, sandbox

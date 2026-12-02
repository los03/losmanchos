# Changelog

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

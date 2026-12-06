---
name: mcp-kur
description: MCP sunucusu/istemcisi kur ve kullan — mcp_hub ile katalog/öner/oluştur; allow listeli, güvenli
tags: mcp, sunucu, istemci, mcp_hub, arac, entegrasyon, allow liste
---

# MCP Kur/Kullan

Dış araçları MCP ile bağla (Model Context Protocol).

## Losmanchos araçları
- `agent/mcp_hub.py`: katalog + `suggest(metin)` + `ensure(ad)` + `create_server(ad, aciklama)` (şablon: `agent/mcp_servers/<ad>.py`).
- `agent/mcp_client.py`: `mcp.json`'daki sunuculara bağlan; `McpManager.call('sunucu.arac', args)` — allow listesi + zaman aşımı.
- `agent/mcp_server.py`: projeyi MCP sunucusu olarak aç (izin listeli).

## İlke
- Yeni sunucu: önce `suggest` ile katalogda var mı bak; yoksa `create_server` şablonu.
- Araçları allow listesine ekle; zaman aşımı koy; sır'ı sunucu koduna GÖMME.
- Her yeni sunucu/araca test.

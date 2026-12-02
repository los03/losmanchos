# ONLINE.md — sistemi 7/24 ayakta tutma (pano görevi #e53d3f)

Amaç: ajan telefona/Termux'a bağımlı olmadan sürekli çalışsın. Bu dosya **mevcut yapıyı**
özetler ve 4 adımlık planı + hangi adımın bittiğini tutar. Ayrıntı mimari: `docs/MIMARI.md`.

## Mevcut yapı (ne zaten var)
- **İki çalışma yeri:** (1) **Termux** — `python -m agent.webterm`: beyin sayfası + terminal
  çekmecesi + `/health` (UI/etkileşim). (2) **GitHub Actions** — `otopilot.yml`, `live.yml`,
  `cron-tick.yml`: panodan (board/events.jsonl) görev alıp LLM'li canlı iş (sandbox dışı API).
- **Senkron:** `agent/livesync.py` görev çıktısını claude/continue'ya iter (hakem/sır hariç,
  kod için test kapısı). `agent/autopull.py` 30 sn'de bir claude/continue'yu çeker.
- **Pano = sunucu:** direktifler git'te (append-only); her ajan (Termux/Actions/Claude) aynı
  panodan claim/done/fail yapar. 45 dk'da claim düşer. `python -m agent.autopilot loop`.
- **Sır yönetimi:** token yalnız env (`GH_TOKEN`/`DEEPSEEK_TOKEN`) ya da `state/` (0600,
  gitignore); URL'ye/loga yazılmaz (`livesync._redact`).

## Plan (her adım ayrı commit + test; hakem dosyalarına dokunma)
1. **Servis olarak çalıştır** — [x] `/health` ucu (yetkisiz, sır yok: ok/busy/branch/head/uptime);
   `scripts/online.sh` (çökme → artan beklemeyle restart, `live/log.md` + `state/logs/online.log`,
   Termux `termux-wake-lock`); `scripts/losmanchos.service` (systemd, `Restart=always`,
   EnvironmentFile ile sır). Termux:Boot için: `online.sh`'i `~/.termux/boot/`'a sembolik bağla.
2. **Uzaktan erişim** — [ ] HTTPS + kimlik. Termux 127.0.0.1 dışarı kapalı → tünel
   (cloudflared/ngrok/tailscale) ya da VPS'te reverse proxy (caddy/nginx, TLS). Token yalnız
   secret/env. (webterm zaten çerez + X-K token + Host denetimli; `/health` public-readonly.)
3. **Görev kuyruğu + bütçe** — [~] panodan sürekli otopilot var; eklenecek: token günlük bütçesi
   (`tools/meter.py`), limite yaklaşınca TASARRUF modu (SYSTEM_LEAN, çıktı kırpma), retry+backoff,
   yedek sağlayıcı geçişi, idempotent + checkpoint'li görevler.
4. **Gözlem** — [~] `/health` + beyin sayfası var; eklenecek: public-readonly görünüm, hata
   webhook'u (çökme/kırmızı test → bildirim).

## Sağlık yoklama
`curl -s 127.0.0.1:8100/health` → `{"ok":true,"busy":false,"branch":"claude/continue","head":"...","uptime_s":N}`.
Supervisor/izleyici bununla "ayakta mı / meşgul mü" bakar; yetki gerekmez, sır dönmez.

## Durum
Adım 1 BİTTİ (health + supervisor + systemd). Sıradaki: adım 2 (tünel/HTTPS) ya da adım 3 (bütçe).

# Grok Remote Sandbox Info
Generated: 2026-12-03 21:56 +03 (UTC 18:56)

## Önemli Güvenlik
- Bu dosyada **hiçbir token, secret, API key veya oturum bilgisi yok**.
- Daha önce sohbette paylaşılan `ghp_...` token'ları **hemen revoke edin**.
- Token'ları asla bu dosyaya veya repo'ya yazmayın.

## Ortam Özeti
| Özellik | Değer |
|---------|-------|
| Platform | Linux x86_64 (Ubuntu 24.04.4 LTS Noble) |
| Hostname | hds-mu9es2945z1f (container) |
| User | root |
| Shell | /bin/bash |
| Working dir | /home/workdir/artifacts |
| Internet | Açık |
| CPU | 2 vCPU – Intel Xeon Platinum 8481C @ 2.70GHz |
| RAM | 1.2 GiB (swap yok) |
| Disk | 20G overlay, ~19G boş |
| Python | 3.12.3 |
| Git | 2.43.0 |
| Node | mevcut |

## Kurulu Önemli Paketler
- httpx 0.28.1
- rich 15.0.0
- requests 2.34.2
- pytest 9.0.3
- PyYAML 6.0.1
- numpy 2.4.4
- torch 2.12.0

## Grok Araçları (bu oturumda kullanabileceğim)
- bash (shell)
- read_file / write_file / edit_file
- web_search, open_page, browser_tab
- create_image / create_video (Grok Imagine)
- X (Twitter) arama ve thread araçları
- weather, sports
- GitHub connected tools (şu an push yetkisi yok – 403)
- pdf / docx / pptx / xlsx / ffmpeg skills
- memory-edit

## Neler Yapabilirim
- Repo dosyalarını okuyup düzenleyebilirim
- Hedefli pytest / Python script çalıştırabilirim
- Web istekleri, sayfa tarama
- Görüntü ve kısa video üretme
- Proje kurallarına (CLAUDE.md, HANDOFF, CODEMAP) uyabilirim

## Sınırlamalar
- Gerçek Termux / Android cihazı değil; termux-api, wake-lock, telefon sensörleri yok
- RAM 1.2G → ağır model / büyük test suite zorlanır
- Uzun süren işler timeout yiyebilir → Actions tercih edilmeli
- Force-push, main'e direkt push, yeni claude/* dalı açma yok (proje kuralı)
- Token / secret asla dosyaya veya log'a yazılmaz

## Bu Oturum Notları
- Sandbox her yeni konuşmada / bazı adımlarda sıfırlanabilir (önceki klonlar kaybolur)
- Kalıcı durum için GitHub (claude/continue) kullanılmalı
- Termux tarafında bu dosyayı okuyarak Grok'un ne yapabildiğini bil

## Termux'ta Okuma
```bash
cd ~/losmanchos
git pull
cat SANDBOX_GROK_INFO.md
```

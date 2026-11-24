---
name: termux-tema
description: Termux arka plan/yazı rengini kalıcı değiştir (tema)
tags: renk, tema, arka plan, background, color, termux ayar
---

# Termux Tema Değiştirme

Renkler `~/.termux/colors.properties` dosyasına yazılır, sonra `termux-reload-settings` ile uygulanır.

ADIMLAR:
1. `mkdir -p ~/.termux`
2. Dosyaya yaz (örnek koyu tema):
   ```
   background=#000000
   foreground=#00ff00
   cursor=#00ff00
   ```
3. `termux-reload-settings` çalıştır.

KURAL: ANSI escape (\033[...) veya `clear` ile geçici hile YAPMA — ayar kalıcı olmalı.

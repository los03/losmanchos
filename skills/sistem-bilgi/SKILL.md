---
name: sistem-bilgi
description: Cihaz/sistem bilgisi — disk, bellek, CPU, paketler
tags: sistem, bilgi, disk, bellek, ram, cpu, depolama, durum, cihaz
---
# Sistem Bilgisi (Termux)
- Disk: `df -h ~` (Termux için ev dizini)
- Bellek: `free -h` yoksa `cat /proc/meminfo | head`
- CPU/çekirdek: `nproc` ve `cat /proc/cpuinfo | grep -i hardware | head -1`
- Android sürüm: `getprop ro.build.version.release`
- Kurulu paketler: `pkg list-installed 2>/dev/null | wc -l`
- Pil: `termux-battery-status` (termux-api kuruluysa)
NOT: Termux'ta `/tmp` yazılamaz; geçici dosyayı çalışma dizinine koy.

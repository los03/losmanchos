---
name: paket-yonet
description: Termux paket kurulumu/güncelleme (pkg, pip)
tags: paket, kur, install, güncelle, pkg, pip, kütüphane, bağımlılık
---
# Paket Yönetimi (Termux)
- Güncelle: `pkg update -y && pkg upgrade -y`
- Kur: `pkg install -y PAKET` (sistem araçları: python, nmap, git, tor...)
- Python kütüphanesi: `pip install PAKET`
- Kurulu mu kontrol: `command -v ARAC` veya `pip show PAKET`
- Eksik araç hatası alırsan: önce `pkg install`, python modülü ise `pip install`, sonra komutu TEKRAR dene.
KURAL: Kurulum ağ ister; koparsa bekle/yeniden dene. Büyük kurulumda kullanıcıya bilgi ver.

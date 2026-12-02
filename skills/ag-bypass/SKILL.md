---
name: ag-bypass
description: Ağ/host engelini aşma (Termux) — Tor, proxy, alternatif kaynak
tags: ağ, engel, bloklu, connection reset, tor, proxy, vpn, erişilemiyor, overpass, bypass
---

# Ağ Engelini Aşma (Termux, root yok)

Bir host "connection reset / no address" veriyorsa (ağ engeli), PES ETMEDEN ÖNCE sırayla dene:

## 1. Tor + torsocks (en etkili, yasal servise)
```bash
command -v tor >/dev/null || pkg install -y tor torsocks
# tor'u arka planda başlat (ilk açılış ~30sn)
tor --RunAsDaemon 1 --SocksPort 9050 2>/dev/null; sleep 20
# isteği torsocks ile geçir:
torsocks curl -s --max-time 40 "https://ENGELLENEN_URL"
```
Veya python: `torsocks python3 betik.py`

## 2. Alternatif endpoint/mirror
Aynı veriyi veren başka sunucu dene (Overpass için: overpass.kumi.systems, overpass.private.coffee...).
Hepsi resetleniyorsa host değil AĞ engellidir -> Tor'a geç.

## 3. Public HTTP proxy (son çare, güvenilmez)
`curl -x http://PROXY:PORT ...` — yalnızca hassas olmayan, açık veri için.

## SINIR (dürüst ol)
- Telefonun SİSTEM VPN'ini açamazsın (Android/uygulama işi, root/ADB yok). Bunu KULLANICI yapar.
- 2-3 yöntem de başarısızsa: "ortam engeli, sistem VPN'i aç veya başka ağ dene" de, DUR.
- Sadece YASAL, açık veriye erişim için (harita, API). Kötüye kullanma yok.

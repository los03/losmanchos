---
name: web-vuln
description: Web zafiyet testi ipuçları — SQLi, XSS, header, dizin
tags: web, zafiyet, sqli, xss, header, güvenlik, bug bounty, test, dizin, lfi
---
# Web Zafiyet Testi (yalnızca YETKİLİ hedefler)
Hedef: yetkili test sitesi (testphp.vulnweb.com) ya da kapsamdaki program. İzinsiz tarama YASAK.
- SQLi sinyali: parametreye `'` ekle, yanıtta "SQL syntax/mysql_fetch/ORA-" ara.
- XSS sinyali: `<script>alert(1)</script>` veya `"><img src=x onerror=1>` yansıyor mu bak.
- Güvenlik başlıkları: `curl -sI URL` → CSP, X-Frame-Options, HSTS var mı.
- Dizin keşfi: yaygın yollar (/admin,/.git/,/backup,/robots.txt) — 200/403 kodlarına bak.
- Her istekte: `-A "Mozilla/5.0"` ve `--max-time 20`. Ağ koparsa ag-bypass skill'ine bak.
KURAL: Bulguyu kanıtla (gerçek hata mesajı/yansıma). Sadece "200 OK" kanıt DEĞİL.

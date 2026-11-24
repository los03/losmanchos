---
name: recon-pasif
description: Pasif keşif — subdomain, arşiv URL, sertifika (hedefe dokunmadan)
tags: recon, kesif, subdomain, wayback, crt.sh, pasif, bug bounty, osint
---

# Pasif Recon

Hedefe DOKUNMADAN bilgi topla (yasal, iz bırakmaz):
- crt.sh: `https://crt.sh/?q=%25.HEDEF&output=json` -> sertifikalardan subdomain
- wayback: `http://web.archive.org/cdx/search/cdx?url=*.HEDEF/*&output=json&fl=original&collapse=urlkey` -> arşiv URL
KURAL: Ağ koparsa 2 denemeden sonra dur, "ortam engeli" de. Her istekte User-Agent ver, timeout koy.

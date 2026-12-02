#!/usr/bin/env bash
# apk_gonder.sh /yol/uygulama.apk  -> inbox/'a kopyala, git'e yükle (CI analiz edip reports/'a yazar)
# Token yalnız GH_TOKEN ortam değişkeninden (gitlive.sh). Sonuç: git pull sonra reports/<ad>.json
set -u
cd "$(dirname "$0")/.." || exit 1
F="${1:?apk yolu gerekli}"
case "$F" in *.apk) ;; *) echo "yalnız .apk"; exit 1;; esac
[ -f "$F" ] || { echo "dosya yok: $F"; exit 1; }
[ "$(stat -c %s "$F")" -lt 95000000 ] || { echo "95 MB üstü: GitHub reddeder"; exit 1; }
mkdir -p inbox && cp -f "$F" inbox/ && exec bash scripts/gitlive.sh "apk: $(basename "$F")" "inbox/$(basename "$F")"

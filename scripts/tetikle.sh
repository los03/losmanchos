#!/usr/bin/env bash
# tetikle.sh ["[kaggle]"]  -> live.yml CI'ı tetikler (pytest+offline+canlı LLM+Kaggle ping).
# "[kaggle]" argümanıyla çağrılırsa APK analizi adımı da çalışır (yavaş, ~5-20 dk).
# Sonuç: commit yorumunda özet + reports/kaggle-apk-last.log (git pull ile görülür).
set -u
cd "$(dirname "$0")/.." || exit 1
ETIKET="${1:-}"
date +%s > .github/live-trigger
bash scripts/gitlive.sh "ci(live) ${ETIKET}: tetikle" .github/live-trigger

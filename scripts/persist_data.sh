#!/usr/bin/env bash
# state/ gitignore'lu ve CI'da kalıcı değil. Öğrenme verisini (trace + selftrain durumu) izlenen lineage/ altına
# taşıyıp geri yükler; böylece GitHub'da çalışan ajanın verisi koşular arasında BİRİKİR (agent-work dalında).
#   persist_data.sh restore   lineage/ -> state/   (koşu başında)
#   persist_data.sh save      state/ -> lineage/   (koşu sonunda; gizli anahtar sızıntısı varsa o dosya ATLANIR)
set -u
PAIRS="traces.jsonl:lineage/traces.jsonl selftrain/state.json:lineage/selftrain_state.json strategies.json:lineage/strategies.json cron_jobs.json:lineage/cron_jobs.json cron_results.jsonl:lineage/cron_results.jsonl"
HERE="$(cd "$(dirname "$0")" && pwd)"
MAX_BYTES=$((50 * 1024 * 1024))     # git dosya sınırı 100 MB; güvenli pay
SECRET_RX='ghp_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|KGAT_[A-Za-z0-9]{10}|-----BEGIN [A-Z ]*PRIVATE KEY'

case "${1:-}" in
  restore)
    for p in $PAIRS; do
      s="state/${p%%:*}"; d="${p##*:}"
      if [ -f "$d" ]; then mkdir -p "$(dirname "$s")"; cp "$d" "$s"; echo "geri yuklendi: $d ($(wc -l < "$d") satir)"; fi
    done
    python3 "$HERE/persist_learning.py" restore 2>&1 | tail -2 ;;
  save)
    # önce öğrenme durumunu (skill/gözlem) kaydet + traces'i sıkıştır, SONRA düz dosyaları lineage'a kopyala
    python3 "$HERE/persist_learning.py" save 2>&1 | tail -3
    for p in $PAIRS; do
      s="state/${p%%:*}"; d="${p##*:}"
      [ -f "$s" ] || continue
      if [ "$(wc -c < "$s")" -gt "$MAX_BYTES" ]; then echo "ATLANDI (cok buyuk): $s"; continue; fi
      if grep -qE "$SECRET_RX" "$s" || { [ -n "${DEEPSEEK_TOKEN:-}" ] && grep -qF "$DEEPSEEK_TOKEN" "$s"; }; then
        echo "ATLANDI (gizli anahtar kalibi): $s"; continue
      fi
      mkdir -p "$(dirname "$d")"; cp "$s" "$d"; echo "kaydedildi: $d"
    done ;;
  *) echo "kullanim: $0 restore|save"; exit 2 ;;
esac

#!/usr/bin/env bash
# online.sh — webterm'i (beyin + terminal + /health) 7/24 ayakta tutar.
# Çökerse artan beklemeyle yeniden başlatır, her olayı live/log.md + state/logs/online.log'a yazar.
# Termux (termux-wake-lock) ve düz Linux/VPS'te çalışır. Token: GH_TOKEN env ya da state/gh_token.
# Kullanım: scripts/online.sh [port]   ·   durdurma: Ctrl+C / SIGTERM
set -u
# Repo köküne geç: git toplevel ZATEN kök (sonuna /.. EKLEME); yoksa scripts/ -> .. yedek.
ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
[ -n "$ROOT" ] || ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || { echo "kök bulunamadı"; exit 1; }
PORT="${1:-${LOS_PORT:-8100}}"
LOG="state/logs/online.log"
MAXLOG=$((1024*1024))          # 1 MB sonra döndür
MAXFAIL="${LOS_MAXFAIL:-5}"    # üst üste bu kadar hızlı çökme -> dur (pil/port döngüsü)
mkdir -p state/logs live

log() {                        # tek satır, hem konsol hem dosya
  printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" | tee -a "$LOG"
  # dosya büyüdüyse döndür
  if [ -f "$LOG" ] && [ "$(wc -c <"$LOG" 2>/dev/null || echo 0)" -gt "$MAXLOG" ]; then
    mv "$LOG" "$LOG.1" 2>/dev/null || true
  fi
}

note_live() {                  # live/log.md'ye redakte tek satır (başka oturum 'ne oldu' görür)
  printf -- '- %s supervisor: %s\n' "$(date -u +%FT%TZ)" "$*" >>live/log.md 2>/dev/null || true
}

command -v termux-wake-lock >/dev/null 2>&1 && { termux-wake-lock 2>/dev/null || true; log "termux-wake-lock alındı"; }

RUNNING=1
trap 'RUNNING=0; log "durduruluyor (sinyal)"; kill "${CHILD:-0}" 2>/dev/null; termux-wake-unlock 2>/dev/null || true; exit 0' INT TERM

backoff=1
fails=0
log "başlıyor · port=$PORT · kök=$ROOT"
note_live "online başladı (port $PORT)"
while [ "$RUNNING" = 1 ]; do
  start=$(date +%s)
  python -m agent.webterm "$PORT" >>"$LOG" 2>&1 &
  CHILD=$!
  log "webterm pid=$CHILD"
  wait "$CHILD"; code=$?
  [ "$RUNNING" = 1 ] || break
  run=$(( $(date +%s) - start ))
  log "webterm çıktı (kod=$code, $run sn çalıştı)"
  note_live "webterm yeniden başlıyor (kod=$code)"
  # 60 sn'den uzun çalıştıysa sağlıklı sayılır: beklemeyi + hata sayacını sıfırla
  if [ "$run" -ge 60 ]; then backoff=1; fails=0; else backoff=$(( backoff<30 ? backoff*2 : 30 )); fails=$((fails+1)); fi
  # Üst üste hızlı çökme = kalıcı hata (port dolu / import hatası) -> döngüyü kır, pili yakma
  if [ "$fails" -ge "$MAXFAIL" ]; then
    log "üst üste $fails hızlı çökme — duruyor (port dolu mu? import hatası mı? $LOG'a bak)"
    note_live "supervisor durdu: $fails hızlı çökme"
    termux-wake-unlock 2>/dev/null || true
    exit 1
  fi
  log "yeniden başlatmadan önce ${backoff}sn bekleniyor"
  sleep "$backoff"
done

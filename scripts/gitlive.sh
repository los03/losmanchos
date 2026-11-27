#!/usr/bin/env bash
# gitlive.sh "mesaj" [dosya...]  -> add, commit, pull --rebase, push (varsayılan main, GITLIVE_BRANCH ile değişir). Force YOK.
# Token yalnız GH_TOKEN ortam değişkeninden gelir (remote URL'ye/loga yazılmaz).
set -u
BR="${GITLIVE_BRANCH:-main}"
cd "$(git rev-parse --show-toplevel)" || exit 1
[ "$(git rev-parse --abbrev-ref HEAD)" = "$BR" ] || { echo "dal $BR değil"; exit 1; }
MSG="${1:?mesaj gerekli}"; shift
if [ $# -gt 0 ]; then git add -- "$@"; else git add -A; fi
git diff --cached --quiet && { echo "değişiklik yok"; exit 0; }
git diff --cached --name-only | grep -qE '(^|/)state/token$' && { echo "token commit'lenemez"; exit 1; }
git commit -qm "$MSG" || exit 1
# Kapı: kod değişikliği varsa testler yeşilse push; kırmızıysa push YOK, değişiklik çalışma ağacında kalır.
# Atla: LOS_GATE=0 · yalnız inbox/ veya live-trigger değişince ve tests/ yoksa kapı çalışmaz.
if [ "${LOS_GATE:-1}" != "0" ] && [ -d tests ] \
   && git diff --name-only HEAD~1 HEAD | grep -qvE '^(inbox/|\.github/live-trigger$)'; then
  # Termux'ta /tmp yazılamaz: yönlendirme hatası testleri "kırmızı" gösteriyordu. mktemp $TMPDIR'i kullanır.
  GATE_LOG="$(mktemp 2>/dev/null || echo "${HOME:-.}/.gitlive_gate.log")"
  if ! timeout 300 python -m pytest -q -x -p no:debugging >"$GATE_LOG" 2>&1; then
    tail -15 "$GATE_LOG"
    git reset -q --soft HEAD~1
    echo "KAPI KIRMIZI: push yok (değişiklik duruyor)"; exit 4
  fi
fi
REMOTE="${GITLIVE_REMOTE:-origin}"
AUTH=()
[ -n "${GH_TOKEN:-}" ] && AUTH=(-c "http.extraHeader=Authorization: Basic $(printf 'los03:%s' "$GH_TOKEN" | base64 -w0)")
for i in 1 2 3 4 5 6; do
  git "${AUTH[@]}" pull -q --rebase --autostash "$REMOTE" "$BR" \
    || { echo "ÇAKIŞMA: elle çöz"; git rebase --abort 2>/dev/null; exit 2; }
  git "${AUTH[@]}" push -q "$REMOTE" "$BR" 2>/dev/null && { echo "canlı: $(git rev-parse --short HEAD)"; exit 0; }
  sleep $((RANDOM % 3 + 1))
done
echo "push başarısız"; exit 3

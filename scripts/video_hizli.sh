#!/data/data/com.termux/files/usr/bin/bash
# PARALEL video uretimi (short-batch.yml): senaryolar gruplanir, hepsi ayni anda render edilir, sonunda hepsi iner.
#   bash scripts/video_hizli.sh seri5            # bir serinin uretilmemis videolari
#   bash scripts/video_hizli.sh hepsi            # tum serilerin kalanlari
#   bash scripts/video_hizli.sh ad1,ad2,ad3      # belirli senaryolar
#   Secenekler (env): SN=56 HIZ=0.6 GRUP=3 LOS_FORCE=1 (uretilmisleri de yap)
# Token: $GH_TOKEN, yoksa state/gh_token, yoksa sorar (ekranda gorunmez). Izin: repo + workflow.
set -u
cd "$(dirname "$0")/.." || exit 1
R=${LOS_REPO:-los03/losmanchos}; A=https://api.github.com/repos/$R
command -v jq >/dev/null || pkg install -y jq curl 2>/dev/null
[ -z "${GH_TOKEN:-}" ] && [ -f state/gh_token ] && GH_TOKEN=$(cat state/gh_token)
[ -z "${GH_TOKEN:-}" ] && { read -rs -p "GitHub token: " GH_TOKEN; echo; }
H="Authorization: Bearer $GH_TOKEN"
BASE=~/storage/downloads; [ -d "$BASE" ] || { termux-setup-storage; sleep 3; [ -d "$BASE" ] || BASE=~; }
OUTD=$BASE/video; mkdir -p "$OUTD"
SN=${SN:-56}; HIZ=${HIZ:-0.6}; GRUP=${GRUP:-3}
ARG=${1:-}; [ -z "$ARG" ] && { echo "Kullanim: bash scripts/video_hizli.sh <seriN|hepsi|ad1,ad2>"; exit 0; }

case "$ARG" in
  hepsi) LIST=$(python -m tools.beyin_demo --list | tr '\n' ' ');;   # --list tum senaryo adlari
  seri|seri[0-9]*) LIST=$(python -m tools.beyin_demo --list "$ARG" | tr '\n' ' ');;
  *) LIST=$(echo "$ARG" | tr ',' ' ');;
esac
TODO=""
for s in $LIST; do
  if [ "${LOS_FORCE:-0}" != 1 ] && ls "$OUTD"/short-"$s"-[0-9][0-9][0-9][0-9][0-9][0-9].mp4 >/dev/null 2>&1; then continue; fi
  TODO="$TODO,$s"
done
TODO=${TODO#,}
[ -z "$TODO" ] && { echo "Hepsi zaten uretilmis (zorla: LOS_FORCE=1)."; exit 0; }
echo "Uretilecek: $(echo "$TODO" | tr ',' '\n' | wc -l) video, grup=$GRUP"

T0=$(date -u +%Y-%m-%dT%H:%M:%SZ)
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST -H "$H" "$A/actions/workflows/short-batch.yml/dispatches" \
  -d "$(jq -n --arg l "$TODO" --arg s "$SN" --arg h "$HIZ" --arg g "$GRUP" '{ref:"claude/continue",inputs:{senaryolar:$l,seconds:$s,hiz:$h,grup:$g}}')")
echo "tetik: $code"; [ "$code" = 204 ] || { echo "Tetiklenemedi (token izni: repo+workflow, dal: claude/continue)"; exit 1; }

ID=0
for _ in $(seq 1 30); do
  ID=$(curl -s -H "$H" "$A/actions/workflows/short-batch.yml/runs?event=workflow_dispatch&per_page=5" \
    | jq -r --arg t "$T0" '[.workflow_runs[]|select(.created_at>=$t)]|sort_by(.created_at)|last|.id // 0')
  [ "$ID" != 0 ] && break; sleep 3
done
[ "$ID" = 0 ] && { echo "Kosu baslamadi."; exit 1; }
echo "kosu $ID  https://github.com/$R/actions/runs/$ID"

S0=$(date +%s)
while :; do
  J=$(curl -s -H "$H" "$A/actions/runs/$ID/jobs?per_page=100")
  TOT=$(echo "$J" | jq '[.jobs[]|select(.name|startswith("render"))]|length')
  DON=$(echo "$J" | jq '[.jobs[]|select((.name|startswith("render")) and .status=="completed")]|length')
  RUN=$(echo "$J" | jq '[.jobs[]|select((.name|startswith("render")) and .status=="in_progress")]|length')
  ST=$(curl -s -H "$H" "$A/actions/runs/$ID" | jq -r '.status')
  printf "\r\033[K%ds  job: %s/%s bitti, %s calisiyor" $(( $(date +%s)-S0 )) "${DON:-0}" "${TOT:-?}" "${RUN:-0}"
  [ "$ST" = completed ] && { echo; break; }; sleep 15
done

TMP=$(mktemp -d); n=0
for row in $(curl -s -H "$H" "$A/actions/runs/$ID/artifacts?per_page=100" | jq -r '.artifacts[]|"\(.name)|\(.archive_download_url)"'); do
  nm=${row%%|*}; url=${row#*|}
  curl -fL -s -H "$H" -o "$TMP/$nm.zip" "$url" || { echo "indirilemedi: $nm"; continue; }
  mkdir -p "$TMP/$nm" && python3 -m zipfile -e "$TMP/$nm.zip" "$TMP/$nm"
  for f in "$TMP/$nm"/short-*.mp4; do
    [ -s "$f" ] || continue
    b=$(basename "$f" .mp4); T=$(date +%H%M%S); sleep 1
    mv "$f" "$OUTD/$b-$T.mp4"; [ -f "$TMP/$nm/$b.txt" ] && mv "$TMP/$nm/$b.txt" "$OUTD/$b-$T.txt"; kp="$TMP/$nm/kapak-${b#short-}.png"; [ -f "$kp" ] && mv "$kp" "$OUTD/$b-$T-kapak.png"
    echo "Indi: $OUTD/$b-$T.mp4"; n=$((n+1))
    if [ "${LOS_YT:-1}" = 1 ] && [ -f state/yt_token.json ] && [ -f "$OUTD/$b-$T.txt" ]; then
      python -m tools.youtube_upload upload "$OUTD/$b-$T.mp4" "$OUTD/$b-$T.txt"
    fi
  done
done
rm -rf "$TMP"
echo "Bitti: $n video indi. Eksik varsa ayni komutu tekrar calistir (uretilmisler atlanir)."

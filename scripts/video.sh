#!/data/data/com.termux/files/usr/bin/bash
# YouTube/Shorts videosu üret: Actions'ta render edilir, telefona iner.
#   bash scripts/video.sh liste
#   bash scripts/video.sh <senaryo> [saniye=175] [hiz=0.6] ["özel görev mesajı"] ["üst başlık"]
#   bash scripts/video.sh seri [saniye] [hiz]         # 10 videoluk YouTube serisi (baslik .txt ile)
#   bash scripts/video.sh seri2 [saniye] [hiz]        # 10 yeni video (tablo/grafik/harita/kod sonuclu)
#   bash scripts/video.sh seri3 [saniye] [hiz]        # 20 yeni video, dikkat ceken kancalar once
#   bash scripts/video.sh seri4 [saniye] [hiz]        # 19 video: oyun yapimi, kisa film, AI resmi nasil cizer, LLM nasil calisir
#   bash scripts/video.sh seri5 [saniye] [hiz]        # 20 video: is/kod/gunluk hayat (mail, SQL, git, regex, WiFi...)
#   (HIZLI/PARALEL: bash scripts/video_hizli.sh seri5  -> tum videolar ayni anda, ~15 dk)
#   bash scripts/video.sh hepsi [saniye] [hiz]        # tüm senaryolar sırayla
#   bash scripts/video.sh kalan                       # hangileri uretildi / ne kaldi
#   Daha once uretilmis senaryolar atlanir (Download/video/); zorla: LOS_FORCE=1 bash scripts/video.sh ...
# Token: $GH_TOKEN, yoksa state/gh_token, yoksa sorar (ekranda görünmez).
set -u
cd "$(dirname "$0")/.." || exit 1
R=${LOS_REPO:-los03/losmanchos}; A=https://api.github.com/repos/$R
command -v jq >/dev/null || pkg install -y jq curl 2>/dev/null
[ "${1:-}" = liste ] || [ -z "${1:-}" ] && { echo "Senaryolar:"; python -m tools.beyin_demo --list | sed 's/^/  /'; echo; echo "Kullanim: bash scripts/video.sh <senaryo|hepsi> [saniye] [hiz] [\"gorev\"]"; exit 0; }
if [ "${1:-}" = kalan ]; then   # hangi videolar uretildi / ne kaldi (token gerekmez)
  B=~/storage/downloads; [ -d "$B" ] || B=~; D=$B/video; n=0; t=0
  for s in $(python -m tools.beyin_demo --list seri) $(python -m tools.beyin_demo --list seri2) $(python -m tools.beyin_demo --list seri3) $(python -m tools.beyin_demo --list seri4) $(python -m tools.beyin_demo --list seri5); do
    t=$((t+1))
    if ls "$D"/short-"$s"-[0-9][0-9][0-9][0-9][0-9][0-9].mp4 >/dev/null 2>&1; then echo "  [x] $s"; n=$((n+1)); else echo "  [ ] $s"; fi
  done
  echo "Uretilen: $n / $t   (kalan: $((t-n)))"; exit 0
fi
[ -z "${GH_TOKEN:-}" ] && [ -f state/gh_token ] && GH_TOKEN=$(cat state/gh_token)
[ -z "${GH_TOKEN:-}" ] && { read -rs -p "GitHub token: " GH_TOKEN; echo; }
H="Authorization: Bearer $GH_TOKEN"
BASE=~/storage/downloads; [ -d "$BASE" ] || { termux-setup-storage; sleep 3; [ -d "$BASE" ] || BASE=~; }
OUTD=$BASE/video; mkdir -p "$OUTD"   # tum mp4 + baslik .txt dosyalari Download/video/ icine
SEC=${2:-175}; HIZ=${3:-0.3}; GOREV=${4:-}; BASLIK=${5:-}

uret_r() { uret "$1" || { echo "[$1] yeniden deneniyor"; LOS_FORCE=1 uret "$1"; }; }   # 1 kez tekrar dene
uret() {   # $1 = senaryo adi
  local S=$1 PREV ID ST TOT DON CUR P F B E J T0 NAME
  if [ "${LOS_FORCE:-0}" != 1 ] && ls "$OUTD"/short-"$S"-[0-9][0-9][0-9][0-9][0-9][0-9].mp4 >/dev/null 2>&1; then
    echo "[$S] zaten uretilmis, atlandi (zorla yeniden: LOS_FORCE=1)"; return 0
  fi
  PREV=$(curl -s -H "$H" "$A/actions/workflows/short.yml/runs?event=workflow_dispatch&per_page=1" | jq -r '.workflow_runs[0].id // 0')
  curl -s -o /dev/null -w "tetik: %{http_code}\n" -X POST -H "$H" $A/actions/workflows/short.yml/dispatches \
    -d "$(jq -n --arg s "$S" --arg sec "$SEC" --arg h "$HIZ" --arg g "$GOREV" --arg b "$BASLIK" '{ref:"claude/continue",inputs:{seconds:$sec,senaryo:$s,hiz:$h,gorev:$g,baslik:$b}}')"
  for _ in $(seq 1 20); do
    ID=$(curl -s -H "$H" "$A/actions/workflows/short.yml/runs?event=workflow_dispatch&per_page=1" | jq -r '.workflow_runs[0].id // 0')
    [ "$ID" != "$PREV" ] && [ "$ID" != 0 ] && break; sleep 3
  done
  [ "$ID" = "$PREV" ] && { echo "Kosu baslamadi (token izni: repo+workflow)"; return 1; }
  echo "[$S] kosu $ID"; T0=$(date +%s)
  while :; do
    J=$(curl -s -H "$H" $A/actions/runs/$ID/jobs)
    TOT=$(echo "$J" | jq '[.jobs[0].steps[]?]|length'); DON=$(echo "$J" | jq '[.jobs[0].steps[]?|select(.status=="completed")]|length')
    CUR=$(echo "$J" | jq -r '[.jobs[0].steps[]?|select(.status=="in_progress")][0].name // "bekleniyor"')
    ST=$(curl -s -H "$H" $A/actions/runs/$ID | jq -r '.status+" "+(.conclusion//"")')
    P=0; [ "${TOT:-0}" -gt 0 ] && P=$((DON*100/TOT)); F=$((P*30/100))
    B=$(printf '#%.0s' $(seq 1 $F) 2>/dev/null); E=$(printf '.%.0s' $(seq 1 $((30-F))) 2>/dev/null)
    printf "\r\033[K[%s%s] %3d%%  %ds  %s" "$B" "$E" "$P" $(( $(date +%s)-T0 )) "$CUR"
    case "$ST" in completed*) echo; break;; esac; sleep 10
  done
  case "$ST" in *success) ;; *) echo "Basarisiz: https://github.com/$R/actions/runs/$ID"; return 1;; esac
  NAME=short-$S
  local F="$OUTD/$NAME-$(date +%H%M%S)"
  local SHA OK=0 i
  SHA=$(curl -s -H "$H" "$A/commits/short-out" | jq -r '.sha // empty')   # sha ile indir: raw onbellegine takilma
  for i in 1 2 3 4; do
    curl -fL -s -H "$H" -o "$F.mp4" "https://raw.githubusercontent.com/$R/${SHA:-short-out}/$NAME.mp4" \
      && [ "$(stat -c%s "$F.mp4" 2>/dev/null || echo 0)" -gt 100000 ] && { OK=1; break; }
    sleep 15
  done
  [ $OK = 1 ] && echo "Indi: $F.mp4" || { rm -f "$F.mp4"; echo "Indirilemedi: $S"; return 1; }
  if [ -d ~/storage/movies ]; then   # galeri/YouTube gorsun: Movies'e kopyala + medya taramasi (elle islem gerekmez)
    cp "$F.mp4" ~/storage/movies/ 2>/dev/null && { termux-media-scan ~/storage/movies/"$(basename "$F.mp4")" >/dev/null 2>&1; echo "Galeri: Movies/$(basename "$F.mp4")"; }
  fi
  curl -fL -s -H "$H" -o "$F-kapak.png" "https://raw.githubusercontent.com/$R/${SHA:-short-out}/kapak-$S.png" && echo "Kapak: $F-kapak.png" || rm -f "$F-kapak.png"
  python -m tools.beyin_demo --info "$S" > "$F.txt" 2>/dev/null && echo "Yukleme paketi (baslik/aciklama/hashtag/etiket): $F.txt"
  echo "Elle yukle: python -m tools.yt_paket kopyala $F.mp4"
}

if [ "$1" = seri5 ]; then
  for s in $(python -m tools.beyin_demo --list seri5); do uret_r "$s"; done   # 20 video: is/kod/gunluk hayat
  exit 0
fi
if [ "$1" = seri4 ]; then
  for s in $(python -m tools.beyin_demo --list seri4); do uret_r "$s"; done   # 19 video: oyun, kisa film, AI resim, LLM nasil calisir
  exit 0
fi
if [ "$1" = seri3 ]; then
  for s in $(python -m tools.beyin_demo --list seri3); do uret_r "$s"; done   # 20 dikkat cekici video (oncelik sirasiyla)
  exit 0
fi
if [ "$1" = seri2 ]; then
  for s in $(python -m tools.beyin_demo --list seri2); do uret_r "$s"; done   # 10 yeni video (seri 2)
  exit 0
fi
if [ "$1" = seri ]; then
  for s in $(python -m tools.beyin_demo --list seri); do uret_r "$s"; done   # 10 videoluk seri, sirayla
elif [ "$1" = hepsi ]; then
  for s in $(python -m tools.beyin_demo --list); do uret_r "$s"; done   # sirayla: ayni anda tek kosu (concurrency)
else
  uret_r "$1"
fi

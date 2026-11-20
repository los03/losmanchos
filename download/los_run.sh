#!/data/data/com.termux/files/usr/bin/bash
set -e

WORK_DIR="/sdcard/Download/los"
mkdir -p "$WORK_DIR"

SESSION_FILE="$WORK_DIR/session_id.txt"
CONTEXT_SENT="$WORK_DIR/.context_sent_to"
LOG_FILE="$WORK_DIR/agent.log"
USAGE_FILE="$WORK_DIR/.usage_count"
MEMORY_FILE="$WORK_DIR/memory.json"

R=$'\033[0m'; B=$'\033[1m'; D=$'\033[2m'
P=$'\033[38;5;141m'; S=$'\033[38;5;45m'; T=$'\033[38;5;214m'
O=$'\033[38;5;46m'; E=$'\033[38;5;196m'; I=$'\033[38;5;39m'
Gy=$'\033[38;5;240m'; W=$'\033[38;5;255m'; Wa=$'\033[38;5;226m'

AI="🤖"; CMD="⚡"; OUT="📤"; OK="✅"; ERR="❌"
WAIT="⏳"; STEP="▸"; USER="👤"; LOGO="🧠"
FIRE="🔥"; STAR="✨"; BULB="💡"; FILE="📄"
FOLDER="📁"; CLOCK="🕐"; TOKEN="🎫"

SESSION_ID=""
[ -f "$SESSION_FILE" ] && SESSION_ID=$(cat "$SESSION_FILE")

TOTAL_USAGE=0
[ -f "$USAGE_FILE" ] && TOTAL_USAGE=$(cat "$USAGE_FILE")
[ -z "$TOTAL_USAGE" ] && TOTAL_USAGE=0

[ -f "$MEMORY_FILE" ] || echo '{"facts":[]}' > "$MEMORY_FILE"

DEVICE_ID="ryy6lteOc1quGpmhyQbfzGkgUuhzMUowOVOhVG3mWkU="
RANGERS_ID="7706178786617754373"

COMMON=(
  -H "User-Agent: DeepSeek/2.7.1 Android/37"
  -H "Accept: application/json"
  -H "x-client-platform: android"
  -H "x-client-version: 2.7.1"
  -H "x-client-locale: tr"
  -H "x-client-bundle-id: com.deepseek.chat"
  -H "x-client-timezone-offset: 10800"
  -H "x-device-model: SM-S931B"
  -H "x-rangers-id: $RANGERS_ID"
  -H "x-device-id: $DEVICE_ID"
)

build_system_prompt() {
  local memory=$(cat "$MEMORY_FILE" 2>/dev/null | head -c 1000)
  cat <<SYS
SEN BİR TERMUX AI AGENTSIN. Bu senin KİMLİĞİN.

## ORTAM
- Android + Termux (root YOK)
- Dizin: $WORK_DIR
- Araçlar: java, apktool, apksigner, zipalign, aapt2, python3, curl, APKEditor.jar

## YETENEKLERİN
- Bash komutu YAZ ve ÇALIŞTIR
- Dosya oluştur/sil/düzenle
- Python, Java çalıştır
- APK modding
- Araç kur (pkg/pip/npm)
- İnternet (curl/wget)

## CEVAP FORMATI
- Görev: SADECE bash komutu
- Sohbet: Normal Türkçe (önek YOK)
- Bitti: SADECE "DONE"

## ÖNEMLİ
Sen GERÇEK agentsin. "Ben AI asistanıyım, erişemem" DEME.

BELLEK: $memory
SYS
}

get_token() {
  [ -f "/sdcard/Download/deepseek_token.txt" ] && \
    cat /sdcard/Download/deepseek_token.txt | tr -d '\n '
}

is_dangerous() {
  local c="$1"
  echo "$c" | grep -qE '^\s*(rm\s+(-[rf]+\s+)?/|dd\s+if=|mkfs|:\(\)\{)' && return 0
  echo "$c" | grep -qE '\brm\s+-[rf]+\s+(/|\*)' && return 0
  return 1
}

confirm_dangerous() {
  local c="$1"
  printf "\n${Wa}${B}⚠  TEHLİKELİ${R}\n"
  printf "${Gy}─────────────────────${R}\n"
  printf "${Wa}%s${R}\n" "$(echo "$c" | sed 's/^/  /')"
  printf "${Gy}─────────────────────${R}\n"
  printf "  ${O}[e]${R} Evet  ${E}[h]${R} Hayır: "
  IFS= read -r a
  [[ "$a" =~ ^[eEyY] ]] && return 0
  return 1
}

spinner() {
  local pid=$1 msg="${2:-İşleniyor}"
  local spin='⣾⣽⣻⢿⡿⣟⣯⣷' i=0
  printf "\033[?25l"
  while kill -0 $pid 2>/dev/null; do
    i=$(( (i+1) % 8 ))
    printf "\r   ${P}%s${R} ${D}%s...${R}" "${spin:$i:1}" "$msg"
    sleep 0.1
  done
  printf "\r%70s\r" ""
  printf "\033[?25h"
}

show_banner() {
  clear
  printf "\n"
  printf "${P}${B}   ╭─────────────────────────────────────────────────╮${R}\n"
  printf "${P}${B}   │${R}   ${LOGO}  ${W}${B}DeepSeek AI Agent${R}                             ${P}${B}│${R}\n"
  printf "${P}${B}   │${R}   ${D}${Gy}Termux · Akıllı · Otonom${R}                       ${P}${B}│${R}\n"
  printf "${P}${B}   ╰─────────────────────────────────────────────────╯${R}\n"
  printf "\n"
}

show_status() {
  local tok=$(get_token)
  local mark
  [ -n "$tok" ] && mark="${O}${OK}${R}" || mark="${E}${ERR}${R}"
  local ses="${SESSION_ID:0:8}"; [ -z "$ses" ] && ses="—"
  local files=$(ls -1 "$WORK_DIR" 2>/dev/null | grep -v "^\." | wc -l)
  local time=$(date '+%H:%M')
  local usage="$TOTAL_USAGE"
  [ "$TOTAL_USAGE" -gt 1000 ] && usage="$((TOTAL_USAGE / 1000)).$(((TOTAL_USAGE % 1000) / 100))K"
  
  printf "   ${Gy}┌─────────────────────────────────────────────────┐${R}\n"
  printf "   ${Gy}│${R} %b ${W}Token${R}  ${Gy}│${R} ${S}${LOGO}${R} ${W}%s${R}  ${Gy}│${R} ${I}${FILE}${R} ${W}%d${R}  ${Gy}│${R} ${T}${TOKEN}${R} ${W}%s${R}  ${Gy}│${R} ${T}${CLOCK}${R} ${W}%s${R} ${Gy}│${R}\n" \
    "$mark" "$ses" "$files" "$usage" "$time"
  printf "   ${Gy}└─────────────────────────────────────────────────┘${R}\n"
}

show_menu() {
  printf "\n"
  printf "   ${T}${B}${STAR} Komutlar${R}  ${S}/exit${R} ${S}/new${R} ${S}/status${R} ${S}/files${R} ${S}/log${R} ${S}/tokens${R} ${S}/memory${R} ${S}/clear${R} ${S}/help${R}\n"
  printf "   ${D}${BULB} Bir şey yaz → AI anlar, yapar${R}\n\n"
}

ask_ai() {
  local PROMPT="$1"
  local TOKEN=$(get_token)
  [ -z "$TOKEN" ] && { printf "${E}${ERR} Token yok${R}\n" >&2; return 1; }
  
  if [ -z "$SESSION_ID" ]; then
    SESSION_ID=$(curl -s --http2 -X POST "${COMMON[@]}" \
      -H "authorization: Bearer $TOKEN" \
      -H "Content-Type: application/json" -d '{}' \
      'https://chat.deepseek.com/api/v0/chat_session/create' \
      | python3 -c "import sys,json; print(json.load(sys.stdin)['data']['biz_data']['chat_session']['id'])" 2>/dev/null)
    echo "$SESSION_ID" > "$SESSION_FILE"
  fi
  
  local LAST_MSG=$(curl -s --http2 -X GET "${COMMON[@]}" \
    -H "authorization: Bearer $TOKEN" \
    "https://chat.deepseek.com/api/v0/chat/history_messages?chat_session_id=$SESSION_ID" \
    | python3 -c "import sys,json; d=json.load(sys.stdin); m=d.get('data',{}).get('biz_data',{}).get('chat_messages',[]); print(m[-1].get('message_id',0) if m else 0)" 2>/dev/null || echo "0")
  
  local SYS_PROMPT=$(build_system_prompt)
  local RF="$WORK_DIR/.resp_$$"
  
  DS_SESSION_ID="$SESSION_ID" DS_PARENT_ID="$LAST_MSG" DS_SYSTEM_PROMPT="$SYS_PROMPT" \
    ~/deepseek_mod/ask.sh "$PROMPT" > "$RF" 2>/dev/null &
  local PID=$!
  
  spinner $PID "AI düşünüyor"
  wait $PID 2>/dev/null || true
  
  local RESP=$(cat "$RF" 2>/dev/null)
  rm -f "$RF"
  
  local est=$(( (${#RESP} + ${#PROMPT}) / 4 ))
  TOTAL_USAGE=$((TOTAL_USAGE + est))
  echo "$TOTAL_USAGE" > "$USAGE_FILE"
  
  echo "$RESP"
}

extract_command() {
  python3 "$HOME/deepseek_mod/extract_command.py"
}

run_cmd() {
  local CMD="$1"
  
  if is_dangerous "$CMD"; then
    confirm_dangerous "$CMD" || { printf "   ${Wa}⚠  Atlandı${R}\n\n"; echo "__SKIP__"; return 0; }
  fi
  
  set +e
  ( cd "$WORK_DIR" && bash -c "$CMD" > "$WORK_DIR/.o_$$" 2>&1 ) &
  local PID=$!
  set -e
  
  sleep 0.4
  if kill -0 $PID 2>/dev/null; then spinner $PID "Çalışıyor"; fi
  
  wait $PID 2>/dev/null; local EXIT=$?
  local OUTP=$(cat "$WORK_DIR/.o_$$" 2>/dev/null | head -40)
  rm -f "$WORK_DIR/.o_$$"
  echo "$OUTP"
}

run_autonomous() {
  local MSG="$1" MAX=12 STEP=0
  
  local SENT_FOR=$(cat "$CONTEXT_SENT" 2>/dev/null || echo "")
  if [ "$SENT_FOR" != "$SESSION_ID" ]; then
    printf "   ${T}${WAIT}${R} ${D}Ortam AI'ya tanıtılıyor...${R}\n"
    ask_ai "Merhaba. Sen kimsin? Kısaca tanıt." > /dev/null 2>&1
    echo "$SESSION_ID" > "$CONTEXT_SENT"
    printf "   ${O}${OK}${R} ${D}Hazır${R}\n\n"
  fi
  
  local PROMPT="Kullanıcı: $MSG

Cevap veya DONE:"
  
  while [ $STEP -lt $MAX ]; do
    STEP=$((STEP + 1))
    RAW=$(ask_ai "$PROMPT")
    CMD=$(echo "$RAW" | extract_command)
    
    if [ "$CMD" = "__DONE__" ]; then
      printf "\n   ${O}${FIRE} ${B}Görev tamamlandı${R}\n\n"
      return 0
    fi
    
    if [ -z "$CMD" ]; then
      CLEAN=$(echo "$RAW" | sed -E 's/^(Sohbet|Cevap|Yanıt|Komut|Selam)\s*[.:]\s*//i')
      printf "\n   ${I}${AI} ${B}AI${R}\n"
      printf "   ${Gy}───────────────────────────────${R}\n"
      echo "$CLEAN" | sed 's/^/   /'
      printf "\n"
      return 0
    fi
    
    OUTP=$(run_cmd "$CMD")
    
    if [ "$OUTP" = "__SKIP__" ]; then
      PROMPT="Kullanıcı: $MSG

Önceki komut atlandı. Alternatif dene veya DONE yaz."
      continue
    fi
    
    if [ -n "$OUTP" ]; then
      printf "   ${O}${OK}${R} ${D}Sonuç:${R}\n"
      printf "   ${Gy}───────────────────────────────${R}\n"
      echo "$OUTP" | head -12 | sed 's/^/   /'
      [ $(echo "$OUTP" | wc -l) -gt 12 ] && printf "   ${D}${Gy}... (devamı var)${R}\n"
      printf "\n"
    fi
    
    if echo "$OUTP" | grep -qiE "error|hata|not found|no such file"; then
      PROMPT="Kullanıcı: $MSG

Komut: $CMD
HATA:
$OUTP

Düzeltme komutu yaz veya DONE."
    else
      PROMPT="Kullanıcı: $MSG

Komut: $CMD
Çıktı:
$OUTP

Sonraki adım? Komut veya DONE."
    fi
  done
}

show_banner
show_status
show_menu

while true; do
  printf "${P}${B}${USER} Sen${R} ${D}▸${R} "
  IFS= read -r INPUT
  [ -z "$INPUT" ] && continue
  
  case "$INPUT" in
    /exit|/quit|/q) printf "\n   ${O}${OK} Görüşürüz!${R}\n\n"; exit 0 ;;
    /new)
      rm -f "$SESSION_FILE" "$CONTEXT_SENT" "$USAGE_FILE"
      SESSION_ID=""; TOTAL_USAGE=0
      printf "\n   ${O}${OK} Yeni oturum${R}\n\n"
      show_status; show_menu; continue ;;
    /ls) printf "\n   ${S}${FOLDER}${R} ${W}$WORK_DIR${R}\n"; ls -la "$WORK_DIR" | sed 's/^/   /'; printf "\n"; continue ;;
    /files) printf "\n   ${S}${FILE}${R} ${W}Dosyalar${R}\n"; ls -1sh "$WORK_DIR" 2>/dev/null | grep -v "^\." | sed 's/^/   /'; printf "\n"; continue ;;
    /log) printf "\n   ${S}📜${R} ${W}Log${R}\n"; tail -15 "$LOG_FILE" 2>/dev/null | sed 's/^/   /'; printf "\n"; continue ;;
    /memory)
      printf "\n   ${T}${LOGO}${R} ${W}${B}Bellek${R}\n"
      printf "   ${Gy}─────────────────────${R}\n"
      python3 -c "
import json
try:
    m = json.load(open('$MEMORY_FILE'))
    if m.get('facts'):
        for f in m['facts'][-10:]: print(f'   • {f}')
    else: print('   (boş)')
except: print('   (okunamadı)')
"
      printf "\n"; continue ;;
    /tokens)
      printf "\n   ${T}${TOKEN}${R} ${W}Token${R}\n"
      printf "   Oturum: ${S}%s${R}\n" "${SESSION_ID:0:8}"
      printf "   Toplam: ${T}%d${R}\n" "$TOTAL_USAGE"
      printf "\n"; continue ;;
    /status) printf "\n"; show_status; printf "\n"; continue ;;
    /clear) show_banner; show_status; show_menu; continue ;;
    /help)
      printf "\n   ${T}${BULB} ${B}Yardım${R}\n"
      printf "   ${S}Herhangi bir şey${R} → AI yapar\n"
      printf "   ${S}/exit /new /status /files /log /tokens /memory /clear${R}\n\n"
      continue ;;
    /*) printf "\n   ${E}${ERR} Bilinmeyen: ${B}$INPUT${R}\n\n"; continue ;;
  esac
  
  printf "\n   ${Gy}───────────────────────────────${R}\n\n"
  run_autonomous "$INPUT"
  printf "\n   ${Gy}───────────────────────────────${R}\n\n"
done

#!/usr/bin/env sh
# Termux'ta yerel model sunucusunu (llama.cpp llama-server, OpenAI uyumlu) baslat/durdur.
# DENENMEDI (sandbox'ta llama-server yok). Kurulum: pkg install llama-cpp
# Kullanim: sh scripts/local_model.sh start [model.gguf] | stop | status
# agent/local_client.py varsayilan olarak http://127.0.0.1:8080 adresine baglanir (LOS_LOCAL_URL).
MODEL="${2:-$HOME/models/los.gguf}"
PORT="${LOS_LOCAL_PORT:-8080}"
PIDF="$HOME/.llama-server.pid"
LOG="$HOME/llama-server.log"

case "$1" in
  start)
    command -v llama-server >/dev/null 2>&1 || { echo "llama-server yok: pkg install llama-cpp"; exit 1; }
    [ -f "$MODEL" ] || { echo "model yok: $MODEL"; exit 1; }
    if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then echo "zaten calisiyor"; exit 0; fi
    nohup llama-server -m "$MODEL" --host 127.0.0.1 --port "$PORT" -c 4096 -t 4 >"$LOG" 2>&1 &
    echo $! >"$PIDF"
    echo "basladi (pid $(cat "$PIDF"), log $LOG)"
    ;;
  stop)
    [ -f "$PIDF" ] && kill "$(cat "$PIDF")" 2>/dev/null; rm -f "$PIDF"; echo "durduruldu"
    ;;
  status)
    if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then echo "calisiyor (pid $(cat "$PIDF"))"; else echo "kapali"; fi
    ;;
  *)
    echo "kullanim: sh scripts/local_model.sh start [model.gguf] | stop | status"; exit 2
    ;;
esac

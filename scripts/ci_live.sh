#!/usr/bin/env bash
# Canlı LLM koşusu (GitHub Actions run-agent.yml). Her alt komut KISA sürer
# (<30 sn) → sandbox'ın 300 sn tek-komut sınırına takılmaz. Token GH_TOKEN
# ortam değişkeninden okunur; dosyaya/loga yazılmaz.
#   GH_TOKEN=... scripts/ci_live.sh dispatch "/evrimles 1"   # run id basar
#   GH_TOKEN=... scripts/ci_live.sh status <run_id>          # durum (kısa)
#   GH_TOKEN=... scripts/ci_live.sh log <run_id>             # agent-logs out.txt
set -euo pipefail
: "${GH_TOKEN:?GH_TOKEN gerekli}"
REPO="${LOS_REPO:-los03/losmanchos}"; API="https://api.github.com/repos/$REPO"
H=(-H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json")
mask() { sed "s/$GH_TOKEN/***/g"; }
case "${1:-}" in
  dispatch)
    task="${2:-merhaba, sadece tamam yaz}"; ref="${LOS_REF:-main}"
    before=$(date -u +%s)
    body=$(python3 -c 'import json,sys;print(json.dumps({"ref":sys.argv[2],"inputs":{"task":sys.argv[1]}}))' "$task" "$ref")
    code=$(curl -sS -m 20 -o /dev/null -w '%{http_code}' -X POST "${H[@]}" \
      "$API/actions/workflows/run-agent.yml/dispatches" -d "$body")
    [ "$code" = 204 ] || { echo "dispatch başarısız: HTTP $code" >&2; exit 1; }
    for _ in 1 2 3 4 5 6; do   # run kaydı birkaç sn içinde görünür (en çok ~24 sn)
      sleep 4
      id=$(curl -sS -m 15 "${H[@]}" "$API/actions/workflows/run-agent.yml/runs?per_page=5&event=workflow_dispatch" |
        python3 -c 'import sys,json,datetime as d;t=int(sys.argv[1])-5
for r in json.load(sys.stdin)["workflow_runs"]:
    if int(d.datetime.fromisoformat(r["created_at"].replace("Z","+00:00")).timestamp())>=t: print(r["id"]);break' "$before")
      [ -n "$id" ] && { echo "$id"; exit 0; }
    done; echo "run bulunamadı" >&2; exit 1 ;;
  status)
    curl -sS -m 15 "${H[@]}" "$API/actions/runs/${2:?run_id}" |
      python3 -c 'import sys,json;r=json.load(sys.stdin);print(r["status"],r["conclusion"],r["updated_at"])' ;;
  log)
    id="${2:?run_id}"; d=$(mktemp -d); git init -q "$d"
    # '+' şart: agent-logs her koşuda force-push ile yeniden yazılır
    git -C "$d" fetch -q "https://x:$GH_TOKEN@github.com/$REPO.git" +agent-logs:refs/heads/l 2>&1 | mask
    msg=$(git -C "$d" log -1 --format=%s l)
    case "$msg" in *"$id"*) ;; *) echo "UYARI: log başka koşuya ait ($msg), bu koşunun logu henüz yayınlanmadı" >&2; exit 2;; esac
    git -C "$d" show l:out.txt | sed 's/\x1b\[[0-9;]*m//g' | grep -v 'LLM: ' | mask ;;
  *) sed -n 2,9p "$0"; exit 1 ;;
esac

#!/data/data/com.termux/files/usr/bin/bash
# Termux'ta sandbox benzeri Ubuntu ortami kurar (proot-distro) ve repo paketlerini yukler.
set -e
pkg install -y proot-distro git
proot-distro install ubuntu 2>/dev/null || true
proot-distro login ubuntu -- bash -c '
  apt-get update && apt-get install -y python3 python3-pip git build-essential
  cd ~ && rm -rf losmanchos
  git clone https://github.com/los03/losmanchos.git && cd losmanchos
  git checkout claude/continue
  pip install -r requirements.txt --break-system-packages
  python3 -m pytest -q
'

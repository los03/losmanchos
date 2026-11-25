#!/usr/bin/env bash
# termux_kurulum.sh — TEK SEFERLİK. Token'ı git'in kendi kimlik deposuna yazar.
# Bundan sonra git pull / git push / scripts/*.sh içinde token YAZMAZSIN;
# git onu ~/.git-credentials'tan kendisi okur. Repo URL'sinde token taşınmaz.
set -euo pipefail
cd "$(dirname "$0")/.." || exit 1

echo "GitHub kullanıcı adı [los03]:"; read -r USER_IN; USER_IN="${USER_IN:-los03}"
echo "GitHub token'ı yapıştır (ekranda görünmez):"; read -rs TOKEN
echo
[ -n "$TOKEN" ] || { echo "token boş, iptal"; exit 1; }

git config --global credential.helper store
printf 'https://%s:%s@github.com\n' "$USER_IN" "$TOKEN" > ~/.git-credentials
chmod 600 ~/.git-credentials
unset TOKEN

git config --global user.name  "${GIT_NAME:-$USER_IN}"
git config --global user.email "${GIT_EMAIL:-$USER_IN@users.noreply.github.com}"
git remote set-url origin "https://github.com/los03/losmanchos.git"

echo "Doğrulanıyor..."
git fetch -q origin claude/continue && echo "OK — token çalışıyor, bundan sonra düz 'git pull' / 'git push' yeter."

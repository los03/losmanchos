---
name: git-akis
description: Git/PR disiplini — tek çalışma dalı claude/continue, küçük commit, fetch+merge sonra push, main'e dikkat
tags: git, dal, commit, push, pr, merge, claude continue, surum
---

# Git / PR Akışı

Projenin dal politikası (CLAUDE.md KARAR).

## Kural
- TEK aktif dal: `claude/continue` (main'den türer). Yeni `claude/*` AÇMA. Eski dallar ARŞİV — dokunma/silme.
- main yalnız `claude/continue → main` ile ilerler. Force-push/filter-repo YOK.
- Push öncesi daima: `git fetch origin claude/continue && git merge --no-edit FETCH_HEAD` (livesync çakışmasın), sonra `git push` (ağ hatasında 4 kez dene).
- main'e: `git checkout main && git merge --ff-only origin/main; git merge --no-edit origin/claude/continue && git push origin main`.

## Commit
- Küçük, tek amaç; mesaj ne+neden (kısa). Sır/`state`/`download`/`apk` commit'leme.
- PR yalnız kullanıcı isterse. Commit öncesi tam suite bir kez.

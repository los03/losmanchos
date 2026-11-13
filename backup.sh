#!/data/data/com.termux/files/usr/bin/bash
set -e

cd ~/losmanchos

# Tarih
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/sdcard/Download/losmanchos_backups"
mkdir -p "$BACKUP_DIR"

# Git commit
git add . 2>/dev/null || true
git commit -m "Backup $DATE" 2>/dev/null || true

# Tar.gz oluştur (state/ hariç)
tar -czf "$BACKUP_DIR/losmanchos_$DATE.tar.gz" \
    --exclude='state/*' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.git' \
    -C ~ losmanchos/

# Boyut
SIZE=$(du -h "$BACKUP_DIR/losmanchos_$DATE.tar.gz" | cut -f1)
echo "✅ Yedek alındı: $BACKUP_DIR/losmanchos_$DATE.tar.gz ($SIZE)"

# Eski yedekleri temizle (son 10 tut)
cd "$BACKUP_DIR"
ls -t losmanchos_*.tar.gz 2>/dev/null | tail -n +11 | xargs -r rm
echo "📁 Toplam yedek: $(ls losmanchos_*.tar.gz 2>/dev/null | wc -l)"

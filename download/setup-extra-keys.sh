#!/data/data/com.termux/files/usr/bin/bash
# Termux extra-keys yapılandırması: KOPYALA / YAPISTIR / TEMIZLE
# Kullanım: bash ~/setup-extra-keys.sh

set -e
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
log()  { echo -e "${GREEN}[+]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }

PROPS="$HOME/.termux/termux.properties"
mkdir -p "$HOME/.termux"

# Yedek al
if [ -f "$PROPS" ]; then
    cp "$PROPS" "$PROPS.bak.$(date +%s)"
    log "Mevcut ayarlar yedeklendi: $PROPS.bak.*"
fi

# extra-keys satırını kaldır (varsa), diğer ayarları koru
if [ -f "$PROPS" ]; then
    grep -v '^extra-keys' "$PROPS" > "$PROPS.tmp" || true
    mv "$PROPS.tmp" "$PROPS"
fi

# Yeni extra-keys satırını ekle (tek satır)
cat >> "$PROPS" << 'PROPS_EOF'

# --- KOPYALA / YAPISTIR / TEMIZLE butonları ---
extra-keys = [['ESC','/','-','HOME','UP','END','PGUP'],['TAB','CTRL','ALT','LEFT','DOWN','RIGHT','PGDN'],[{key: 'KOPYALA', macro: 'kopyala '},{key: 'YAPISTIR', macro: 'yapistir '},{key: 'TEMIZLE', macro: 'temizle '}]]
PROPS_EOF

log "extra-keys yapılandırması yazıldı."

# Yeniden yükle
if command -v termux-reload-settings >/dev/null 2>&1; then
    termux-reload-settings
    log "Ayarlar yeniden yüklendi."
else
    warn "termux-reload-settings bulunamadı. Termux'u kapatıp açın."
fi

# Doğrulama
echo
echo "=== MEVCUT extra-keys ==="
grep '^extra-keys' "$PROPS" || echo "extra-keys satırı bulunamadı!"
echo
echo "Klavye üstünde KOPYALA / YAPISTIR / TEMIZLE butonları görünmeli."
warn "Görünmüyorsa Termux'u tamamen kapatıp yeniden açın."

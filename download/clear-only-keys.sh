#!/data/data/com.termux/files/usr/bin/bash
# extra-keys: sadece clear butonu kalsın

PROPS="$HOME/.termux/termux.properties"
mkdir -p "$HOME/.termux"

# Yedek al
[ -f "$PROPS" ] && cp "$PROPS" "$PROPS.bak.$(date +%s)"

# Eski extra-keys satır(lar)ını sil
if [ -f "$PROPS" ]; then
    grep -v '^extra-keys' "$PROPS" > "$PROPS.tmp" || true
    mv "$PROPS.tmp" "$PROPS"
fi

# Sadece clear butonu içeren yeni satırı ekle
cat >> "$PROPS" << 'PROPS_EOF'

# --- Sadece CLEAR butonu ---
extra-keys = [['ESC','/','-','HOME','UP','END','PGUP'],['TAB','CTRL','ALT','LEFT','DOWN','RIGHT','PGDN'],['clear']]
PROPS_EOF

termux-reload-settings
echo "[+] extra-keys guncellendi: sadece 'clear' butonu eklendi."
echo "[i] Gorunmezse Termux'u tamamen kapatip yeniden acin."

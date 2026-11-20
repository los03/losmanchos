#!/data/data/com.termux/files/usr/bin/bash
PROPS="$HOME/.termux/termux.properties"

# Yedek al
cp "$PROPS" "$PROPS.bak.$(date +%s)" 2>/dev/null

# Eski extra-keys satırını sil
grep -v '^extra-keys' "$PROPS" > "$PROPS.tmp" 2>/dev/null || true
mv "$PROPS.tmp" "$PROPS"

# Termux'un tanıdığı yerleşik tuş kombinasyonlarını yaz
cat >> "$PROPS" << 'PROPS_EOF'
extra-keys = [['ESC','/','-','HOME','UP','END','PGUP'],['TAB','CTRL','ALT','LEFT','DOWN','RIGHT','PGDN'],['CTRL','C','CTRL','V','clear']]
PROPS_EOF

termux-reload-settings
echo "Tamamlandı. Klavyede CTRL C CTRL V clear butonlarını görmelisiniz."
echo "Görünmüyorsa Termux'u tamamen kapatıp yeniden açın."

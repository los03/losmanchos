#!/data/data/com.termux/files/usr/bin/bash
echo "=== ÖN KONTROL ==="
echo ""
echo "1) Python sürümü:"
python3 --version

echo ""
echo "2) Gerekli kütüphaneler:"
python3 -c "import aiohttp; print('  aiohttp:', aiohttp.__version__)" 2>&1
python3 -c "import aiohttp_socks; print('  aiohttp_socks:', aiohttp_socks.__version__)" 2>&1
python3 -c "from proxmint.aiohttp import RotatingProxy; print('  proxmint: OK')" 2>&1 || echo "  proxmint: YOK (opsiyonel)"

echo ""
echo "3) Tor:"
which tor || echo "  tor YOK"
curl -s --max-time 5 --socks5 127.0.0.1:9052 https://api.ipify.org 2>/dev/null && echo " (Tor 9052 çalışıyor)" || echo "  Tor 9052 kapalı"

echo ""
echo "4) Dosyalar:"
for f in c2m_accounts.txt proxies_all.txt proxies_new.txt good_proxies.txt; do
    if [ -f ~/$f ]; then
        echo "  ✅ ~/$f ($(wc -l < ~/$f) satır)"
    else
        echo "  ❌ ~/$f YOK"
    fi
done

echo ""
echo "5) c2m_all_in_one.sh (varsa):"
if [ -f ~/c2m_all_in_one.sh ]; then
    bash -n ~/c2m_all_in_one.sh 2>&1 && echo "  ✅ Sözdizimi OK" || echo "  ❌ Sözdizimi hatalı"
else
    echo "  ❌ Yok"
fi

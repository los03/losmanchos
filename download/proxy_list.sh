#!/data/data/com.termux/files/usr/bin/bash
# Tüm kaynaklardan proxy topla

curl -s "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=all"
curl -s "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"
curl -s "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt"
curl -s "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt"

#!/usr/bin/env bash
# Emülatörde (adb bağlıyken) APK duman testi: kur -> aç -> çökme/ANR bak -> rastgele dokunuş (monkey).
# Kullanım: scripts/apk_smoke.sh <apk> <paket>   Çıktı özeti: /tmp/apk_smoke.md   Çıkış kodu 0 = geçti.
set -u
APK="$1"; PKG="$2"; MD=/tmp/apk_smoke.md; FAIL=0
: > "$MD"
say() { echo "$*" | tee -a "$MD"; }

say "paket: $PKG | cihaz: $(adb shell getprop ro.product.cpu.abilist | tr -d '\r') | api: $(adb shell getprop ro.build.version.sdk | tr -d '\r')"
say "apk ABI'leri: $(unzip -l "$APK" 2>/dev/null | grep -o 'lib/[^/]*/' | sort -u | tr '\n' ' ')"

out=$(adb install -r -g "$APK" 2>&1); say "kurulum: $(echo "$out" | tail -1)"
if ! echo "$out" | grep -q Success; then say "HATA: kurulamadi"; echo "$out" | tail -5 >> "$MD"; exit 1; fi

adb logcat -c
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
sleep 20
if adb shell pidof "$PKG" >/dev/null 2>&1 && [ -n "$(adb shell pidof "$PKG" | tr -d '\r')" ]; then
  say "acilis: calisiyor (20 sn sonra surec ayakta)"
else
  say "acilis: HATA - surec yok (acilista coktu)"; FAIL=1
fi
adb exec-out screencap -p > /tmp/acilis.png 2>/dev/null

# 300 rastgele olay; çökme/ANR olursa monkey durur
adb shell monkey -p "$PKG" --throttle 200 --pct-syskeys 0 --ignore-crashes false --ignore-timeouts false -v 300 > /tmp/monkey.log 2>&1
if grep -qE "CRASH:|ANR in|// NOT RESPONDING" /tmp/monkey.log; then say "monkey: HATA - cokme/ANR"; FAIL=1; else say "monkey: 300 olay temiz"; fi
adb exec-out screencap -p > /tmp/monkey_sonrasi.png 2>/dev/null

adb logcat -d -b crash > /tmp/crash.log 2>&1
if grep -q "FATAL EXCEPTION" /tmp/crash.log; then
  say "logcat crash: HATA"; grep -A12 "FATAL EXCEPTION" /tmp/crash.log | head -30 | cut -c1-200 >> "$MD"; FAIL=1
else say "logcat crash: temiz"; fi
exit $FAIL

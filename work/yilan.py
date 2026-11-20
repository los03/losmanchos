#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Termux Yılan Oyunu
Yön tuşları ile kontrol edilir, renkli arayüz, yavaş tempo.
Çalıştır: python3 yilan.py
"""

import os
import sys
import random
import time
import select
import termios
import tty

# ---------- Renkler (ANSI) ----------
RESET   = "\033[0m"
BOLD    = "\033[1m"
KIRMIZI = "\033[91m"
YESIL   = "\033[92m"
SARI    = "\033[93m"
MAVI    = "\033[94m"
MOR     = "\033[95m"
CYAN    = "\033[96m"
BEYAZ   = "\033[97m"

# ---------- Ayarlar ----------
GENISLIK = 30      # oyun alanı genişliği (hücre)
YUKSEKLIK = 15     # oyun alanı yüksekliği (hücre)
TICK = 0.22        # saniye cinsinden tempo (yavaş)
BASLANGIC_UZUNLUK = 3

# Yön vektörleri: yukarı, aşağı, sol, sağ
YONLER = {
    'W': (0, -1),
    'S': (0, 1),
    'A': (-1, 0),
    'D': (1, 0),
}
ZIT = {'W': 'S', 'S': 'W', 'A': 'D', 'D': 'A'}


def ekrani_temizle():
    sys.stdout.write("\033[H\033[J")
    sys.stdout.flush()


def imleci_gizle():
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()


def imleci_goster():
    sys.stdout.write("\033[?25h")
    sys.stdout.flush()


def tus_oku(timeout=TICK):
    """Bloklamayan tuş okuma. timeout içinde tuş yoksa None döner."""
    fd = sys.stdin.fileno()
    eski = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        r, _, _ = select.select([sys.stdin], [], [], timeout)
        if r:
            ch = sys.stdin.read(1)
            # Ok tuşları: ESC [ A/B/C/D
            if ch == '\x1b':
                r2, _, _ = select.select([sys.stdin], [], [], 0.05)
                if r2:
                    ch2 = sys.stdin.read(1)
                    if ch2 == '[':
                        ch3 = sys.stdin.read(1)
                        return {'A': 'W', 'B': 'S', 'C': 'D', 'D': 'A'}.get(ch3)
                return None
            ch = ch.upper()
            if ch in ('W', 'A', 'S', 'D', 'Q'):
                return ch
        return None
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, eski)


def hucre_ciz(sembol, renk):
    return f"{renk}{sembol}{RESET}"


def tahta_ciz(yilan, yem, skor, rekor):
    ekrani_temizle()
    # Üst çerçeve
    print(f"{MAVI}┌" + "─" * (GENISLIK * 2) + f"┐{RESET}")
    yilan_set = set(yilan)
    bas = yilan[0]
    govde = set(yilan[1:])
    for y in range(YUKSEKLIK):
        satir = f"{MAVI}│{RESET}"
        for x in range(GENISLIK):
            if (x, y) == bas:
                satir += hucre_ciz("██", YESIL + BOLD)
            elif (x, y) in govde:
                satir += hucre_ciz("██", YESIL)
            elif (x, y) == yem:
                satir += hucre_ciz("● ", KIRMIZI + BOLD)
            else:
                satir += "  "
        satir += f"{MAVI}│{RESET}"
        print(satir)
    print(f"{MAVI}└" + "─" * (GENISLIK * 2) + f"┘{RESET}")
    print(f"{SARI}Skor:{RESET} {skor}   {SARI}Rekor:{RESET} {rekor}   "
          f"{CYAN}Çıkış: Q{RESET}")


def rekor_oku():
    try:
        with open(os.path.expanduser("~/.yilan_rekor"), "r") as f:
            return int(f.read().strip())
    except Exception:
        return 0


def rekor_yaz(skor):
    try:
        with open(os.path.expanduser("~/.yilan_rekor"), "w") as f:
            f.write(str(skor))
    except Exception:
        pass


def oyun_bitti_mesaji(skor, rekor):
    ekrani_temizle()
    print(f"\n{BOLD}{KIRMIZI}╔══════════════════════════════╗{RESET}")
    print(f"{BOLD}{KIRMIZI}║        OYUN BİTTİ!           ║{RESET}")
    print(f"{BOLD}{KIRMIZI}╚══════════════════════════════╝{RESET}\n")
    print(f"{SARI}Skorun:{RESET} {skor}")
    print(f"{SARI}Rekor:{RESET}  {rekor}")
    if skor >= rekor and skor > 0:
        print(f"\n{BOLD}{YESIL}🎉 Yeni rekor! Tebrikler!{RESET}")
    print(f"\n{CYAN}Tekrar oynamak için ENTER, çıkmak için Q{RESET}")


def main():
    os.system("clear")
    rekor = rekor_oku()

    # Başlangıç yılanı
    bas_x = GENISLIK // 2
    bas_y = YUKSEKLIK // 2
    yilan = [(bas_x - i, bas_y) for i in range(BASLANGIC_UZUNLUK)]
    yon = 'D'  # sağa
    skor = 0

    # Yem
    def yem_uret():
        while True:
            p = (random.randint(0, GENISLIK - 1), random.randint(0, YUKSEKLIK - 1))
            if p not in yilan:
                return p

    yem = yem_uret()

    imleci_gizle()
    try:
        calisiyor = True
        while calisiyor:
            tahta_ciz(yilan, yem, skor, rekor)

            tus = tus_oku(TICK)
            if tus == 'Q':
                break
            if tus and tus in YONLER and tus != ZIT.get(yon):
                yon = tus

            dx, dy = YONLER[yon]
            yeni_bas = (yilan[0][0] + dx, yilan[0][1] + dy)

            # Çarpışma: duvar
            if not (0 <= yeni_bas[0] < GENISLIK and 0 <= yeni_bas[1] < YUKSEKLIK):
                calisiyor = False
                break
            # Çarpışma: kendine (kuyruk hariç, çünkü o hareket ediyor)
            if yeni_bas in yilan[:-1]:
                calisiyor = False
                break

            yilan.insert(0, yeni_bas)
            if yeni_bas == yem:
                skor += 1
                if skor > rekor:
                    rekor = skor
                yem = yem_uret()
            else:
                yilan.pop()
    except KeyboardInterrupt:
        pass
    finally:
        imleci_goster()
        if skor > rekor_oku():
            rekor_yaz(skor)

    oyun_bitti_mesaji(skor, rekor)
    try:
        cevap = input().strip().upper()
    except EOFError:
        cevap = "Q"

    if cevap != "Q":
        main()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        imleci_goster()
        print(f"\n{CYAN}Görüşürüz!{RESET}")
        sys.exit(0)

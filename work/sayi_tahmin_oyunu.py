#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sayı Tahmin Oyunu - Terminal Oyunu
Bilgisayar 1-100 arasında bir sayı tutar, sen tahmin edersin.
"""

import random
import sys


def oyun():
    hedef = random.randint(1, 100)
    deneme = 0
    max_deneme = 10

    print("=" * 50)
    print("       SAYI TAHMİN OYUNUNA HOŞ GELDİN!")
    print("=" * 50)
    print("Bilgisayar 1 ile 100 arasında bir sayı tuttu.")
    print(f"Toplam {max_deneme} tahmin hakkın var.")
    print("İpucu: 'yuksek' veya 'dusuk' diyeceğim.\n")

    while deneme < max_deneme:
        try:
            giris = input(f"[{deneme + 1}. tahmin] Sayı (1-100): ").strip()
        except EOFError:
            print("\n\nGiriş akışı kapandı. Oyun sonlandırılıyor.")
            return
        except KeyboardInterrupt:
            print("\n\nOyun iptal edildi.")
            return

        if not giris:
            print("Boş giriş yapma, bir sayı gir.")
            continue

        if giris.lower() in ("q", "quit", "cikis", "çıkış"):
            print("Oyundan çıkılıyor...")
            return

        try:
            tahmin = int(giris)
        except ValueError:
            print("Lütfen geçerli bir tam sayı gir.")
            continue

        if tahmin < 1 or tahmin > 100:
            print("Sayı 1 ile 100 arasında olmalı.")
            continue

        deneme += 1

        if tahmin == hedef:
            print(f"\n🎉 TEBRİKLER! {deneme} denemede bildin. Sayı: {hedef}")
            return
        elif tahmin < hedef:
            print("📈 Daha yüksek bir sayı dene (yuksek).")
        else:
            print("📉 Daha düşük bir sayı dene (dusuk).")

    print(f"\n😢 Hakkın bitti. Tuttuğum sayı: {hedef}")


def main():
    try:
        oyun()
    except Exception as e:
        print(f"Beklenmeyen hata: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

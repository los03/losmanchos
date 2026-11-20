#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Basit Yılan Oyunu
Terminalde çalışır. Yön tuşları veya WASD ile oyna. Çıkmak için q.
"""

import curses
import random

def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(1)
    stdscr.timeout(100)

    sh, sw = stdscr.getmaxyx()
    # Küçük terminallerde güvenli boyut
    h = max(10, min(sh - 2, 20))
    w = max(20, min(sw - 2, 40))

    win = curses.newwin(h, w, 1, 1)
    win.keypad(True)
    win.nodelay(1)
    win.timeout(120)

    # Başlangıç yılanı
    yilan = [[h // 2, w // 4 + i] for i in range(3)][::-1]
    yon = curses.KEY_RIGHT

    def yeni_yemek():
        while True:
            y = random.randint(1, h - 2)
            x = random.randint(1, w - 2)
            if [y, x] not in yilan:
                return [y, x]

    yemek = yeni_yemek()
    skor = 0

    win.border(0)
    win.addstr(0, 2, f" SKOR: {skor} ")
    win.refresh()

    while True:
        win.timeout(120)
        tus = win.getch()

        if tus == ord('q') or tus == ord('Q'):
            break

        if tus in (curses.KEY_UP, ord('w'), ord('W')) and yon != curses.KEY_DOWN:
            yon = curses.KEY_UP
        elif tus in (curses.KEY_DOWN, ord('s'), ord('S')) and yon != curses.KEY_UP:
            yon = curses.KEY_DOWN
        elif tus in (curses.KEY_LEFT, ord('a'), ord('A')) and yon != curses.KEY_RIGHT:
            yon = curses.KEY_LEFT
        elif tus in (curses.KEY_RIGHT, ord('d'), ord('D')) and yon != curses.KEY_LEFT:
            yon = curses.KEY_RIGHT

        # Yeni baş konumu
        bas = yilan[0][:]
        if yon == curses.KEY_UP:
            bas[0] -= 1
        elif yon == curses.KEY_DOWN:
            bas[0] += 1
        elif yon == curses.KEY_LEFT:
            bas[1] -= 1
        elif yon == curses.KEY_RIGHT:
            bas[1] += 1

        # Çarpışma kontrolü
        if (bas[0] <= 0 or bas[0] >= h - 1 or bas[1] <= 0 or bas[1] >= w - 1
                or bas in yilan):
            win.addstr(h // 2, max(1, w // 2 - 6), " OYUN BITTI ")
            win.addstr(h // 2 + 1, max(1, w // 2 - 9), f" Skor: {skor} - q: cikis ")
            win.refresh()
            while True:
                k = win.getch()
                if k in (ord('q'), ord('Q')):
                    return

        yilan.insert(0, bas)

        if bas == yemek:
            skor += 1
            yemek = yeni_yemek()
            win.addstr(0, 2, f" SKOR: {skor} ")
        else:
            kuyruk = yilan.pop()
            win.addch(kuyruk[0], kuyruk[1], ' ')

        win.addch(yemek[0], yemek[1], curses.ACS_DIAMOND)
        win.addch(yilan[0][0], yilan[0][1], '@')
        win.refresh()

if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass

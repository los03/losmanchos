import curses, random, time

def main(stdscr):
    curses.curs_set(0)
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_GREEN, -1)   # yılan
    curses.init_pair(2, curses.COLOR_RED, -1)     # yem
    curses.init_pair(3, curses.COLOR_CYAN, -1)    # kenar
    curses.init_pair(4, curses.COLOR_YELLOW, -1)  # skor

    sh, sw = stdscr.getmaxyx()
    if sh < 15 or sw < 30:
        stdscr.addstr(0, 0, "Terminal çok küçük (min 30x15)")
        stdscr.refresh(); stdscr.getch(); return

    win_h, win_w = sh - 3, sw - 2
    top, left = 1, 1

    stdscr.nodelay(True)
    stdscr.timeout(120)  # yavaş tempo (~8 fps)

    def draw_border():
        for x in range(left, left + win_w):
            stdscr.addch(top - 1, x, curses.ACS_HLINE, curses.color_pair(3))
            stdscr.addch(top + win_h, x, curses.ACS_HLINE, curses.color_pair(3))
        for y in range(top, top + win_h):
            stdscr.addch(y, left - 1, curses.ACS_VLINE, curses.color_pair(3))
            stdscr.addch(y, left + win_w, curses.ACS_VLINE, curses.color_pair(3))
        stdscr.addch(top - 1, left - 1, curses.ACS_ULCORNER, curses.color_pair(3))
        stdscr.addch(top - 1, left + win_w, curses.ACS_URCORNER, curses.color_pair(3))
        stdscr.addch(top + win_h, left - 1, curses.ACS_LLCORNER, curses.color_pair(3))
        stdscr.addch(top + win_h, left + win_w, curses.ACS_LRCORNER, curses.color_pair(3))

    def new_food(snake):
        while True:
            f = (random.randint(top, top + win_h - 1),
                 random.randint(left, left + win_w - 1))
            if f not in snake: return f

    snake = [(top + win_h // 2, left + win_w // 2)]
    direction = (0, 1)
    food = new_food(snake)
    score = 0

    while True:
        stdscr.erase()
        draw_border()
        stdscr.addstr(0, 2, f" SKOR: {score} ", curses.color_pair(4) | curses.A_BOLD)
        stdscr.addch(food[0], food[1], '●', curses.color_pair(2) | curses.A_BOLD)
        for i, (y, x) in enumerate(snake):
            ch = '█' if i == 0 else '▓'
            stdscr.addch(y, x, ch, curses.color_pair(1) | curses.A_BOLD)
        stdscr.refresh()

        key = stdscr.getch()
        if key == ord('q') or key == 27:
            break
        if key == curses.KEY_UP and direction != (1, 0):    direction = (-1, 0)
        elif key == curses.KEY_DOWN and direction != (-1, 0): direction = (1, 0)
        elif key == curses.KEY_LEFT and direction != (0, 1):  direction = (0, -1)
        elif key == curses.KEY_RIGHT and direction != (0, -1): direction = (0, 1)

        ny = snake[0][0] + direction[0]
        nx = snake[0][1] + direction[1]

        if ny <= top - 1 or ny >= top + win_h or nx <= left - 1 or nx >= left + win_w:
            break
        if (ny, nx) in snake[:-1]:
            break

        snake.insert(0, (ny, nx))
        if (ny, nx) == food:
            score += 10
            food = new_food(snake)
        else:
            snake.pop()

    stdscr.nodelay(False)
    stdscr.erase()
    msg = f"OYUN BITTI! Skor: {score}  (q ile çık)"
    stdscr.addstr(sh // 2, max(0, (sw - len(msg)) // 2), msg, curses.color_pair(4) | curses.A_BOLD)
    stdscr.refresh()
    stdscr.getch()

if __name__ == "__main__":
    curses.wrapper(main)

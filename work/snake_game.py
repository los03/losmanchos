import curses
import random

def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(1)
    stdscr.timeout(100)
    sh, sw = stdscr.getmaxyx()
    # Oyun alanı sınırları
    top, bottom = 1, sh - 2
    left, right = 1, sw - 2

    snake = [(sh//2, sw//2), (sh//2, sw//2 - 1), (sh//2, sw//2 - 2)]
    direction = curses.KEY_RIGHT
    food = (random.randint(top, bottom), random.randint(left, right))

    def draw():
        stdscr.clear()
        stdscr.border()
        stdscr.addstr(0, 2, " Snake - Q ile cikis ")
        for y, x in snake:
            stdscr.addch(y, x, '#')
        stdscr.addch(food[0], food[1], '*')
        stdscr.refresh()

    while True:
        draw()
        key = stdscr.getch()
        if key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT):
            opposite = {curses.KEY_UP: curses.KEY_DOWN, curses.KEY_DOWN: curses.KEY_UP,
                        curses.KEY_LEFT: curses.KEY_RIGHT, curses.KEY_RIGHT: curses.KEY_LEFT}
            if key != opposite.get(direction):
                direction = key
        elif key in (ord('q'), ord('Q')):
            break

        hy, hx = snake[0]
        dy, dx = {curses.KEY_UP: (-1, 0), curses.KEY_DOWN: (1, 0),
                  curses.KEY_LEFT: (0, -1), curses.KEY_RIGHT: (0, 1)}[direction]
        ny, nx = hy + dy, hx + dx

        if ny <= top - 1 or ny >= bottom + 1 or nx <= left - 1 or nx >= right + 1 or (ny, nx) in snake:
            stdscr.addstr(sh//2, sw//2 - 5, " GAME OVER ")
            stdscr.refresh()
            stdscr.timeout(-1)
            stdscr.getch()
            break

        snake.insert(0, (ny, nx))
        if (ny, nx) == food:
            while True:
                food = (random.randint(top, bottom), random.randint(left, right))
                if food not in snake:
                    break
        else:
            snake.pop()

if __name__ == "__main__":
    curses.wrapper(main)

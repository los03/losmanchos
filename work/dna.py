import sys

W = 58
RED = '\033[91m'; CYA = '\033[96m'; GRN = '\033[92m'
YEL = '\033[93m'; MAG = '\033[95m'; RST = '\033[0m'

def half_normal(i):
    pats = [' A-T ', ' G-C ', ' T-A ', ' C-G ']
    return pats[i % len(pats)]

def half_binary(i):
    pats = ['0101', '1010', '0110', '1001', '0011', '1100']
    return pats[i % len(pats)]

def make_line(i):
    l = half_normal(i)
    r = half_binary(i)
    ln = 'ATGC'[i % 4]
    rb = format((i * 7) % 16, '04b')
    return l, ln, r, rb

def main():
    lines = []
    n = 14
    for i in range(n):
        l, ln, r, rb = make_line(i)
        lines.append((i, l, ln, r, rb))

    out = []
    border = '+' + '-' * (W - 2) + '+'
    out.append(CYA + border + RST)
    title = 'DNA SARMALI  (ASCII + BINARY)'
    out.append(CYA + '|' + YEL + title.center(W - 2) + CYA + '|' + RST)
    out.append(CYA + border + RST)

    for i, l, ln, r, rb in lines:
        left = f"{GRN}{l}{RST}{MAG}({ln}){RST}"
        mid = f"{YEL}===={RST}"
        right = f"{RED}[{rb}]{RST}{CYA}{r}{RST}"
        body = left + mid + right
        pad_total = W - 2 - (len(l) + len(ln) + 2 + 4 + len(rb) + 2 + len(r))
        if pad_total < 0:
            pad_total = 0
        pad_l = ' ' * (pad_total // 2)
        pad_r = ' ' * (pad_total - pad_total // 2)
        out.append(CYA + '|' + RST + pad_l + body + pad_r + CYA + '|' + RST)

    out.append(CYA + border + RST)
    legend = 'A-T G-C T-A C-G  |  0101 1010 0110 1001'
    out.append(CYA + '|' + GRN + legend.center(W - 2) + CYA + '|' + RST)
    out.append(CYA + border + RST)

    sys.stdout.write('\n'.join(out) + '\n')

if __name__ == '__main__':
    main()

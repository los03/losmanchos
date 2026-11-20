def build_sb_fixed(flag):
    sb = ""
    w21 = 9 if flag else 10
    w22 = 11 if flag else 12
    w20 = w21 * 39
    w27 = w22 * 39
    w12_orig = 0 if flag else 1
    w8_orig = 2 if flag else 3
    i = 39
    while i <= 86:
        if i & 1 == 0:
            if (i & 0xff) % 3 == 0:
                w8 = w27 & 0xffff
                ch = ((w8 % 21) + 0x41) % 10
                sb += str(ch)
            else:
                r6 = (i & 0xff) % 6
                if r6 == 2:
                    w8 = w20 & 0xffff
                    sb += chr((w8 % 21) + 0x41)
        else:
            r5 = (i & 0xff) % 5
            if r5 == 3:
                w8 = (i << 1) & 0xfe
                sb += chr((w8 % 21) + 0x41)
            elif r5 == 1:
                w23 = i & 0xff
                sb += str(w23 % 10)
            elif r5 == 0:
                r3 = (i & 0xff) % 3
                if r3 == 2:
                    w8 = (i & 0xff) % 50
                    w8 = (w8 + 15) * w8_orig
                    w8 &= 0xff
                    sb += chr((w8 % 21) + 0x41)
                elif r3 == 1:
                    w8 = w12_orig + i
                    w23 = w8 * i
                    sb += str((w23 & 0xff) % 10)
                else:
                    w8 = i & 0xff
                    sb += chr((w8 % 21) + 0x41)
        i += 1
        w20 += w21
        w27 += w22
    return sb

A = 0x1003F
OFF = 0x93
M = (1 << 60) - 1

def S_of(sb):
    h = 0x1865
    for ch in sb.encode():
        h = (h * A + ch + OFF) & M
    return h

for flag in [0, 1]:
    sb = build_sb_fixed(flag)
    print(f"flag={flag}: len={len(sb)}, S={S_of(sb)}")
    print(f"  sb = {sb!r}")
    print()

print("Beklenen: len=38, S=158000406444662997")

def build_sb():
    sb = []
    w21, w22 = 9, 11
    w20 = 9 * 39
    w27 = 11 * 39
    w12_orig = 0
    w8_orig  = 2
    
    i = 39
    while i <= 86:
        if i & 1 == 0:
            r6 = (i & 0xff) % 6
            if r6 == 2:
                w8 = w20 & 0xffff
                ch = (w8 % 21) + 0x41
                sb.append((str(w20), chr(ch), "%s%c"))
            elif r6 == 0:
                r3 = (i & 0xff) % 3
                if r3 == 2:
                    w8 = (i & 0xff) % 50
                    w8 = (w8 + 15) * w8_orig
                    w8 &= 0xff
                    ch = (w8 % 21) + 0x41
                    sb.append((str(i), chr(ch), "%s%c"))
                elif r3 == 1:
                    w8 = w12_orig + i
                    w23 = w8 * i
                    d = (w23 & 0xff) % 10
                    sb.append((str(i), str(d), "%s%d"))
                else:
                    w8 = ((i * 2) & 0xfe)
                    ch = (w8 % 21) + 0x41
                    sb.append((str(i), chr(ch), "%s%c"))
        else:
            r5 = (i & 0xff) % 5
            if r5 == 3:
                w8 = ((i * 2) & 0xfe)
                ch = (w8 % 21) + 0x41
                sb.append((str(i), chr(ch), "%s%c"))
            elif r5 == 1:
                w23 = i & 0xff
                d = w23 % 10
                sb.append((str(i), str(d), "%s%d"))
            elif r5 == 0:
                r3 = (i & 0xff) % 3
                if r3 == 2:
                    w8 = (i & 0xff) % 50
                    w8 = (w8 + 15) * w8_orig
                    w8 &= 0xff
                    ch = (w8 % 21) + 0x41
                    sb.append((str(i), chr(ch), "%s%c"))
                elif r3 == 1:
                    w8 = w12_orig + i
                    w23 = w8 * i
                    d = (w23 & 0xff) % 10
                    sb.append((str(i), str(d), "%s%d"))
                else:
                    w8 = ((i * 2) & 0xfe)
                    ch = (w8 % 21) + 0x41
                    sb.append((str(i), chr(ch), "%s%c"))
        i += 1
        w20 += w21
        w27 += w22
    
    result = "".join(a + b for a, b, _ in sb)
    return result, sb

sb, parts = build_sb()
print(f"sb len = {len(sb)}")
print(f"sb = {sb!r}")
print(f"Toplam iterasyon (eklenen): {len(parts)}")

def checksum(s):
    h = 0x1865
    for ch in s.encode('utf-8'):
        h = (h * 0x1003F + ch + 0x93) & 0xFFFFFFFFFFFFFFF
    return h

target = 669769236503014553
print(f"\nHedef: {target}")

for inp in [
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|",
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    "RabidSaintasddsa03M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    # sb öne/arkaya denenebilir
]:
    for order in [inp + sb, sb + inp, inp]:
        h = checksum(order)
        if h == target:
            print(f"✅ BULUNDU: order={order!r} -> {h}")
        else:
            print(f"  {order[:40]!r}... -> {h}")

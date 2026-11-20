def build_sb():
    """0x1600-0x17c8 / 0x1b4c-0x1cf8 döngüsünü simüle et"""
    sb = []
    # flag = 1 varsayalım (input boş değilse); bu durumda:
    # w8=1 → w21 = 9+1 = 10, w22 = 11+1 = 12, w9=2, eq değil → w8=2
    # Ama aslında kod: cinc w21, w10, eq  →  if(w8==0) w21=w10+1 else w10
    #                                 →  if(w8==0) w22=w11+1 else w11
    #                                 →  if(w8==0) w8 =w9+1  else w9
    # Yani flag=1 ise: w21=9, w22=11, w8=2
    flag = 1
    w21 = 10 if flag == 0 else 9
    w22 = 12 if flag == 0 else 11
    w8  =  3 if flag == 0 else 2
    w12 = flag ^ 1   # 0
    
    w25 = 39
    w20 = w21 * w25   # 9*39 = 351
    w27 = w22 * w25   # 11*39 = 429
    
    # generate'te kullanılan sabitler:
    # w26 = 0xAAAAAAAB (mod 6 için), w28 = 0x86186187 (mod 21 için... aslında?)
    # generate'te w24 = 21, w28 = 0x86186187, w19 = 0xCCCCCCCD
    # Döngü 39'dan 87'ye (0x57) kadar
    while True:
        # i tek mi?
        if w25 & 1:   # odd
            # 16bc: i % 5 hesaplanıyor gibi (w19 ile) → 0x16cc: cmp #3, 0x16d4: cmp #1
            # Aslında generate'te bu blok: 16bc→ w8 = i % 5, cmp 3 → 1628, cmp 1 → 1754
            r5 = w25 % 5
            if r5 == 3:
                # 1628: w8 = (w25 << 1) & 0xfe (ubfiz) → w8 = (i*2) & 0xff, ama aslında w8 = i&0xff * 2
                # 162c: umull w8 * w28(0x86186187) >> 32 → bu w8 / 21 sonucu
                # 1634-1640: w8 mod 21 hesaplanıyor → 1640: msub w8 = w9*21 - w8 → w8 = -w8 mod 21???
                # Aslında: w8 = (w25*2) & 0xffff, sonra (w8 % 21) hesaplanıyor
                tmp = ((w25 * 2) & 0xffff) % 21
                val = tmp + 0x41     # 'A' + tmp
                sb.append(str(w25) + chr(val))   # vsnprintf("%s%d" veya "%s%c") → aslında 1668: w5=w23 (char)
                # 1668: 2a1703e5 mov w5, w23 → char olarak kullanılıyor → "%s%c"
                # x0 = [x29,#-0x78] buffer, x4 = [x29,#-0x98] w25 string
                # yani: sb += w25_string + chr(val)
                # AMA 1658-166c: x3 = "%s%c" (0x1000+0xfe4 = 0x1fe4)
                # vsnprintf([x29,-0x78], 30, "%s%c", [x29,-0x98], w23)
                # x0 = [x29,#-0x78] → hedef buffer
                # x1 = [x29,#-0x78] → ??? bu garip
                pass
            elif r5 == 1:
                # 1754: w23 = w25 & 0xff
                # strcpy([x29,-0x98], [x29,-0x78]) — kaynak hedef karışık
                # w5 = w23 % 10       (0x1768-1774)
                # sb += "%s%c"(w25_string, w23%10)
                pass
            else:
                # atla (0x1670'a git)
                pass
        else:   # even
            # 168c: w8 = w25&0xff, w9 = w8 * 0xAAAAAAAB >> ... → w8 % 6
            r6 = (w25 & 0xff) % 6
            if r6 == 2:
                # 1710: w8 = w27 & 0xffff, w8 % 21 → 1728 msub → w8 = (w27&0xffff) % 21
                # 1738: strcpy, w23 = tmp
                # 173c: w8 = w23 + 0x41, sonra % 10
                # 174c: w5 = w8 % 10
                # sb += "%s%c"(w27_string, ((w27&0xffff)%21 + 0x41) % 10)
                pass
            elif r6 == 0:
                # 16e0: i % 3 hesapla
                r3 = (w25 & 0xff) % 3
                if r3 == 2:
                    # 179c: (i&0xff) % 50 → +0xf → * w12 (0) → & 0xff = 0
                    # → 162c: aynı %21 hesabı
                    pass
                elif r3 == 1:
                    # 178c: w8 = [x29,#-0xb4] + w25; w23 = w8 * w25; → 1758
                    pass
                else:
                    pass
        
        w25 += 1
        w20 += w21
        w27 += w22
        if w25 == 0x57:   # 87
            break
    
    return "".join(sb)

# Test: hedef string'i bul
def compute(original_input):
    sb = build_sb()
    s = original_input + sb
    h = 0x1865
    for ch in s.encode('utf-8'):
        h = (h * 0x1003F + ch + 0x93) & 0xFFFFFFFFFFFFFFF
    return h

target = 669769236503014553

candidates = [
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|",
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    "asddsa03|RabidSaint|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|",
    "M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|RabidSaint|asddsa03|",
    "RabidSaintasddsa03M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
]

for c in candidates:
    h = compute(c)
    print(f"{c!r:70s} -> {h}  {'✅ MATCH' if h == target else ''}")

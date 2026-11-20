M = (1 << 60) - 1
A = 0x1003F
H0 = 0x1865
OFF = 0x93

samples = [
    ("M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2", 669769236503014553),
    ("D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0", 870032125923870183),
    ("5L4kRTDy1YjYsOkfIU5u56gBXsecDmWj", 483570419808817042),
]

def h_input(prefix):
    h = H0
    for ch in prefix.encode():
        h = (h * A + ch + OFF) & M
    return h

def prefix_of(o):
    return f"RabidSaint|asddsa03|{o}|"

# Her L için, sb karakterlerini tersine çöz
# H = h_input * A^L + sum((c_i + OFF) * A^(L-1-i)) mod M
# Bilinmeyen: c_0, c_1, ..., c_{L-1}, her biri 0-255

# L=1: tek bilinmeyen
for L in range(1, 8):
    print(f"\n=== L = {L} ===")
    # Her örnek için sb'yi tersine çöz (ilk karakterden başla)
    # Sadece L=1, L=2, L=3 için manuel çözüm
    if L > 3:
        print(f"  (atlandı, sadece L<=3)")
        continue
    
    # Örnek 1 için tersine çözüm
    o, target = samples[0]
    hi = h_input(prefix_of(o))
    
    # Tersine: her adımda c_i = (h - h_prev*A - OFF) mod M, ama c_i < 256 olmalı
    # L=1: c_0 = (target - hi*A - OFF) mod M
    if L == 1:
        c0 = (target - (hi * A) - OFF) % (1 << 60)
        ok = c0 < 256
        print(f"  L=1: c0 = {c0} {'(<256 ✓)' if ok else '(>256 ✗)'}")
    
    # L=2: denklemi çöz: target = (hi*A*A + (c0+OFF)*A + (c1+OFF)) mod M
    # c0, c1 ∈ [0, 256). Brute force 256*256 = 65536
    if L == 2:
        print("  L=2: brute force 256^2...")
        sols = []
        for c0 in range(256):
            for c1 in range(256):
                h = (hi * A + c0 + OFF) & M
                h = (h * A + c1 + OFF) & M
                if h == target:
                    sols.append((c0, c1))
        if sols:
            print(f"  *** ÇÖZÜMLER: {sols} ***")
            for c0, c1 in sols:
                print(f"    sb = {chr(c0)}{chr(c1)!r}")
        else:
            print("  L=2: çözüm yok")
    
    # L=3: brute force 256^3 = 16 milyon (yavaş)
    if L == 3:
        print("  L=3: brute force 256^3 (yavaş, 30 sn)...")
        sols = []
        for c0 in range(256):
            h1 = (hi * A + c0 + OFF) & M
            for c1 in range(256):
                h2 = (h1 * A + c1 + OFF) & M
                # h2 = (target - (c2 + OFF)) mod M, yani c2 = (target - h2 - OFF) mod M
                c2 = (target - h2 - OFF) % (1 << 60)
                if c2 < 256:
                    # Doğrula
                    h3 = (h2 * A + c2 + OFF) & M
                    if h3 == target:
                        sols.append((c0, c1, c2))
        if sols:
            print(f"  *** ÇÖZÜMLER: {sols[:5]} ***")
        else:
            print("  L=3: çözüm yok")

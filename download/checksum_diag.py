samples = [
    ("M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2", 669769236503014553),
    ("D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0", 870032125923870183),
    ("5L4kRTDy1YjYsOkfIU5u56gBXsecDmWj", 483570419808817042),
    ("ekLfLwoiRQ175FwZSbBI8xhNMNXlyIC4", 957742125268963487),
    ("lCwOPruV3hABnecDFC6Dq4Y6VLBOdiLi", 876125326567448927),
    ("22z7UxuU0SBDtGD6SICdtUKuQ27na79o", 463690786358674815),
]

M60 = (1 << 60) - 1
M64 = (1 << 64) - 1
A = 0x1003F
H0 = 0x1865
OFF = 0x93

def compute_h_input(prefix, M):
    h = H0
    for ch in prefix.encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return h

def prefix_of(o):
    return f"RabidSaint|asddsa03|{o}|"

# Her iki mod için dene
for M, name in [(M60, "2^60-1"), (M64, "2^64-1")]:
    print(f"\n=== MOD = {name} ===")
    for L in range(25, 40):
        AL = pow(A, L, M+1)
        # 3 farklı çift için kontrol
        ok = True
        for i in range(len(samples)-1):
            h1 = compute_h_input(prefix_of(samples[i][0]), M)
            h2 = compute_h_input(prefix_of(samples[i+1][0]), M)
            H1 = samples[i][1]
            H2 = samples[i+1][1]
            lhs = (H1 - H2) % (M+1)
            rhs = ((h1 - h2) * AL) % (M+1)
            if lhs != rhs:
                ok = False
                break
        if ok:
            print(f"  *** MATCH: L={L} (tüm çiftler) ***")
        elif L == 31:
            print(f"  L={L}: son çift farkı var (normal)")

# Alternatif: belki A yanlış
print("\n=== Alternatif A değerleri (L=31) ===")
L = 31
for alt_A in [0x1003F, 0x10040, 0x1003F - 1, 0x3F, 0x1003F + 1]:
    AL = pow(alt_A, L, 1 << 60)
    h1 = 0x1865
    for ch in prefix_of(samples[0][0]).encode():
        h1 = (h1 * alt_A + ch + 0x93) & M60
    h2 = 0x1865
    for ch in prefix_of(samples[1][0]).encode():
        h2 = (h2 * alt_A + ch + 0x93) & M60
    lhs = (samples[0][1] - samples[1][1]) % (1 << 60)
    rhs = ((h1 - h2) * AL) % (1 << 60)
    print(f"  A={hex(alt_A)}: {lhs == rhs}")

# Alternatif: belki OFF farklı
print("\n=== Alternatif OFF değerleri (L=31, A=0x1003F) ===")
for alt_off in [0x93, 0x92, 0x94, 0, 0x41]:
    L = 31
    AL = pow(A, L, 1 << 60)
    h1 = 0x1865
    for ch in prefix_of(samples[0][0]).encode():
        h1 = (h1 * A + ch + alt_off) & M60
    h2 = 0x1865
    for ch in prefix_of(samples[1][0]).encode():
        h2 = (h2 * A + ch + alt_off) & M60
    lhs = (samples[0][1] - samples[1][1]) % (1 << 60)
    rhs = ((h1 - h2) * AL) % (1 << 60)
    print(f"  OFF={hex(alt_off)}: {lhs == rhs}")

# Alternatif: belki H0 farklı
print("\n=== Alternatif H0 değerleri (L=31) ===")
for alt_h0 in [0x1865, 0, 1, 0x1865-1, 0x1865+1]:
    L = 31
    AL = pow(A, L, 1 << 60)
    h1 = alt_h0
    for ch in prefix_of(samples[0][0]).encode():
        h1 = (h1 * A + ch + 0x93) & M60
    h2 = alt_h0
    for ch in prefix_of(samples[1][0]).encode():
        h2 = (h2 * A + ch + 0x93) & M60
    lhs = (samples[0][1] - samples[1][1]) % (1 << 60)
    rhs = ((h1 - h2) * AL) % (1 << 60)
    print(f"  H0={hex(alt_h0)}: {lhs == rhs}")

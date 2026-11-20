import itertools, string

M = (1 << 60) - 1
A = 0x1003F
H0 = 0x1865
OFF = 0x93
CHARS = string.ascii_uppercase + string.digits  # 36

samples = [
    ("M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2", 669769236503014553),
    ("D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0", 870032125923870183),
]

def hash_str(s):
    h = H0
    for ch in s.encode():
        h = (h * A + ch + OFF) & M
    return h

# Örnek 1 prefix
p1 = "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|"
target1 = 669769236503014553

# sb'yi brute force: 1-8 karakter, 36 alfabe
print("Brute force sb (1-6 char)...")
found = []
for L in range(1, 7):
    count = 0
    for combo in itertools.product(CHARS, repeat=L):
        sb = ''.join(combo)
        if hash_str(p1 + sb) == target1:
            print(f"  *** FOUND: sb={sb!r} (L={L}) ***")
            found.append(sb)
        count += 1
        if count % 1000000 == 0:
            print(f"    L={L}: {count} denendi...")
    print(f"  L={L}: toplam {count} denendi, {len(found)} bulundu")

if not found:
    print("\nHiç bulunamadı. sb daha uzun veya farklı alfabe.")

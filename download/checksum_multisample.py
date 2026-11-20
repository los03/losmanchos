# Aynı oturumdan toplanan örnekler
samples = [
    ("M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2", 669769236503014553),
    ("D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0", 870032125923870183),
    ("5L4kRTDy1YjYsOkfIU5u56gBXsecDmWj", 483570419808817042),
    ("ekLfLwoiRQ175FwZSbBI8xhNMNXlyIC4", 957742125268963487),
    ("lCwOPruV3hABnecDFC6Dq4Y6VLBOdiLi", 876125326567448927),
    ("22z7UxuU0SBDtGD6SICdtUKuQ27na79o", 463690786358674815),
    ("aQHdzOV1gD7nTW7986j0pAgBrqPMkrSV", 279028555914089700),
    ("D0J3XfjqBrwBXM9vtJ8raRtug3KoujcX", 54929375343490620),
    ("TFJzpHlaiGRqDM8oABwBng3bVA1srx7P", 137916367261843651),
    ("yNrti5S9ERt18s9eegx3gMmRmdZJmnPJ", 237263705545570443),
    ("oQpz1CFrICrfyuiKzuMkiJrmlbxsNR7W", 962077075354439983),
    ("jr874kQIFP6U16fM2vJbemAEzdGhNiOJ", 851815035886409947),
]

M = (1 << 60) - 1  # 2^60 - 1
A = 0x1003F
H0 = 0x1865
OFF = 0x93

def compute_checksum(s):
    h = H0
    for ch in s.encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return h

def find_sb_candidate(prefix, target, sb_candidates):
    """Verilen sb adaylarıyla hash hesapla"""
    for sb in sb_candidates:
        if compute_checksum(prefix + sb) == target:
            return sb
    return None

# Örnek 1: "RabidSaint|asddsa03|M7Di...|"
prefix1 = "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|"
target1 = 669769236503014553

# sb olasılıkları: 30 char, [A-Z0-9] — ama algoritmayı bildiğimiz için
# sb'nin sabit olması gerekli. Test için eski Python sb'miz:
old_sb_flag0 = '1ACUGMR1BD8OP1LAGGI1SUFDJC1TA2U'
old_sb_flag1 = '1ACSGMJ1BD9AP1MASGD1SUPDJG1TA7S'

print(f"Test 1 (flag0, len={len(old_sb_flag0)}):", compute_checksum(prefix1 + old_sb_flag0))
print(f"Test 1 (flag1, len={len(old_sb_flag1)}):", compute_checksum(prefix1 + old_sb_flag1))
print(f"Hedef:                                 {target1}")
print()

# Fark analizi: H1 - H2'yi incele
# H = hash(p + sb), p = input öneki (sb'den önce)
# H1 = hash(p1 + sb), H2 = hash(p2 + sb)
# Fark: input'un karakterleri farklı ama sb aynı

# Eğer sb'yi bilmiyorsak, ama tüm inputları biliyorsak:
# sb uzunluğu L olsun. sb = c_1 c_2 ... c_L
# h_input = hash(p) biliniyor (sb olmadan)
# Sonra sb karakterlerini ekleyerek H elde ediyoruz.

# h_input'u hesapla (sb olmadan)
def compute_h_input(prefix):
    h = H0
    for ch in prefix.encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return h

print("sb olmadan hash değerleri:")
for i, (o, ck) in enumerate(samples[:3]):
    p = f"RabidSaint|asddsa03|{o}|"
    hi = compute_h_input(p)
    print(f"  Örnek {i+1}: h_input={hi}, hedef={ck}")
print()

# İlişki: H = ((h_input * A^L) + sum_{i=1..L} (c_i + OFF) * A^(L-i)) mod M
#   = (h_input * A^L + S) mod M
# S = sum (c_i + OFF) * A^(L-i), L bilinmiyor
# Bu, doğrusal bir denklem: H = h_input * A^L + S
# S sabit (sb'ye bağlı, input'a değil)

# İki örnek:
# H1 = h1 * A^L + S
# H2 = h2 * A^L + S
# H1 - H2 = (h1 - h2) * A^L mod M

# L için deneme yap
print("L (sb uzunluğu) için deneme:")
for L in range(20, 45):
    AL = pow(A, L, 1 << 60)
    # İlk iki örnek
    h1 = compute_h_input(f"RabidSaint|asddsa03|{samples[0][0]}|")
    h2 = compute_h_input(f"RabidSaint|asddsa03|{samples[1][0]}|")
    H1 = samples[0][1]
    H2 = samples[1][1]
    # (H1 - H2) mod M == (h1 - h2) * A^L mod M  olmalı
    lhs = (H1 - H2) % (1 << 60)
    rhs = ((h1 - h2) * AL) % (1 << 60)
    match = " <-- MATCH" if lhs == rhs else ""
    if L < 32 or match:
        print(f"  L={L}: lhs={lhs}, rhs={rhs}{match}")

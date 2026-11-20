from z3 import *

M = 1 << 60
A = 0x1003F
OFF = 0x93
L = 38

samples = [
    ("M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2", 669769236503014553),
    ("D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0", 870032125923870183),
    ("5L4kRTDy1YjYsOkfIU5u56gBXsecDmWj", 483570419808817042),
    ("ekLfLwoiRQ175FwZSbBI8xhNMNXlyIC4", 957742125268963487),
]

# sb: 38 byte, her biri 48-57 veya 65-90 (rakam veya büyük harf)
sb = [BitVec(f'c_{i}', 32) for i in range(L)]

s = Solver()
for i in range(L):
    s.add(Or(
        And(sb[i] >= 48, sb[i] <= 57),   # '0'..'9'
        And(sb[i] >= 65, sb[i] <= 90),   # 'A'..'Z'
    ))

for prefix, target in samples:
    h = BitVecVal(0x1865, 64)
    for ch in prefix.encode():
        h = (h * A + ch + OFF) & BitVecVal(M-1, 64)
    for i in range(L):
        h = (h * A + sb[i] + OFF) & BitVecVal(M-1, 64)
    s.add(h == BitVecVal(target, 64))

print("Çözülüyor...")
if s.check() == sat:
    m = s.model()
    result = bytes([m[sb[i]].as_long() for i in range(L)])
    print(f"sb = {result!r}")
else:
    print("Çözüm yok (UNSAT)")

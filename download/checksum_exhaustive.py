fails = [
    ("D3vzDsRFWOVOqicod9ByRSgVaz3l2Rc0", 870032125923870183),
    ("5L4kRTDy1YjYsOkfIU5u56gBXsecDmWj", 483570419808817042),
]

SBS = {
    "flag0": "15CUD4R1B30O11LAG0I18UFM7C1T5",
    "flag1": "15CSD8J1B15A41MAS7D10UPM3G1T5",
}

def hash_str(s):
    A = 0x1003F
    OFF = 0x93
    M = (1 << 60) - 1
    h = 0x1865
    for ch in s.encode():
        h = (h * A + ch + OFF) & M
    return h

def checksum(sb, s):
    return hash_str(s + sb)

nick, pw = "RabidSaint", "asddsa03"

# Tüm olası formatlar
def build_candidates(o):
    vals = [nick, pw, o]
    cands = []
    for perm in [
        (nick, pw, o), (nick, o, pw), (pw, nick, o), (pw, o, nick), (o, nick, pw), (o, pw, nick),
    ]:
        for sep in ["|", "", ",", "&", ":", ";"]:
            for trailing in ["", sep]:
                s = sep.join(perm) + trailing
                cands.append(s)
    return cands

for o, expected in fails:
    print(f"\n=== o={o} beklenen={expected} ===")
    cands = build_candidates(o)
    found = False
    for flag_name, sb in SBS.items():
        for s in cands:
            got = checksum(sb, s)
            if got == expected:
                print(f"  *** MATCH: {flag_name} s={s!r} ***")
                found = True
    if not found:
        print(f"  {len(cands)*len(SBS)} kombinasyon denendi, MATCH yok")

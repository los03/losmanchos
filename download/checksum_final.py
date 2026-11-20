def checksum(nick, password, o):
    A = 0x1003F
    OFF = 0x93
    M = (1 << 60) - 1
    s = f"{nick}|{o}|{password}|"
    sb = "15CSD8J1B15A41MAS7D10UPM3G1T5"
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

# 12 örnek doğrulama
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

ok = 0
for o, expected in samples:
    got = int(checksum("RabidSaint", "asddsa03", o))
    match = got == expected
    if match:
        ok += 1
    print(f"o={o[:20]}... -> {got}  {'OK' if match else 'FAIL exp=' + str(expected)}")

print(f"\n{ok}/{len(samples)} MATCH")

NICK = "RabidSaint"
PASSWORD = "asddsa03"
O = "iVNEOsXfr6N3vTwwxRGXqbK0BldrM8Vu"
S = "bipolar"
TARGET = 469012000991373322

def hash_str(s):
    A = 0x1003F
    OFF = 0x93
    M = (1 << 60) - 1
    h = 0x1865
    for ch in s.encode():
        h = (h * A + ch + OFF) & M
    return h

SB = "15CSD8J1B15A41MAS7D10UPM3G1T5"

def checksum(s):
    return hash_str(s + SB)

import itertools
elems = {"s": S, "nick": NICK, "pw": PASSWORD, "o": O}

found = None
# 4 elemanlı tüm permütasyonlar
for perm in itertools.permutations(["s", "nick", "pw", "o"]):
    s = "|".join(elems[p] for p in perm) + "|"
    ck = checksum(s)
    if ck == TARGET:
        print(f"*** MATCH: {'/'.join(perm)} ***")
        print(f"    str = {s!r}")
        found = s

# 3 elemanlı (s olmadan)
if not found:
    for perm in itertools.permutations(["nick", "pw", "o"]):
        s = "|".join(elems[p] for p in perm) + "|"
        ck = checksum(s)
        if ck == TARGET:
            print(f"*** MATCH (s yok): {'/'.join(perm)} ***")
            print(f"    str = {s!r}")
            found = s

# Sonda | olmadan
if not found:
    for perm in itertools.permutations(["s", "nick", "pw", "o"]):
        s = "|".join(elems[p] for p in perm)
        ck = checksum(s)
        if ck == TARGET:
            print(f"*** MATCH (sonda | yok): {'/'.join(perm)} ***")
            print(f"    str = {s!r}")
            found = s

# Farklı separator
if not found:
    for sep in ["", ",", "&", ":", ";", "\n"]:
        for perm in itertools.permutations(["s", "nick", "pw", "o"]):
            s = sep.join(elems[p] for p in perm)
            ck = checksum(s)
            if ck == TARGET:
                print(f"*** MATCH (sep={sep!r}): {'/'.join(perm)} ***")
                print(f"    str = {s!r}")
                found = s

if not found:
    print("MATCH yok")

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

for o, expected in fails:
    print(f"\n=== o={o} beklenen={expected} ===")
    candidates = [
        ("nick|o|pw|", f"{nick}|{o}|{pw}|"),
        ("nick|pw|o|", f"{nick}|{pw}|{o}|"),
        ("o|nick|pw|", f"{o}|{nick}|{pw}|"),
        ("o|pw|nick|", f"{o}|{pw}|{nick}|"),
        ("pw|nick|o|", f"{pw}|{nick}|{o}|"),
        ("pw|o|nick|", f"{pw}|{o}|{nick}|"),
        ("nick|o|pw", f"{nick}|{o}|{pw}"),
        ("nick|pw|o", f"{nick}|{pw}|{o}"),
        ("o|nick|pw", f"{o}|{nick}|{pw}"),
        ("nickpw|o|", f"{nick}{pw}|{o}|"),
    ]
    for flag_name, sb in SBS.items():
        for order_name, s in candidates:
            got = checksum(sb, s)
            mark = " *** MATCH ***" if got == expected else ""
            if mark or order_name == "nick|o|pw|":
                print(f"  {flag_name} {order_name:15s} -> {got}{mark}")

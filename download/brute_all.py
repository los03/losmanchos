import subprocess, itertools

target = 669769236503014553
nick = "RabidSaint"
pw = "asddsa03"
o = "M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2"

seps = ["|", "", ",", "&", ":", ";", "| ", " |"]
variants = []

# Sıralı permütasyonlar ve separator'lar
for perm in itertools.permutations([nick, pw, o]):
    for sep in seps:
        # Sadece separator ile birleştir
        s = sep.join(perm)
        variants.append(s)
        # Sondaki ayraç
        variants.append(s + sep)
        # Baştaki ayraç
        variants.append(sep + s)

# nick|pw|o| özel
variants.append(f"{nick}|{pw}|{o}|")
variants.append(f"{nick}|{pw}|{o}")
variants.append(f"{nick}|{pw}|{o}||")

found = []
for v in variants:
    for bin in ["/data/data/com.termux/files/home/jni_test"]:
        r = subprocess.run([bin, v], capture_output=True, text=True, timeout=10)
        for line in r.stdout.split("\n"):
            if line.startswith("Second result:"):
                result = int(line.split(":")[1].strip())
                if result == target:
                    print(f"*** MATCH: {v!r} (len={len(v)}) ***")
                    found.append(v)
                break

if not found:
    print(f"{len(variants)} varyant denendi, MATCH yok")

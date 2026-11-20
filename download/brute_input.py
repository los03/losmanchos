import subprocess

target = 669769236503014553

candidates = [
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|",
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    "asddsa03|RabidSaint|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|",
    "M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|RabidSaint|asddsa03|",
    "RabidSaint,asddsa03,M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    "RabidSaint&asddsa03&M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    "RabidSaintasddsa03M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2",
    "M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2asddsa03RabidSaint",
    "asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|RabidSaint|",
    "M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|asddsa03|RabidSaint|",
    # belki extra param'lar
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|override_country=",
    "RabidSaint|asddsa03|M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2|mode=",
]

for c in candidates:
    r = subprocess.run(["/data/data/com.termux/files/home/jni_test", c], capture_output=True, text=True)
    # İkinci result'ı al
    lines = r.stdout.strip().split("\n")
    second = None
    for line in lines:
        if line.startswith("Second result:"):
            second = int(line.split(":")[1].strip())
    mark = " <-- MATCH" if second == target else ""
    print(f"{c!r:80s} -> {second}{mark}")

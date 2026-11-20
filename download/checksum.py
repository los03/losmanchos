def checksum(nick, password, o):
    """
    Connected2.me /b/shuffle checksum uretici.
    nick, password, o -> 18 haneli checksum string
    """
    A = 0x1003F
    OFF = 0x93
    M = (1 << 60) - 1
    sb = "15CSD8J1B15A41MAS7D10UPM3G1T5"
    s = f"{nick}|{o}|{password}|"
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)


def generate_o():
    import random, string
    alphabet = string.ascii_lowercase + string.ascii_uppercase + string.digits
    return ''.join(random.choices(alphabet, k=32))


if __name__ == "__main__":
    nick, pw = "RabidSaint", "asddsa03"
    o = generate_o()
    print(f"o = {o}")
    print(f"checksum = {checksum(nick, pw, o)}")

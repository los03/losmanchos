#!/usr/bin/env python3
import secrets
import hashlib

def generate_anon_password():
    """200-bit rastgele sayı → base32 string (Java BigInteger.toString(32) gibi)"""
    n = secrets.randbits(200)
    if n == 0:
        n = 1
    # Java'nın BigInteger.toString(32) formatı: 0-9a-v (32 karakter)
    chars = "0123456789abcdefghijklmnopqrstuv"
    result = ""
    while n > 0:
        result = chars[n % 32] + result
        n //= 32
    return result

def sha256_hex(s):
    """SHA256 hex string (Java'daki f() ile aynı)"""
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def generate_anon_nick(password):
    """anon- + SHA256(password).substring(0, 15)"""
    return "anon-" + sha256_hex(password)[:15]

if __name__ == "__main__":
    pw = generate_anon_password()
    nick = generate_anon_nick(pw)
    print(f"anon_password = {pw}")
    print(f"anon_nick     = {nick}")
    print(f"password_len  = {len(pw)}")
    print(f"nick_len      = {len(nick)}")

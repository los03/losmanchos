#!/usr/bin/env python3
import hashlib
import sys

def verify_anon(nick, password):
    expected = "anon-" + hashlib.sha256(password.encode()).hexdigest()[:15]
    return expected == nick

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Kullanım: python3 c2m_anon_verify.py <anon-nick> <password>")
        sys.exit(1)
    
    nick = sys.argv[1]
    pw = sys.argv[2]
    
    if verify_anon(nick, pw):
        print(f"✅ Geçerli: {nick} ← SHA256({pw[:10]}...)[:15]")
    else:
        expected = "anon-" + hashlib.sha256(pw.encode()).hexdigest()[:15]
        print(f"❌ Geçersiz")
        print(f"   Beklenen nick: {expected}")
        print(f"   Verilen nick:  {nick}")

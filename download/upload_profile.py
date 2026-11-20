#!/usr/bin/env python3
# C2ME - profil fotografi yukle
import secrets, hashlib, random, string, urllib.request, json, os, sys

def ck(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1; sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
    return str(h)

def go(): return ''.join(random.choices(string.ascii_letters+string.digits,k=32))

UA = "Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)"
NICK = "baydarknox"
PW = "asddsa03"

def get_presigned(ext):
    o = go()
    c = ck(f"{ext}|{NICK}|{o}|{PW}|")
    url = f"https://api.c2me.cc/b/get_presigned_url?extension={ext}&nick={NICK}&password={PW}&o={o}&checksum={c}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

def s3_upload(file_path, fields):
    boundary = "----c2m" + go()
    url = fields["presigned_url"]["url"]
    f = fields["presigned_url"]["fields"]
    
    parts = []
    for k, v in f.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n')
    
    with open(file_path, "rb") as fh:
        data = fh.read()
    
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="image"\r\nContent-Type: image/jpeg\r\n\r\n')
    body = "".join(parts).encode() + data + f'\r\n--{boundary}--\r\n'.encode()
    
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code

def upload_profile_picture(file_path):
    print(f"[1] Presigned URL aliniyor...")
    resp = get_presigned(".jpg")
    if resp.get("status") != "OK":
        print(f"    FAIL: {resp}")
        return None
    
    fname = resp["fields"]["file_name"]
    print(f"    file_name: {fname}")
    
    print(f"[2] S3'e yukleniyor ({os.path.getsize(file_path)} byte)...")
    status = s3_upload(file_path, resp["fields"])
    print(f"    HTTP: {status}")
    
    if status != 204:
        print(f"    FAIL: S3 upload basarisiz")
        return None
    
    print(f"[3] Profil fotografi ayarlaniyor...")
    o = go()
    c = ck(f"{fname}|{NICK}|{o}|{PW}|")
    url = f"https://api.c2me.cc/b/presigned_upload_user_picture?filename={fname}&nick={NICK}&password={PW}&o={o}&checksum={c}"
    req = urllib.request.Request(url, method="POST", headers={
        "User-Agent": UA, "content-length": "0"
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode())
            print(f"    HTTP: {r.status}")
            print(f"    Cevap: {json.dumps(data, indent=2, ensure_ascii=False)[:1000]}")
            return data
    except urllib.error.HTTPError as e:
        print(f"    HTTP: {e.code}")
        print(f"    Cevap: {e.read().decode()[:500]}")
        return None

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanim: python3 upload_profile.py /yol/foto.jpg")
        sys.exit(1)
    upload_profile_picture(sys.argv[1])

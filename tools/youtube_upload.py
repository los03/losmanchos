"""Uretilen videoyu YouTube'a otomatik yukle (YouTube Data API v3, saf `requests`).

Termux'ta ek paket gerekmez. Kullanim:
  python -m tools.youtube_upload auth                      # TEK SEFER: Client ID/secret'i sorar (yapistir), sonra kod gir, yetki ver
  python -m tools.youtube_upload auth yeni                 # Client ID/secret'i yeniden sor
  python -m tools.youtube_upload upload video.mp4 [video.txt]
  python -m tools.youtube_upload bekleyen [klasor]         # yuklenmemis mp4'leri sirayla yukle

Dosyalar (state/ git'e girmez):
  state/yt_client.json  {"client_id": "...", "client_secret": "..."}   (Google Cloud > "TV ve sinirli girisli cihazlar")
  state/yt_token.json   {"refresh_token": "..."}                       (auth yazar)
  state/yt_uploaded.jsonl  yuklenenlerin kaydi (cift yuklemeyi onler)

Baslik/aciklama/etiket: `python -m tools.beyin_demo --info <senaryo>` ciktisi (.txt):
  satir 1 = baslik, son satir '#etiket ...' = etiketler, aradaki = aciklama.
Gizlilik: LOS_YT_PRIVACY=private|unlisted|public (varsayilan private).
Kota: videos.insert = 1600 birim, gunluk varsayilan 10000 => ~6 video/gun; asilirsa yukleme durur,
dosya diskte kalir, ertesi gun `bekleyen` ile tamamlanir.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

STATE = Path(os.environ.get("LOS_STATE", "state"))
CLIENT_F = STATE / "yt_client.json"
TOKEN_F = STATE / "yt_token.json"
LOG_F = STATE / "yt_uploaded.jsonl"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DEVICE_URL = "https://oauth2.googleapis.com/device/code"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
CATEGORY = "28"  # Science & Technology


class QuotaExceeded(RuntimeError):
    pass


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def parse_meta(txt: str) -> dict:
    """beyin_demo --info ciktisindan baslik/aciklama/etiket cikar."""
    lines = [ln.rstrip() for ln in txt.strip().splitlines()]
    if not lines:
        raise ValueError("bos meta")
    title = lines[0].strip()[:100]
    tags: list[str] = []
    body = lines[1:]
    if body and body[-1].lstrip().startswith("#"):
        tags = [t.lstrip("#") for t in body[-1].split() if t.startswith("#")]
    desc = "\n".join(body).strip()[:5000]
    return {"title": title, "description": desc, "tags": tags}


def access_token(client: dict, refresh: str) -> str:
    r = requests.post(TOKEN_URL, data={
        "client_id": client["client_id"], "client_secret": client["client_secret"],
        "refresh_token": refresh, "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def upload(mp4: str, meta: dict, privacy: str | None = None, *, _sleep=time.sleep) -> str:
    """Resumable yukleme; video id doner. Kota bitince QuotaExceeded."""
    client, tok = _load(CLIENT_F), _load(TOKEN_F)
    at = access_token(client, tok["refresh_token"])
    size = os.path.getsize(mp4)
    body = {
        "snippet": {"title": meta["title"], "description": meta["description"],
                    "tags": meta["tags"], "categoryId": CATEGORY},
        "status": {"privacyStatus": privacy or os.environ.get("LOS_YT_PRIVACY", "private"),
                   "selfDeclaredMadeForKids": False},
    }
    h = {"Authorization": f"Bearer {at}", "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}
    r = requests.post(UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status"},
                      headers=h, data=json.dumps(body), timeout=60)
    _check(r)
    loc = r.headers["Location"]
    for attempt in range(4):  # ag sik koparsa: ayni oturum URL'ine bastan PUT
        try:
            with open(mp4, "rb") as f:
                r = requests.put(loc, data=f, headers={"Content-Type": "video/mp4",
                                                       "Content-Length": str(size)}, timeout=600)
            if r.status_code >= 500:
                raise requests.ConnectionError(f"HTTP {r.status_code}")
            _check(r)
            return r.json()["id"]
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 3:
                raise
            _sleep(5 * (attempt + 1))
    raise RuntimeError("yukleme tamamlanamadi")


def _check(r) -> None:
    if r.status_code < 400:
        return
    if r.status_code == 403 and "quota" in r.text.lower():
        raise QuotaExceeded("YouTube gunluk kota doldu (yarin `bekleyen` ile devam)")
    raise RuntimeError(f"YouTube {r.status_code}: {r.text[:300]}")


def _done() -> set[str]:
    if not LOG_F.exists():
        return set()
    return {json.loads(x)["file"] for x in LOG_F.read_text().splitlines() if x.strip()}


def _record(mp4: str, vid: str) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    with open(LOG_F, "a", encoding="utf-8") as f:
        f.write(json.dumps({"file": os.path.basename(mp4), "id": vid, "ts": int(time.time())}) + "\n")


def upload_file(mp4: str, txt: str | None = None) -> str | None:
    if os.path.basename(mp4) in _done():
        print(f"zaten yuklendi: {mp4}")
        return None
    txt = txt or str(Path(mp4).with_suffix(".txt"))
    meta = parse_meta(Path(txt).read_text(encoding="utf-8"))
    vid = upload(mp4, meta)
    _record(mp4, vid)
    print(f"YouTube'a yuklendi: https://youtu.be/{vid}  [{meta['title']}]")
    return vid


def ask_client(yeni: bool = False, _input=input) -> None:
    """Client ID/secret yoksa (veya `auth yeni`) bir kez sor, state/yt_client.json'a yaz."""
    if CLIENT_F.exists() and not yeni:
        return
    print("Google Cloud > Credentials'tan kopyala, buraya yapistir:")
    cid = _input("Client ID: ").strip()
    sec = _input("Client secret: ").strip()
    if not cid or not sec:
        raise SystemExit("Client ID ve secret bos olamaz")
    STATE.mkdir(parents=True, exist_ok=True)
    CLIENT_F.write_text(json.dumps({"client_id": cid, "client_secret": sec}))
    os.chmod(CLIENT_F, 0o600)
    print("Kaydedildi: state/yt_client.json")


def auth(_sleep=time.sleep, yeni: bool = False) -> None:
    """Cihaz akisi: telefonda kodu gir, yetkiyi ver; refresh_token state/'e yazilir."""
    ask_client(yeni)
    client = _load(CLIENT_F)
    r = requests.post(DEVICE_URL, data={"client_id": client["client_id"], "scope": SCOPE}, timeout=30)
    r.raise_for_status()
    d = r.json()
    print(f"\n1) Ac: {d['verification_url']}\n2) Kod: {d['user_code']}\n(bekleniyor...)")
    end = time.time() + d.get("expires_in", 600)
    while time.time() < end:
        _sleep(d.get("interval", 5))
        t = requests.post(TOKEN_URL, data={
            "client_id": client["client_id"], "client_secret": client["client_secret"],
            "device_code": d["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}, timeout=30).json()
        if "refresh_token" in t:
            STATE.mkdir(parents=True, exist_ok=True)
            TOKEN_F.write_text(json.dumps({"refresh_token": t["refresh_token"]}))
            os.chmod(TOKEN_F, 0o600)
            print("Yetki tamam: state/yt_token.json")
            return
        if t.get("error") not in ("authorization_pending", "slow_down"):
            raise SystemExit(f"yetki hatasi: {t}")
    raise SystemExit("kod suresi doldu, `auth`'u tekrar calistir")


def pending(folder: str) -> list[str]:
    done = _done()
    return sorted(str(p) for p in Path(folder).glob("*.mp4")
                  if p.name not in done and p.with_suffix(".txt").exists())


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    try:
        if cmd == "auth":
            auth(yeni=len(argv) > 1 and argv[1] == "yeni")
        elif cmd == "upload" and len(argv) >= 2:
            upload_file(argv[1], argv[2] if len(argv) > 2 else None)
        elif cmd == "bekleyen":
            for f in pending(argv[1] if len(argv) > 1 else os.path.expanduser("~/storage/downloads/video")):
                upload_file(f)
        else:
            print(__doc__)
            return 2
    except QuotaExceeded as e:
        print(f"DURDU: {e}")
        return 3
    except Exception as e:  # video.sh akisi yukleme hatasiyla kirilmasin
        print(f"YouTube yukleme hatasi: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

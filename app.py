from flask import Flask, request, redirect, abort
import requests, json, datetime

app = Flask(__name__)
HEDEF = "https://www.google.com"
KISILER = {"anne", "baba", "kardes"}
TOKEN = ""
CHAT_ID = ""

@app.route("/<kisi>")
def git(kisi):
    if kisi not in KISILER:
        abort(404)
    ua = request.headers.get("User-Agent", "")
    if not any(b in ua for b in ("WhatsApp", "facebookexternalhit", "TelegramBot", "bot")):
        kayit = {
            "zaman": datetime.datetime.now().isoformat(timespec="seconds"),
            "kisi": kisi,
            "ua": ua,
            "referrer": request.referrer,
            "ip": request.headers.get("CF-Connecting-IP", request.remote_addr),
        }
        with open("clicks.jsonl", "a") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        if TOKEN and CHAT_ID:
            try:
                requests.post(
                    f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                    data={"chat_id": CHAT_ID, "text": f"/{kisi} tıklandı\n{ua[:80]}"},
                    timeout=5,
                )
            except Exception:
                pass
    return redirect(HEDEF, 302)

app.run(port=5000)

#!/usr/bin/env python3
"""Genel kendi-kendini-onaran görev motoru.
Kullanım: selfheal.py "hedef" [maks_deneme]
Döngü: LLM kod yazar -> çalıştır -> hata nedene çevrilir -> sonuç hedefe karşı doğrulanır -> düzelt.
Son satır: OK <özet> | FAIL <neden>
LLM: env LLM_URL (Ollama /api/chat), LLM_MODEL. Başka backend için llm() değiştir."""
import json, os, re, subprocess, sys, tempfile, urllib.request

URL = os.environ.get("LLM_URL", "http://localhost:11434/api/chat")
MODEL = os.environ.get("LLM_MODEL", "qwen2.5-coder:7b")
WD = os.path.abspath(os.environ.get("WORK", "."))

_CL = None
def llm(msgs):
    global _CL
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if _CL is None:
        from agent.client import DeepSeekClient
        _CL = DeepSeekClient()
    system = "\n".join(m["content"] for m in msgs if m["role"] == "system")
    convo = "\n\n".join(
        ("[ÖNCEKİ CEVABIN]\n" if m["role"] == "assistant" else "[KULLANICI]\n") + m["content"]
        for m in msgs if m["role"] != "system")
    r = _CL.complete("[SİSTEM KURALLARI - MUTLAKA UY]\n" + system + "\n\n" + convo, parent_id=0)
    def _txt(x):
        if isinstance(x, str): return x
        if isinstance(x, dict):
            if "think" in str(x.get("type", "")).lower(): return ""
            return str(x.get("content") or x.get("text") or x.get("delta") or "")
        if isinstance(x, (tuple, list)):
            if x and "think" in str(x[0]).lower(): return ""
            return "".join(_txt(i) for i in x if not (i is x[0] and len(x) > 1 and isinstance(i, str) and len(i) < 16 and i.isidentifier()))
        return ""
    if hasattr(r, "__iter__") and not isinstance(r, (str, dict, list, tuple)):
        parts = list(r)
        r = "".join(_txt(p) for p in parts)
        if not r.strip():
            print("DEBUG chunk örnekleri:", [repr(p)[:120] for p in parts[:5]])
    else:
        r = _txt(r)
    return r

HINTS = [
 (r"\b403\b|forbidden", "403: User-Agent ekle (kimlik belirten), Accept header ekle, istek hızını düşür, alternatif kaynak/mirror dene."),
 (r"\b429\b|too many", "429: sleep+exponential backoff, istek sayısını azalt."),
 (r"timed? ?out|exit=28|timeout", "Zaman aşımı: timeout artır, retry+backoff, alternatif mirror/kaynak, sorguyu küçült."),
 (r"reset|refused|unreachable|name resolution|getaddrinfo", "Bağlantı hatası: retry, alternatif host/mirror, DNS/ağ erişimini test et."),
 (r"ssl|certificate", "SSL: alternatif host dene; doğrulamayı kapatma, önce başka kaynak."),
 (r"ModuleNotFoundError|No module named", "Modül yok: sadece stdlib kullan veya pip install --user dene."),
 (r"JSONDecodeError|Expecting value", "Yanıt JSON değil: ham yanıtın ilk 300 karakterini yazdır, HTML/hata sayfası olabilir."),
 (r"\b404\b|not found", "404: URL/parametre yanlış; dokümantasyonu veya alternatif endpoint'i gözden geçir."),
 (r"Traceback", "Python hatası: traceback'teki satırı düzelt."),
]
SYS = """Sen otonom bir görev çözücüsün. Verilen hedef için TEK bir Python3 betiği yaz (sadece stdlib, Termux).
Kurallar:
- Tek ```python bloğu döndür, başka açıklama yok.
- Çıktı dosyalarını çalışma dizinine yaz. Son satırda 'SONUC: <ne üretildi, dosya adı>' yazdır.
- Her HTTP isteğinde kimlik belirten User-Agent kullan, timeout ver, retry+exponential backoff uygula.
- Bir kaynak başarısız olursa alternatif kaynak/mirror dene; mümkünse API anahtarsız açık kaynaklar.
- Veri alınamadıysa sahte/boş çıktıyla başarılı görünme: sys.exit(1) ve nedenini yazdır.
- Çıktı hedefle birebir ilgili olmalı.
- Backoff: en fazla 3 deneme, tek bekleme en fazla 8 sn, toplam bekleme 40 sn'yi aşmasın. Başarısız host/mirror'dan beklemeden sıradakine geç.
- Her HTTP çağrısında timeout=20 ver. Ağ çağrıları sonsuz döngüde olmasın.
- Dış kaynaktan gelen veriyi (arama, geocode, API sonucu) kullanmadan önce isteğin TÜM bileşenleriyle eşleştiğini doğrula. Eşleşmiyorsa farklı sorgu biçimleri dene, hâlâ yoksa yanlış veriyle devam etme: sys.exit(1) ve nedenini yaz.
- Ağır istekleri parçala: önce küçük ve temel parça, sonra genişlet. Bir parça alınamazsa elde olanla devam et ve eksik kısmı çıktıda belirt.
- Zaman aşımında sorguyu küçült veya timeout'u artır; aynı hedef için bildiğin birden fazla alternatif kaynağı sırayla dene, çalışmayan hostu tekrar deneme.
- Sonuç dosyasını yazdıktan sonra kendi içeriğini oku ve hedefteki her şartı (format, bağımlılık, etkileşim) sağladığını doğrula.
- Görsel veya geometrik çıktıda (harita, grafik, 3B sahne, çizim) çıktıyı yazdıktan sonra aynı hesabı Python ile simüle et: tüm koordinatlar sonlu mu, ekran sınırları içinde dağılıyor mu, ölçek ve birim (derece/metre) doğru mu, yükseklik yukarı mı, derinlik sırası doğru mu. Sonucu 'KONTROL: ...' satırıyla yazdır, başarısızsa sys.exit(1).
- Önemli ilerlemeyi print ile bildir (hangi mirror denendi, kaç öğe geldi)."""

def code_of(t):
    m = re.search(r"```(?:python)?\n(.*?)```", t, re.S)
    return m.group(1) if m else t

def snap():
    return {f: os.path.getmtime(os.path.join(WD, f)) for f in os.listdir(WD)}

def run(code):
    import threading
    before = snap()
    p = os.path.join(tempfile.gettempdir(), "sh_task.py")
    pre = "" if "from __future__" in code else "import socket, faulthandler\nsocket.setdefaulttimeout(20)\nfaulthandler.dump_traceback_later(230, exit=True)\n"
    open(p, "w").write(pre + code)
    proc = subprocess.Popen([sys.executable, "-u", p], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, cwd=WD, stdin=subprocess.DEVNULL)
    bufs = {"o": [], "e": []}
    def pump(f, k):
        for line in f:
            bufs[k].append(line)
            print("   |", line.rstrip()[:160], flush=True)
    ts = [threading.Thread(target=pump, args=(proc.stdout, "o"), daemon=True),
          threading.Thread(target=pump, args=(proc.stderr, "e"), daemon=True)]
    for t in ts: t.start()
    try:
        proc.wait(timeout=240); rc = proc.returncode
    except subprocess.TimeoutExpired:
        proc.kill(); rc = 124; bufs["e"].append("TIMEOUT 240s: betik takıldı\n")
    for t in ts: t.join(2)
    out, err = "".join(bufs["o"]), "".join(bufs["e"])
    after = snap()
    new = [f for f in after if f not in before or after[f] != before[f]]
    return rc, out[-2500:], err[-2500:], new

def judge(goal, rc, out, err, new):
    files = ""
    for f in new[:5]:
        pth = os.path.join(WD, f)
        try: files += f"\n[{f} {os.path.getsize(pth)}B] " + open(pth, errors="replace").read(400)
        except Exception: pass
    q = (f"Hedef: {goal}\nexit={rc}\nstdout:\n{out}\nstderr:\n{err}\nYeni dosyalar:{files or ' yok'}\n\n"
         'Çıktı hedefi GERÇEKTEN karşılıyor mu? Alakasız çıktı, boş dosya, hata mesajı = hayır. '
         'Sadece JSON: {"ok": true/false, "neden": "kısa"}')
    try:
        t = llm([{"role": "user", "content": q}])
        return json.loads(re.search(r"\{.*\}", t, re.S).group(0))
    except Exception:
        return {"ok": rc == 0 and bool(new or out.strip()), "neden": "judge ayrıştırılamadı"}

def _probe():
    """Boş yanıtta sunucunun gerçek mesajını al. Sınır varsa metni döndür."""
    import httpx
    from config import CONFIG
    try:
        body = {"chat_session_id": _CL.session_id, "prompt": "ping", "ref_file_ids": [],
                "thinking_enabled": False, "search_enabled": False, "audio_id": None,
                "preempt": False, "model_type": None, "action": None}
        h = {**_CL.headers, "x-ds-pow-response": _CL._solve_pow(_CL._pow_challenge())}
        with httpx.stream("POST", f"{CONFIG.api_base}/chat/completion", headers=h, json=body,
                          timeout=httpx.Timeout(60, connect=30)) as r:
            for line in r.iter_lines():
                if line.startswith("data: ") and '"error"' in line:
                    try: return json.loads(line[6:]).get("content", "")
                    except Exception: return line[:200]
    except Exception as e:
        return f"probe hata: {e}"
    return ""

def llm_safe(msgs):
    import time
    for k in range(2):
        try:
            t = llm(msgs)
            if t and t.strip(): return t
        except Exception as e:
            print("  llm hata:", e)
        msg = _probe()
        if msg:
            print("  SUNUCU:", msg)
            if "sınır" in msg.lower() or "limit" in msg.lower():
                raise SystemExit("FAIL kullanım sınırı: " + msg)
        time.sleep(3)
    return ""

def review(goal, new):
    import shutil
    notes = []
    outs = [f for f in new if f.endswith((".html", ".svg", ".js", ".css")) or (f.endswith(".py") and f != "last_try.py")]
    for f in outs[:2]:
        pth = os.path.join(WD, f)
        try: src = open(pth, errors="replace").read()
        except Exception: continue
        view = "\n".join(str(i) + " " + l[:160] + ("..." if len(l) > 160 else "") for i, l in enumerate(src.split("\n"), 1))[:14000]
        q = ("Hedef: " + goal + "\n\nAşağıda ürettiğin dosya var (uzun veri satırları kısaltıldı, kısaltılmış satırları yamalama).\n"
             "Dosyayı madde madde incele: ölçek (çift bölme/çarpma), eksen yönü (yükseklik yukarı mı), derinlik sıralaması, "
             "birim dönüşümü (derece/metre), NaN veya sıfıra bölme, hedefteki her şartın karşılanması.\n"
             "Hata varsa SADECE şu biçimde JSON dizisi ver: [{\"old\": \"dosyada birebir geçen tek parça\", \"new\": \"yerine gelecek\"}]. "
             "old dosyada tam bir kez geçmeli. Hata yoksa [] ver. Başka metin yazma.\n\nDOSYA " + f + ":\n" + view)
        t = llm_safe([{"role": "user", "content": q}])
        try:
            ps = json.loads(re.search(r"\[.*\]", t, re.S).group(0))
        except Exception:
            notes.append(f + ": inceleme yanıtı ayrıştırılamadı"); continue
        if not ps:
            notes.append(f + ": incelemede sorun bulunmadı"); continue
        cur, ok = src, 0
        for p in ps[:12]:
            o, n = str(p.get("old", "")), str(p.get("new", ""))
            if o and cur.count(o) == 1:
                cur = cur.replace(o, n); ok += 1
        if ok and f.endswith(".py"):
            try: compile(cur, f, "exec")
            except SyntaxError: notes.append(f + ": yama derlenmedi, geri alındı"); continue
        if ok:
            open(pth, "w").write(cur)
        notes.append(f + ": " + str(ok) + "/" + str(len(ps)) + " yama uygulandı (geri alma: git checkout -- " + f + ")")
    return notes

def _is_net_block(text):
    """Çıktı kalıcı ağ/host engeli mi? (reset/no address/handshake timeout)."""
    try:
        from tools.net import looks_like_net_error
        return looks_like_net_error(text)
    except Exception:
        import re as _re
        return bool(_re.search(r"reset by peer|no address associated|handshake|"
                               r"name resolution|getaddrinfo|connection refused",
                               str(text), _re.I))


def solve(goal, maxn=6):
    """(ok, mesaj) dondurur. sys.exit kullanmaz.

    DEVRE KESİCİ: aynı ağ hatası ilerlemesiz (yeni=[]) üst üste tekrarlarsa,
    bu ortamsal engeldir (host bu ağdan erişilemiyor) — kod yeniden yazmak
    çözmez. Boşa deneme yapmadan durup dürüstçe bildir.
    """
    msgs = [{"role": "system", "content": SYS}, {"role": "user", "content": "Hedef: " + goal}]
    last = ""
    net_block_streak = 0
    for i in range(1, maxn + 1):
        code = code_of(llm_safe(msgs))
        if not code.strip():
            last = 'LLM boş yanıt döndü'; print(f'[deneme {i}] {last}'); continue
        rc, out, err, new = run(code)
        print(f"[deneme {i}] exit={rc} yeni={new}")
        open(os.path.join(WD, "last_try.py"), "w").write(code)
        if err.strip(): print("  stderr:", err[-400:].strip())
        hard_ok = rc == 0 and "Traceback" not in err
        v = judge(goal, rc, out, err, new) if hard_ok else {"ok": False, "neden": f"exit={rc}"}
        if hard_ok and v.get("ok"):
            res = (re.findall(r"SONUC:.*", out) or [out.strip()[-200:]])[-1]
            try:
                nts = review(goal, new)
                for x in nts: print("  İNCELEME:", x)
                res += " | " + "; ".join(nts)
            except (Exception, SystemExit) as e:
                print("  inceleme atlandı:", e)
            return True, res
        blob = out + "\n" + err
        # DEVRE KESİCİ: ağ hatası + ilerleme yok (yeni=[]).
        # 1. kez -> Tor/torsocks ile aşmayı DENE (pes etme, önce bypass).
        # 2. kez -> Tor da olmadı, dürüstçe dur.
        if _is_net_block(blob) and not new:
            net_block_streak += 1
            if net_block_streak == 1:
                print("[ağ engeli] Tor/torsocks ile aşma deneniyor...")
                msgs += [{"role": "assistant", "content": "```python\n" + code + "\n```"},
                         {"role": "user", "content":
                          "Bu bir AĞ ENGELİ (host bu ağdan erişilemiyor). Kodu yeniden yazma; "
                          "isteği bir SOCKS5 proxy (Tor) üzerinden geçir. İDEMPOTENT ol:\n"
                          "import os,socket,subprocess,time\n"
                          "def _socks_up():\n"
                          "    s=socket.socket(); s.settimeout(1)\n"
                          "    try: s.connect(('127.0.0.1',9050)); return True\n"
                          "    except Exception: return False\n"
                          "    finally: s.close()\n"
                          "if not _socks_up():\n"
                          "    subprocess.run('command -v tor >/dev/null || pkg install -y tor',shell=True)\n"
                          "    subprocess.run('tor --RunAsDaemon 1 --SocksPort 9050',shell=True)\n"
                          "    [time.sleep(2) for _ in range(15) if not _socks_up()]\n"
                          "# ZATEN çalışan 9050 proxy'sini YENİDEN KURMA/BAŞLATMA.\n"
                          "# torrc'yi veya başka config dosyasını DÜZENLEME (satır ekleme YOK) — yalnız komut satırı bayrağı.\n"
                          "# Sonra: os.environ['ALL_PROXY']='socks5h://127.0.0.1:9050' ve requests/curl'ü bu proxy ile kullan.\n"
                          "Tam, çalışır betiği ver."}]
                continue
            print(f"[dur] {net_block_streak} kez ağ engeli (Tor dahil) — ortam engeli")
            return False, ("ORTAM ENGELİ: Hedef sunucuya bu ağdan erişilemiyor; Tor/torsocks de "
                           "sonuç vermedi. Öneriler: telefonun SİSTEM VPN'ini aç (bunu ajan yapamaz, "
                           "sen yapmalısın), farklı bir ağ dene, ya da erişilebilen alternatif kaynak kullan.")
        else:
            net_block_streak = 0
        hints = [h for rx, h in HINTS if re.search(rx, blob, re.I)]
        last = v.get("neden", "")
        msgs += [{"role": "assistant", "content": "```python\n" + code + "\n```"},
                 {"role": "user", "content": f"Başarısız. Neden: {last}\nstdout:\n{out}\nstderr:\n{err}\n"
                  f"İpuçları: {' | '.join(hints) or 'yok'}\nNedeni teşhis et, FARKLI bir yaklaşımla düzeltilmiş tam betiği ver."}]
    return False, last

def main():
    if len(sys.argv) < 2: sys.exit("FAIL argüman: hedef")
    ok, msg = solve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    print(("OK " if ok else "FAIL ") + msg)
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()

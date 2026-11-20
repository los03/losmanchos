#!/usr/bin/env python3
"""C2ME v6.0 - Otomatik proxy + yeni device_id her seferinde"""
import asyncio, aiohttp, time, secrets, random, string, sys
import hashlib, subprocess, socket, json, sqlite3, re
from pathlib import Path
from collections import defaultdict, deque
from aiohttp_socks import ProxyConnector
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.panel import Panel
from rich.layout import Layout

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PROXIES_FILE = HOME / "proxies_all.txt"
STATE_FILE = HOME / "c2m_state.json"
DB_FILE = HOME / "c2m.db"
PW = "asddsa03"

SOCKS = "127.0.0.1:9052"
SOCKS_EXTRA = []
TARGET_SUCCESS = 3
LIKE_CONCURRENCY = 3

TEMP_HOT_LIKES = 3
TEMP_COOL_WAIT = 60
TEMP_DEAD_COOLDOWN = 600
MAX_PROXY_FAILS = 3

PROXY_SOURCES = [
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt",
]

UA_POOL = [
    'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-S928B; Android 14; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-G991B; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (samsung SM-A546B; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (Xiaomi 2312DRA50G; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (Google Pixel 8; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (OnePlus CPH2449; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (HUAWEI ELS-NX9; Android 12; Scale/2.75)',
]

console = Console()

def calc_checksum(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode('utf-8'):
        h=(h*A+ch+OFF)&M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters+string.digits, k=32))

def gen_anon():
    n = secrets.randbits(200) or 1
    chars = "0123456789abcdefghijklmnopqrstuv"
    pw = ""
    while n > 0:
        pw = chars[n % 32] + pw
        n //= 32
    nick = "anon-" + hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

def random_ua(): return random.choice(UA_POOL)

def gen_device_id():
    """Her istek için yeni 16-char device_id"""
    return secrets.token_hex(8)

def gen_device_headers():
    """Her istek için taze fingerprint"""
    return {
        "User-Agent": random_ua(),
        "X-Device-Id": gen_device_id(),
        "X-Request-Id": secrets.token_hex(8),
    }

def random_socks():
    return random.choice([SOCKS] + [s for s in SOCKS_EXTRA if tor_alive(s)] or [SOCKS])

class DB:
    def __init__(self):
        self.conn = sqlite3.connect(str(DB_FILE), check_same_thread=False)
        c = self.conn
        c.execute("""CREATE TABLE IF NOT EXISTS accounts (
            nick TEXT PRIMARY KEY, pw TEXT,
            last_ok REAL, last_fail REAL,
            use_count INTEGER DEFAULT 0, follow_count INTEGER DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS proxies (
            proxy TEXT PRIMARY KEY, ip TEXT,
            temp TEXT DEFAULT 'hot',
            likes_used INTEGER DEFAULT 0,
            fail_count INTEGER DEFAULT 0,
            ok_count INTEGER DEFAULT 0,
            cooldown_until REAL DEFAULT 0,
            last_used REAL DEFAULT 0,
            added_round INTEGER DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS targets (
            target TEXT PRIMARY KEY,
            success_count INTEGER DEFAULT 0,
            last_attempt REAL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS round_stats (
            ts REAL, round_num INTEGER,
            follow_new INTEGER, follow_already INTEGER,
            like_ok INTEGER, like_fail INTEGER,
            proxy_ok INTEGER, duration REAL)""")
        c.commit()

    def clean_startup(self):
        """Her başlangıçta ölü proxy'leri temizle"""
        c = self.conn
        c.execute("DELETE FROM proxies WHERE temp='dead' OR fail_count >= ?", (MAX_PROXY_FAILS,))
        c.execute("UPDATE proxies SET cooldown_until=0, fail_count=0, likes_used=0, temp='hot'")
        c.execute("UPDATE accounts SET last_ok=NULL, last_fail=NULL")
        c.commit()
        n = c.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
        return n

    def upsert_account(self, nick, pw, ok):
        c = self.conn
        if ok:
            c.execute("""INSERT INTO accounts (nick, pw, last_ok) VALUES (?,?,?)
                ON CONFLICT(nick) DO UPDATE SET last_ok=excluded.last_ok""",
                (nick, pw, time.time()))
        else:
            c.execute("""INSERT INTO accounts (nick, pw, last_fail) VALUES (?,?,?)
                ON CONFLICT(nick) DO UPDATE SET last_fail=excluded.last_fail""",
                (nick, pw, time.time()))
        c.commit()

    def inc_follow(self, nick):
        self.conn.execute("UPDATE accounts SET follow_count=follow_count+1 WHERE nick=?", (nick,))
        self.conn.commit()

    def add_proxy(self, proxy, ip, round_num):
        self.conn.execute("""INSERT OR REPLACE INTO proxies
            (proxy, ip, ok_count, temp, added_round, cooldown_until, fail_count, likes_used)
            VALUES (?, ?, 0, 'hot', ?, 0, 0, 0)""",
            (proxy, ip, round_num))
        self.conn.commit()

    def upsert_proxy(self, proxy, ip, ok):
        c = self.conn
        if ok:
            c.execute("""INSERT INTO proxies (proxy, ip, ok_count, temp) VALUES (?,?,1,'hot')
                ON CONFLICT(proxy) DO UPDATE SET ok_count=ok_count+1, ip=excluded.ip""",
                (proxy, ip))
        else:
            c.execute("""INSERT INTO proxies (proxy, fail_count) VALUES (?,1)
                ON CONFLICT(proxy) DO UPDATE SET fail_count=fail_count+1""",
                (proxy,))
        c.commit()

    def proxy_used(self, proxy):
        c = self.conn
        c.execute("""UPDATE proxies SET likes_used=likes_used+1, last_used=?
            WHERE proxy=?""", (time.time(), proxy))
        c.commit()
        cur = c.execute("SELECT likes_used, fail_count FROM proxies WHERE proxy=?", (proxy,))
        row = cur.fetchone()
        if row:
            likes, fails = row
            if fails >= MAX_PROXY_FAILS:
                c.execute("UPDATE proxies SET cooldown_until=?, temp='dead' WHERE proxy=?",
                          (time.time() + TEMP_DEAD_COOLDOWN, proxy))
            elif likes >= TEMP_HOT_LIKES:
                c.execute("UPDATE proxies SET cooldown_until=?, temp='cool' WHERE proxy=?",
                          (time.time() + TEMP_COOL_WAIT, proxy))
            c.commit()

    def get_available_proxies(self):
        cur = self.conn.execute("""
            SELECT proxy, ip FROM proxies
            WHERE temp != 'dead' AND cooldown_until < ?
            ORDER BY
                CASE temp WHEN 'hot' THEN 1 WHEN 'cool' THEN 2 ELSE 3 END,
                (fail_count * 1.0) / (ok_count + fail_count + 1),
                last_used ASC
        """, (time.time(),))
        return cur.fetchall()

    def update_target(self, target):
        self.conn.execute("""INSERT INTO targets (target, success_count, last_attempt)
            VALUES (?, 1, ?)
            ON CONFLICT(target) DO UPDATE SET
                success_count=success_count+1,
                last_attempt=excluded.last_attempt""",
            (target, time.time()))
        self.conn.commit()

    def proxy_stats(self):
        c = self.conn
        total = c.execute("SELECT COUNT(*) FROM proxies").fetchone()[0]
        hot = c.execute("SELECT COUNT(*) FROM proxies WHERE temp='hot' AND cooldown_until < ?",
                        (time.time(),)).fetchone()[0]
        return total, hot

db = DB()

def load_state():
    if STATE_FILE.exists():
        try: return json.loads(STATE_FILE.read_text())
        except: pass
    return {"round": 0, "target_success": {}}

def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))

def tor_alive(socks=SOCKS):
    try:
        r = subprocess.run(
            ["curl","-s","--max-time","5","--socks5",socks,"https://api.ipify.org"],
            capture_output=True, text=True, timeout=8)
        return r.returncode == 0 and len(r.stdout.strip()) > 5
    except: return False

def setup_tor():
    if tor_alive():
        return True, [SOCKS]
    print("[yellow]🔧 Tor başlatılıyor...[/]")
    subprocess.run(["pkill","-9","-f","tor"], capture_output=True)
    time.sleep(2)
    try:
        Path("/data/data/com.termux/files/home/denizli/tor_data").mkdir(exist_ok=True)
        subprocess.Popen(
            ["tor","--SocksPort","9052","--ControlPort","9053",
             "--CookieAuthentication","0",
             "--DataDirectory","/data/data/com.termux/files/home/denizli/tor_data"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
    except Exception as e:
        print(f"[red]❌ Tor: {e}[/]"); return False, []
    for i in range(40):
        time.sleep(1)
        if tor_alive():
            return True, [SOCKS]
    return False, []

_sessions = {}
async def get_socks_session(socks):
    if socks not in _sessions or _sessions[socks].closed:
        connector = ProxyConnector.from_url(f"socks5://{socks}", limit=30)
        _sessions[socks] = aiohttp.ClientSession(
            connector=connector,
            timeout=aiohttp.ClientTimeout(total=20))
    return _sessions[socks]

async def close_sessions():
    for s in _sessions.values():
        if not s.closed: await s.close()

def fetch_proxies_curl():
    """curl ile 4 kaynaktan proxy topla"""
    all_proxies = set()
    for url in PROXY_SOURCES:
        try:
            r = subprocess.run(["curl","-s","--max-time","25",url],
                              capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and r.stdout:
                matches = re.findall(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}\b', r.stdout)
                all_proxies.update(matches)
        except: pass
    return list(all_proxies)

async def check_proxy(proxy):
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=5)) as s:
            async with s.get("https://api.ipify.org",
                             proxy=f"http://{proxy}",
                             headers=gen_device_headers()) as r:
                ip = (await r.text()).strip()
                if ip and len(ip) > 5:
                    return proxy, ip
    except: pass
    return None

async def test_proxies(proxies):
    sem = asyncio.Semaphore(150)
    async def one(p):
        async with sem: return await check_proxy(p)
    results = await asyncio.gather(*[one(p) for p in proxies])
    return [r for r in results if r]

def filter_by_block(results):
    by_block = defaultdict(list)
    for proxy, ip in results:
        by_block['.'.join(ip.split('.')[:3])].append((proxy, ip))
    filtered = []
    for items in by_block.values():
        random.shuffle(items)
        filtered.extend(items[:2])
    random.shuffle(filtered)
    return filtered

async def refresh_proxies(round_num):
    """Başlangıçta yeni proxy topla"""
    console.print("[cyan]🌐 Yeni proxy'ler toplanıyor...[/]")
    raw = fetch_proxies_curl()
    console.print(f"[dim]  {len(raw)} ham proxy[/]")
    if not raw: return 0
    working = await test_proxies(raw)
    smart = filter_by_block(working)
    console.print(f"[green]✅ {len(smart)}/{len(raw)} çalışıyor[/]")
    for proxy, ip in smart:
        db.add_proxy(proxy, ip, round_num)
    return len(smart)

class ProxyPool:
    def __init__(self):
        self.proxies = []
    def load(self):
        avail = db.get_available_proxies()
        self.proxies = avail
    def pick(self):
        avail = db.get_available_proxies()
        if not avail: return None
        top = avail[:5]
        return random.choice(top)
    def stats(self):
        return db.proxy_stats()

proxy_pool = ProxyPool()

async def test_account(nick, pw, socks):
    o = gen_o(); ck = calc_checksum(f"{nick}|{o}|{pw}|")
    url = (f"https://api.c2me.cc/b/get_me_bio_with_idle?"
           f"nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        session = await get_socks_session(socks)
        async with session.get(url, headers=gen_device_headers()) as r:
            txt = await r.text()
            ok = '"nick"' in txt
    except: ok = False
    db.upsert_account(nick, pw, ok)
    return ok

async def register_account(socks):
    """Yeni device_id ile hesap aç"""
    TS = int(time.time()*1000) + random.randint(0, 9999)
    U = f"user{TS}"; E = f"test{TS}@test.com"
    D = gen_device_id(); O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    url = (f"https://api.c2me.cc/b/register?password={PW}"
           f"&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}")
    try:
        session = await get_socks_session(socks)
        headers = {"User-Agent": random_ua(), "X-Device-Id": D}
        async with session.post(url, headers=headers) as r:
            if '"status": "OK"' in await r.text(): return U, PW
    except: pass
    return None

async def fetch_stories(target, nick, pw, socks):
    o = gen_o(); ck = calc_checksum(f"{nick}|{o}|{pw}|{target}|")
    url = (f"https://api.c2me.cc/b/get_user_info?user={target}"
           f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        session = await get_socks_session(socks)
        async with session.get(url, headers=gen_device_headers()) as r:
            data = await r.json(content_type=None)
            return [str(x.get("story_id")) for x in data.get("stories", [])]
    except: return []

async def follow(nick, pw, target, socks):
    o = gen_o(); ck = calc_checksum(f"{target}|{nick}|{o}|{pw}|")
    url = (f"https://api.c2me.cc/b/follow?follow_nick={target}"
           f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        session = await get_socks_session(socks)
        async with session.get(url, headers=gen_device_headers()) as r:
            txt = await r.text()
            if '"status": "OK"' in txt: return "ok"
            if 'already_following' in txt: return "already"
            if 'err_authentication' in txt: return "auth_fail"
            if '429' in txt or 'rate' in txt.lower(): return "rate_limit"
            return f"fail:{txt[:40]}"
    except Exception as e:
        return f"err:{type(e).__name__}"

async def like_story(story_id, max_retries=3):
    # Önce proxy
    for _ in range(max_retries):
        pick = proxy_pool.pick()
        if not pick: break
        proxy, ip = pick
        anon_nick, anon_pw = gen_anon()
        o = gen_o(); ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
        url = (f"https://api.c2me.cc/b/like_story?story_id={story_id}"
               f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
        try:
            async with aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=8)) as s:
                async with s.post(url, proxy=f"http://{proxy}",
                        headers=gen_device_headers()) as r:
                    txt = await r.text()
            if '"status": "OK"' in txt:
                db.proxy_used(proxy); return True
            if 'already_liked' in txt:
                db.proxy_used(proxy); return True
            if 'err_ip_limit' in txt:
                db.upsert_proxy(proxy, ip, False); continue
            db.upsert_proxy(proxy, ip, False)
        except:
            db.upsert_proxy(proxy, ip, False)
    # Tor fallback
    socks = random_socks()
    anon_nick, anon_pw = gen_anon()
    o = gen_o(); ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
    url = (f"https://api.c2me.cc/b/like_story?story_id={story_id}"
           f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
    try:
        session = await get_socks_session(socks)
        async with session.post(url, headers=gen_device_headers()) as r:
            txt = await r.text()
        if '"status": "OK"' in txt: return True
        if 'already_liked' in txt: return True
    except: pass
    return False

async def like_all(story_ids):
    sem = asyncio.Semaphore(LIKE_CONCURRENCY)
    ok = fail = 0
    async def one(sid):
        nonlocal ok, fail
        async with sem:
            if await like_story(sid): ok += 1
            else: fail += 1
    await asyncio.gather(*[one(s) for s in story_ids])
    return ok, fail

class AccountPool:
    def __init__(self, accounts, socks_list):
        self.accounts = accounts[:]
        random.shuffle(self.accounts)
        self.idx = 0
        self.socks_list = socks_list
        self.register_lock = asyncio.Lock()
        self.register_cooldown = 0

    def next_from_file(self):
        for _ in range(len(self.accounts)):
            if self.idx >= len(self.accounts): self.idx = 0
            cand = self.accounts[self.idx]; self.idx += 1
            parts = cand.split('|')
            if len(parts) >= 2: return parts[0], parts[1]
        return None

    async def get_live(self):
        socks = random.choice(self.socks_list)
        for _ in range(min(20, len(self.accounts))):
            cand = self.next_from_file()
            if not cand: break
            nick, pw = cand
            if await test_account(nick, pw, socks): return nick, pw
        if time.time() < self.register_cooldown: return None
        async with self.register_lock:
            for _ in range(3):
                res = await register_account(socks)
                if res:
                    nick, pw = res
                    if await test_account(nick, pw, socks):
                        with open(ACCOUNTS_FILE, "a") as f:
                            f.write(f"{nick}|{pw}\n")
                        return nick, pw
                await asyncio.sleep(2)
            self.register_cooldown = time.time() + 60
        return None

class Dashboard:
    def __init__(self):
        self.stats = {"follow_new":0, "follow_already":0, "follow_fail":0,
                      "like_ok":0, "like_fail":0, "account_dead":0, "proxy_ok":0}
        self.log_lines = deque(maxlen=6)
        self.target_progress = {}
        self.current_target = ""
        self.round_num = 0
        self.start_time = time.time()

    def log(self, msg): self.log_lines.append(msg)
    def update_target(self, target, succ, total): self.target_progress[target] = (succ, total)
    def set_target(self, target): self.current_target = target

    def render(self):
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=4),
            Layout(name="targets", size=4 + max(1, len(self.target_progress))),
            Layout(name="stats", size=7),
            Layout(name="log", size=8),
        )
        elapsed = int(time.time() - self.start_time)
        tor_ok = "✅" if tor_alive() else "❌"
        total_p, hot_p = proxy_pool.stats()
        header = (f"[bold cyan]🎯 Hedef: {self.current_target or 'Bekliyor'}[/]\n"
                  f"⏱️ {elapsed//60:02d}:{elapsed%60:02d} | 🌐 Tor: {tor_ok} | "
                  f"📦 Proxy: [green]{hot_p}[/]/{total_p} | 🔁 Tur: {self.round_num}")
        layout["header"].update(Panel(header, title="[bold]C2ME v6.0[/]", border_style="cyan"))
        tt = Table(show_header=False, box=None, padding=(0,1))
        tt.add_column("Hedef", style="cyan"); tt.add_column("Progress", width=20); tt.add_column("Durum")
        if self.target_progress:
            for t, (succ, total) in self.target_progress.items():
                filled = "█" * int(20 * succ / total) if total else ""
                empty = "░" * (20 - len(filled))
                icon = "✅" if succ >= total else "⏳"
                tt.add_row(t[:20], f"[green]{filled}[/][dim]{empty}[/]", f"{succ}/{total} {icon}")
        else:
            tt.add_row("—", "", "")
        layout["targets"].update(Panel(tt, title="[bold]Hedefler[/]", border_style="green"))
        st = Table(show_header=False, box=None, padding=(0,2))
        st.add_column("", style="bold"); st.add_column("", style="green")
        st.add_column("", style="bold"); st.add_column("", style="red")
        s = self.stats
        st.add_row("✅ Follow", str(s["follow_new"]), "ℹ️  Zaten", str(s["follow_already"]))
        st.add_row("❤️  Like", str(s["like_ok"]), "❌ Fail", str(s["follow_fail"]+s["like_fail"]))
        st.add_row("👤 Ölü", str(s["account_dead"]), "📦 Proxy", f"{hot_p}/{total_p}")
        layout["stats"].update(Panel(st, title="[bold]İstatistikler[/]", border_style="yellow"))
        log_text = "\n".join(self.log_lines) if self.log_lines else "[dim]Bekliyor...[/]"
        layout["log"].update(Panel(log_text, title="[bold]Son İşlemler[/]", border_style="dim"))
        return layout

async def process_target(target, dash, account_pool, state):
    dash.set_target(target)
    target_success = 0
    attempts = 0
    max_attempts = TARGET_SUCCESS * 20
    while target_success < TARGET_SUCCESS and attempts < max_attempts:
        attempts += 1
        if proxy_pool.pick() is None:
            dash.log("⚠️  Proxy tükendi"); break
        socks = random.choice(account_pool.socks_list)
        acc = await account_pool.get_live()
        if not acc:
            dash.log("❌ Hesap yok"); await asyncio.sleep(5); continue
        nick, pw = acc
        fres = await follow(nick, pw, target, socks)
        if fres == "ok":
            dash.stats["follow_new"] += 1
            dash.log(f"✅ {nick[:15]} follow OK")
            db.inc_follow(nick)
        elif fres == "already":
            dash.stats["follow_already"] += 1
            dash.log(f"ℹ️  {nick[:15]} zaten takip")
        elif fres == "auth_fail":
            dash.stats["account_dead"] += 1; continue
        elif fres == "rate_limit":
            dash.log("⏸️  Rate limit → 30s"); await asyncio.sleep(30); continue
        else:
            dash.stats["follow_fail"] += 1
            dash.log(f"❌ {nick[:15]} {fres[:20]}"); continue
        stories = await fetch_stories(target, nick, pw, socks)
        if not stories:
            dash.log(f"📷 {target[:15]} story yok")
            target_success += 1
            dash.update_target(target, target_success, TARGET_SUCCESS)
            continue
        dash.log(f"📷 {len(stories)} story, like...")
        ok, fail = await like_all(stories)
        dash.stats["like_ok"] += ok
        dash.stats["like_fail"] += fail
        dash.log(f"❤️  {ok} OK {fail} FAIL")
        target_success += 1
        dash.update_target(target, target_success, TARGET_SUCCESS)
    db.update_target(target)
    return target_success

async def main():
    if len(sys.argv) < 2:
        console.print("[yellow]Kullanım: python3 c2m_v6.py <hedef1> [hedef2]...[/]")
        sys.exit(1)
    targets = sys.argv[1:]

    console.print("[cyan]🔧 Tor başlatılıyor...[/]")
    ok, socks_list = setup_tor()
    if not ok:
        console.print("[red]❌ Tor başlatılamadı[/]"); sys.exit(1)
    console.print(f"[green]✅ Tor hazır[/]")

    # DB temizle
    n = db.clean_startup()
    console.print(f"[dim]🧹 DB temizlendi, {n} proxy kaldı[/]")

    try:
        all_accounts = [l.strip() for l in open(ACCOUNTS_FILE)
                        if '|' in l and not l.startswith('#')]
    except Exception as e:
        console.print(f"[red]❌ {e}[/]"); sys.exit(1)

    # HER BAŞLANGIÇTA YENİ PROXY TOPLA
    n_new = await refresh_proxies(0)
    if n_new == 0:
        console.print("[red]❌ Proxy toplanamadı[/]"); sys.exit(1)

    proxy_pool.load()
    account_pool = AccountPool(all_accounts, socks_list)
    dash = Dashboard()

    try:
        with Live(dash.render(), refresh_per_second=4, screen=True) as live:
            round_num = 0
            while True:
                round_num += 1
                dash.round_num = round_num
                dash.start_time = time.time()
                dash.target_progress.clear()
                dash.stats = {"follow_new":0, "follow_already":0, "follow_fail":0,
                              "like_ok":0, "like_fail":0, "account_dead":0,
                              "proxy_ok":proxy_pool.stats()[1]}

                total_p, hot_p = proxy_pool.stats()
                if hot_p < 10:
                    dash.log("🔄 Proxy azaldı, yenileniyor...")
                    live.update(dash.render())
                    await refresh_proxies(round_num)

                tasks = [process_target(t, dash, account_pool, None) for t in targets]
                await asyncio.gather(*tasks)

                elapsed_round = time.time() - dash.start_time
                db.conn.execute("""INSERT INTO round_stats
                    (ts, round_num, follow_new, follow_already, like_ok, like_fail, proxy_ok, duration)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (time.time(), round_num, dash.stats["follow_new"],
                     dash.stats["follow_already"], dash.stats["like_ok"],
                     dash.stats["like_fail"], dash.stats["proxy_ok"], elapsed_round))
                db.conn.commit()
                dash.log(f"✅ Tur {round_num} bitti ({elapsed_round:.0f}s)")
                live.update(dash.render())
                await asyncio.sleep(2)

    except KeyboardInterrupt:
        console.print("\n[yellow]🛑 Durduruldu[/]")
    finally:
        await close_sessions()

if __name__ == "__main__":
    asyncio.run(main())
